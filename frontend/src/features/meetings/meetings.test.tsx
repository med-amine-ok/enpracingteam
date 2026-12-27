import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { fetchMembers, fetchOrgUnits } from "@/features/members/api";
import { fetchProjects } from "@/features/work/api";
import { fetchWorkMe, fetchWorkProjects, type ProjectProgress } from "@/features/workflow/api";
import { workMe } from "@/features/workflow/orders/test-fixtures";
import { attendance, me, meeting, meetingDetail, member, project, unit } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import {
  actionToSmallJob,
  addAction,
  addDecision,
  askExcuse,
  checkIn,
  confirmAttendance,
  createMeeting,
  decideExcuse,
  fetchExcuses,
  fetchMeeting,
  fetchMeetingRights,
  fetchMeetings,
  saveMinutes,
  type MeetingAction,
  type MeetingDetail,
} from "./api";
import { ExcusesPage } from "./excuses-page";
import { MeetingForm } from "./meeting-form";
import { MeetingView } from "./meeting-view";
import { MeetingsPage } from "./meetings-page";

vi.mock("next/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("next/navigation")>()),
  useParams: () => ({ id: "5" }),
}));
vi.mock("./api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api")>()),
  fetchMeetingRights: vi.fn(),
  fetchMeetings: vi.fn(),
  fetchMeeting: vi.fn(),
  createMeeting: vi.fn(),
  checkIn: vi.fn(),
  askExcuse: vi.fn(),
  confirmAttendance: vi.fn(),
  saveMinutes: vi.fn(),
  addDecision: vi.fn(),
  addAction: vi.fn(),
  actionToSmallJob: vi.fn(),
  fetchExcuses: vi.fn(),
  decideExcuse: vi.fn(),
}));
vi.mock("@/features/auth/api", () => ({ fetchMe: vi.fn() }));
vi.mock("@/features/members/api", () => ({ fetchMembers: vi.fn(), fetchOrgUnits: vi.fn() }));
vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  fetchProjects: vi.fn(),
}));

vi.mock("@/features/workflow/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/workflow/api")>()),
  fetchWorkMe: vi.fn(),
  fetchWorkProjects: vi.fn(),
}));

const RAYAN = { id: 2, first_name: "Rayan", last_name: "Demo" };
const KARIM = { id: 3, first_name: "Karim", last_name: "Demo" };
const NO_RIGHTS = { schedule: false, decide_excuses: false, pending_excuses: 0 };
const PAST = { starts_at: "2026-10-01T17:00:00Z", ends_at: "2026-10-01T18:00:00Z" };

function show(detail: MeetingDetail) {
  vi.mocked(fetchMeeting).mockResolvedValue(detail);
  return renderWithProviders(<MeetingView />);
}

beforeEach(() => {
  vi.clearAllMocks();
  vi.mocked(fetchMe).mockResolvedValue(me());
  vi.mocked(fetchMeetingRights).mockResolvedValue(NO_RIGHTS);
  vi.mocked(fetchMembers).mockResolvedValue([member(2, "Rayan", "Demo"), member(3, "Karim", "Demo")]);
  vi.mocked(fetchOrgUnits).mockResolvedValue([unit(3, "Electronics")]);
  vi.mocked(fetchProjects).mockResolvedValue([project(1, "[DEMO] EV 2027")]);
});

describe("MeetingsPage", () => {
  it("lists the sessions with their type, weight and the viewer's attendance", async () => {
    vi.mocked(fetchMeetings).mockResolvedValue([
      meeting(5, "Point électronique", {
        is_mandatory: true,
        my_attendance: { id: 9, status: "present", checked_in_at: null, excuse_status: "none", excuse_reason: "" },
      }),
      meeting(6, "Assemblée générale", { kind: "general", org_unit: null, is_critical: true }),
    ]);
    renderWithProviders(<MeetingsPage />);
    const row = (await screen.findByText("Point électronique")).closest("a")!;
    expect(row).toHaveAttribute("href", "/fr/meetings/5");
    expect(within(row).getByText("Réunion de département")).toBeInTheDocument();
    expect(within(row).getByText("Obligatoire")).toBeInTheDocument();
    expect(within(row).getByText("Présent")).toBeInTheDocument();
    const general = screen.getByText("Assemblée générale").closest("a")!;
    expect(within(general).getByText("Toute l'équipe")).toBeInTheDocument();
    expect(within(general).getByText("Critique ×2")).toBeInTheDocument();
    expect(fetchMeetings).toHaveBeenCalledWith("upcoming");
    expect(screen.queryByRole("link", { name: "Programmer une séance" })).not.toBeInTheDocument();
  });

  it("offers the bureau to schedule, and the Team Manager the excuses to decide", async () => {
    vi.mocked(fetchMeetings).mockResolvedValue([]);
    vi.mocked(fetchMeetingRights).mockResolvedValue({ schedule: true, decide_excuses: true, pending_excuses: 2 });
    renderWithProviders(<MeetingsPage />);
    expect(await screen.findByRole("link", { name: "Programmer une séance" })).toHaveAttribute(
      "href",
      "/fr/meetings/new",
    );
    expect(screen.getByRole("link", { name: /Excuses à traiter/ })).toHaveTextContent("2");
    expect(screen.getByText("Aucune séance à venir.")).toBeInTheDocument();
    await userEvent.setup().click(screen.getByRole("button", { name: "Passées" }));
    expect(fetchMeetings).toHaveBeenCalledWith("past");
  });
});

describe("MeetingView", () => {
  const mine = { id: 9, status: "pending", checked_in_at: null, excuse_status: "none", excuse_reason: "" } as const;

  it("lets an invitee check in, and ask for an excuse with its reason", async () => {
    const detail = meetingDetail(5, "Point électronique", {
      is_mandatory: true,
      my_attendance: mine,
      attendances: [attendance(9, RAYAN)],
      permissions: { edit: false, run: false, check_in: true, ask_excuse: true },
    });
    vi.mocked(checkIn).mockResolvedValue(detail);
    vi.mocked(askExcuse).mockResolvedValue(detail);
    const user = userEvent.setup();
    show(detail);
    await user.click(await screen.findByRole("button", { name: "Je suis là" }));
    await waitFor(() => expect(checkIn).toHaveBeenCalledWith(5));

    await user.click(screen.getByRole("button", { name: "Demander une excuse" }));
    await user.selectOptions(screen.getByLabelText("Motif"), "illness");
    await user.type(screen.getByLabelText("Précision (facultatif)"), "Grippe");
    await user.click(screen.getByRole("button", { name: "Envoyer la demande" }));
    await waitFor(() => expect(askExcuse).toHaveBeenCalledWith(5, "illness", "Grippe"));
  });

  it("lets who runs it confirm the list: whoever did not check in is proposed absent", async () => {
    const detail = meetingDetail(5, "Point électronique", {
      ...PAST,
      attendances: [
        attendance(9, RAYAN, { status: "late", checked_in_at: "2026-10-01T17:12:00Z" }),
        attendance(10, KARIM),
      ],
      permissions: { edit: true, run: true, check_in: false, ask_excuse: false },
    });
    vi.mocked(confirmAttendance).mockResolvedValue(detail);
    const user = userEvent.setup();
    show(detail);
    expect(await screen.findByRole("combobox", { name: "Présence de Karim Demo" })).toHaveValue("absent");
    expect(screen.getByRole("combobox", { name: "Présence de Rayan Demo" })).toHaveValue("late");
    await user.selectOptions(screen.getByRole("combobox", { name: "Présence de Karim Demo" }), "present");
    await user.click(screen.getByRole("button", { name: "Confirmer les présences" }));
    await waitFor(() =>
      expect(confirmAttendance).toHaveBeenCalledWith(5, [
        { member_id: 2, status: "late" },
        { member_id: 3, status: "present" },
      ]),
    );
  });

  it("lets who runs it write and publish the minutes, decisions and actions", async () => {
    const detail = meetingDetail(5, "Point électronique", {
      ...PAST,
      actions: [
        {
          id: 70,
          description: "Demander deux devis",
          responsible: RAYAN,
          due_date: "2026-11-30",
          is_done: false,
          done_at: null,
          work_order: null,
          created_at: "2026-10-01T18:00:00Z",
        },
      ],
      permissions: { edit: true, run: true, check_in: false, ask_excuse: false },
    });
    vi.mocked(saveMinutes).mockResolvedValue(detail);
    vi.mocked(addDecision).mockResolvedValue({ id: 1, text: "x", created_by: null, created_at: "" });
    vi.mocked(addAction).mockResolvedValue(detail.actions[0]);
    const user = userEvent.setup();
    show(detail);

    await user.type(await screen.findByLabelText("Compte rendu"), "Fournisseur A retenu.");
    await user.click(screen.getByRole("button", { name: "Publier aux invités" }));
    await waitFor(() => expect(saveMinutes).toHaveBeenCalledWith(5, "Fournisseur A retenu.", true));

    await user.type(screen.getByLabelText("Nouvelle décision"), "Commander le BMS");
    await user.click(screen.getByRole("button", { name: "Ajouter" }));
    await waitFor(() => expect(addDecision).toHaveBeenCalledWith(5, "Commander le BMS"));

    await user.type(screen.getByLabelText("Nouvelle action"), "Relancer le fournisseur");
    await user.selectOptions(screen.getByLabelText("Responsable"), "3");
    await user.click(screen.getByRole("button", { name: "Ajouter l'action" }));
    await waitFor(() =>
      expect(addAction).toHaveBeenCalledWith(5, {
        description: "Relancer le fournisseur",
        responsible_id: 3,
        due_date: null,
      }),
    );
  });

  const action: MeetingAction = {
    id: 70,
    description: "Demander deux devis\nAvant la fin du mois",
    responsible: RAYAN,
    due_date: "2026-11-30",
    is_done: false,
    done_at: null,
    work_order: null,
    created_at: "2026-10-01T18:00:00Z",
  };
  const RUNS = { edit: true, run: true, check_in: false, ask_excuse: false };

  it("makes an action a small job, with its text, person and date", async () => {
    vi.mocked(fetchWorkMe).mockResolvedValue(workMe());
    vi.mocked(fetchWorkProjects).mockResolvedValue([{ id: 1, name: "[DEMO] EV 2027" } as ProjectProgress]);
    vi.mocked(fetchOrgUnits).mockResolvedValue([unit(3, "Electronics", { type: "technical_department" })]);
    vi.mocked(actionToSmallJob).mockResolvedValue(action);
    const user = userEvent.setup();
    show(
      meetingDetail(5, "Point électronique", {
        ...PAST,
        org_unit: { id: 3, code: "ELE", name: "Electronics", type: "technical_department" },
        actions: [action],
        permissions: RUNS,
      }),
    );
    await user.click(await screen.findByRole("button", { name: "En faire un petit travail" }));
    const dialog = await screen.findByRole("dialog");
    expect(await within(dialog).findByLabelText("Titre")).toHaveValue("Demander deux devis");
    expect(await within(dialog).findByLabelText("Échéance suggérée")).toHaveValue("2026-11-30");
    await user.selectOptions(within(dialog).getByLabelText("Projet"), "1");
    const start = within(dialog).getByLabelText("Date de début");
    await user.clear(start);
    await user.type(start, "2026-11-02");
    await user.type(within(dialog).getByLabelText("C’est terminé quand…"), "Deux devis reçus");
    await user.click(within(dialog).getByRole("button", { name: "Soumettre la proposition" }));
    await waitFor(() =>
      expect(actionToSmallJob).toHaveBeenCalledWith(5, 70, {
        title: "Demander deux devis",
        project: 1,
        department: 3,
        person: 2,
        start_date: "2026-11-02",
        deadline: "2026-11-30",
        acceptance_criteria: "Deux devis reçus",
      }),
    );
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("links to what an action became, and never offers it twice", async () => {
    const became = { id: 42, title: "Deux devis", proposal_status: null, can_open: true };
    show(
      meetingDetail(5, "Point électronique", {
        ...PAST,
        actions: [
          { ...action, work_order: became },
          {
            ...action,
            id: 71,
            work_order: { ...became, title: "", proposal_status: "pending_review", can_open: false },
          },
        ],
        permissions: RUNS,
      }),
    );
    expect(await screen.findByRole("link", { name: "Petit travail : Deux devis" })).toHaveAttribute(
      "href",
      "/fr/work/orders/42",
    );
    expect(screen.getByText("Petit travail proposé")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "En faire un petit travail" })).not.toBeInTheDocument();
  });

  it("keeps the actions of a council in its session", async () => {
    show(meetingDetail(5, "Conseil", { ...PAST, kind: "council", actions: [action], permissions: RUNS }));
    expect(await screen.findByRole("checkbox", { name: /Demander deux devis/ })).toBeEnabled();
    expect(screen.queryByRole("button", { name: "En faire un petit travail" })).not.toBeInTheDocument();
  });

  it("offers a council's actions only to the people it invites", async () => {
    show(
      meetingDetail(5, "Conseil", {
        ...PAST,
        kind: "council",
        attendances: [attendance(9, RAYAN)],
        permissions: RUNS,
      }),
    );
    const responsible = await screen.findByLabelText("Responsable");
    expect(await within(responsible).findByRole("option", { name: "Rayan Demo" })).toBeInTheDocument();
    expect(within(responsible).queryByRole("option", { name: "Karim Demo" })).not.toBeInTheDocument();
  });

  it("shows a guest their own attendance and what was published, and nothing to manage", async () => {
    show(
      meetingDetail(5, "Point électronique", {
        ...PAST,
        my_attendance: { ...mine, status: "present" },
        attendances: [attendance(9, RAYAN, { status: "present" })],
        minutes: "Fournisseur A retenu.",
        minutes_published_at: "2026-10-01T19:00:00Z",
        decisions: [{ id: 1, text: "Commander le BMS", created_by: null, created_at: "2026-10-01T18:00:00Z" }],
        actions: [action],
      }),
    );
    expect(await screen.findByText("Fournisseur A retenu.")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Ma présence" })).toBeInTheDocument();
    expect(screen.getByText("Commander le BMS")).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /Demander deux devis/ })).toBeDisabled();
    expect(screen.queryByRole("heading", { name: /Invités/ })).not.toBeInTheDocument();
    expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
    expect(screen.queryByRole("button")).not.toBeInTheDocument();
  });

  it("says a cancelled session is cancelled, and why", async () => {
    show(meetingDetail(5, "Point électronique", { status: "cancelled", cancel_reason: "Semaine d'examens" }));
    expect(await screen.findByText("Séance annulée : Semaine d'examens")).toBeInTheDocument();
  });
});

describe("MeetingForm", () => {
  it("schedules a mandatory session for the whole team", async () => {
    vi.mocked(createMeeting).mockResolvedValue(meetingDetail(8, "Assemblée générale"));
    const onSaved = vi.fn();
    const user = userEvent.setup();
    renderWithProviders(<MeetingForm onSaved={onSaved} />);
    await user.type(screen.getByLabelText("Titre"), "Assemblée générale");
    await user.selectOptions(screen.getByLabelText("Type"), "general");
    await user.type(screen.getByLabelText("Début"), "2026-11-02T18:00");
    await user.type(screen.getByLabelText("Fin"), "2026-11-02T19:30");
    await user.click(screen.getByRole("checkbox", { name: /Séance obligatoire/ }));
    await user.click(screen.getByRole("button", { name: "Programmer la séance" }));
    await waitFor(() => expect(onSaved).toHaveBeenCalled());
    expect(createMeeting).toHaveBeenCalledWith(
      expect.objectContaining({
        title: "Assemblée générale",
        kind: "general",
        org_unit_id: null,
        is_mandatory: true,
        is_critical: false,
        starts_at: new Date("2026-11-02T18:00").toISOString(),
        ends_at: new Date("2026-11-02T19:30").toISOString(),
      }),
    );
  });
});

describe("Online meetings and other departments", () => {
  it("shows the join button and an Add to Google Calendar link with the session filled in", async () => {
    show(
      meetingDetail(5, "Point électronique", {
        meeting_link: "https://meet.google.com/abc-defg-hij",
        invited_units: [{ id: 4, code: null, name: "Aerodynamics", type: "technical_department" }],
      }),
    );
    const join = await screen.findByRole("link", { name: "Rejoindre la réunion" });
    expect(join).toHaveAttribute("href", "https://meet.google.com/abc-defg-hij");
    const calendar = screen.getByRole("link", { name: "Ajouter à Google Agenda" });
    const url = new URL(calendar.getAttribute("href")!);
    expect(url.origin + url.pathname).toBe("https://calendar.google.com/calendar/render");
    expect(url.searchParams.get("action")).toBe("TEMPLATE");
    expect(url.searchParams.get("text")).toBe("Point électronique");
    expect(url.searchParams.get("dates")).toBe("20261023T170000Z/20261023T183000Z");
    expect(url.searchParams.get("details")).toContain("https://meet.google.com/abc-defg-hij");
    expect(screen.getByText("Electronics, Aerodynamics")).toBeInTheDocument();
  });

  it("never links an unsafe meeting address", async () => {
    show(meetingDetail(5, "Point électronique", { meeting_link: "javascript:alert(1)" }));
    expect(await screen.findByRole("link", { name: "Ajouter à Google Agenda" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Rejoindre la réunion" })).not.toBeInTheDocument();
  });

  it("schedules a session with a meeting link and other departments invited", async () => {
    vi.mocked(fetchOrgUnits).mockResolvedValue([unit(3, "Electronics"), unit(4, "Aerodynamics")]);
    vi.mocked(createMeeting).mockResolvedValue(meetingDetail(8, "Revue"));
    const onSaved = vi.fn();
    const user = userEvent.setup();
    renderWithProviders(<MeetingForm onSaved={onSaved} />);
    await user.type(screen.getByLabelText("Titre"), "Revue");
    await user.selectOptions(await screen.findByLabelText("Invités"), "3");
    await user.click(await screen.findByRole("checkbox", { name: "Aerodynamics" }));
    await user.type(screen.getByLabelText(/Lien de la réunion/), "https://meet.google.com/abc-defg-hij");
    await user.type(screen.getByLabelText("Début"), "2026-11-02T18:00");
    await user.type(screen.getByLabelText("Fin"), "2026-11-02T19:30");
    await user.click(screen.getByRole("button", { name: "Programmer la séance" }));
    await waitFor(() => expect(onSaved).toHaveBeenCalled());
    expect(createMeeting).toHaveBeenCalledWith(
      expect.objectContaining({
        org_unit_id: 3,
        invited_unit_ids: [4],
        meeting_link: "https://meet.google.com/abc-defg-hij",
      }),
    );
  });
});

describe("ExcusesPage", () => {
  const row = {
    id: 40,
    meeting: {
      id: 5,
      title: "Point électronique",
      starts_at: "2026-10-23T17:00:00Z",
      is_mandatory: true,
      is_critical: false,
    },
    member: RAYAN,
    status: "pending" as const,
    excuse_reason: "exam" as const,
    excuse_note: "Examen d'analyse",
    excuse_requested_at: "2026-10-20T09:00:00Z",
  };

  it("lets the Team Manager accept an excuse, or refuse it saying why", async () => {
    vi.mocked(fetchMeetingRights).mockResolvedValue({ schedule: true, decide_excuses: true, pending_excuses: 1 });
    vi.mocked(fetchExcuses).mockResolvedValue([row]);
    vi.mocked(decideExcuse).mockResolvedValue(row);
    const user = userEvent.setup();
    renderWithProviders(<ExcusesPage />);
    expect(await screen.findByText("Examen d'analyse")).toBeInTheDocument();
    expect(screen.getByText("Examen")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Refuser" }));
    const refuse = screen.getByRole("button", { name: "Refuser l'excuse" });
    expect(refuse).toBeDisabled();
    await user.type(screen.getByLabelText("Pourquoi elle est refusée"), "Pas de justificatif");
    await user.click(refuse);
    await waitFor(() => expect(decideExcuse).toHaveBeenCalledWith(40, false, "Pas de justificatif"));

    await user.click(await screen.findByRole("button", { name: "Accepter" }));
    await waitFor(() => expect(decideExcuse).toHaveBeenCalledWith(40, true, ""));
  });

  it("is the Team Manager's", async () => {
    renderWithProviders(<ExcusesPage />);
    expect(await screen.findByText("Le Team Manager traite les excuses.")).toBeInTheDocument();
    expect(fetchExcuses).not.toHaveBeenCalled();
  });
});
