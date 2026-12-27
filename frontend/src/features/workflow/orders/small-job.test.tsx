import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { fetchMembers, fetchOrgUnits } from "@/features/members/api";
import { fetchSubsystemsList } from "@/features/subsystems/api";
import {
  approveSmallJob,
  createSmallJob,
  fetchProposals,
  fetchWorkMe,
  fetchWorkOrder,
  fetchWorkProjects,
  updateWorkOrder,
  type ProjectProgress,
  type SmallJob,
} from "@/features/workflow/api";
import { me, member, unit } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { ProposalsInbox } from "./proposals-inbox";
import { NewSmallJob } from "./small-job-form";
import { workMe, workOrder, workOrderDetail } from "./test-fixtures";
import { WorkOrderView } from "./work-order-view";

const replace = vi.fn();
let search = "";

vi.mock("next/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("next/navigation")>()),
  useParams: () => ({ id: "42" }),
  useSearchParams: () => new URLSearchParams(search),
}));
vi.mock("@/i18n/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/i18n/navigation")>()),
  useRouter: () => ({ replace, back: vi.fn() }),
}));
vi.mock("@/features/auth/api", () => ({ fetchMe: vi.fn() }));
vi.mock("@/features/members/api", () => ({ fetchMembers: vi.fn(), fetchOrgUnits: vi.fn() }));
vi.mock("@/features/subsystems/api", () => ({ fetchSubsystemsList: vi.fn() }));
vi.mock("@/features/workflow/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/workflow/api")>()),
  fetchWorkMe: vi.fn(),
  fetchWorkProjects: vi.fn(),
  fetchWorkOrder: vi.fn(),
  fetchProposals: vi.fn(),
  createSmallJob: vi.fn(),
  approveSmallJob: vi.fn(),
  updateWorkOrder: vi.fn(),
}));

const HEAD = workMe({ is_head: true, headed_department_ids: [10], sets_budgets: true });
const JOB: SmallJob = {
  person: { id: 2, first_name: "Rayan", last_name: "Demo" },
  start_date: "2027-01-04",
  deadline: "2027-01-15",
  acceptance_criteria: "Le support tient",
};
const PENDING = { proposal_status: "pending_review" as const, status: "draft" as const, is_small_job_proposal: true };

beforeEach(() => {
  search = "";
  vi.clearAllMocks();
  vi.mocked(fetchMe).mockResolvedValue(me());
  vi.mocked(fetchMembers).mockResolvedValue([member(2, "Rayan", "Demo"), member(3, "Karim", "Demo")]);
  vi.mocked(fetchOrgUnits).mockResolvedValue([unit(10, "Mécanique", { type: "technical_department" })]);
  vi.mocked(fetchSubsystemsList).mockResolvedValue([]);
  vi.mocked(fetchWorkProjects).mockResolvedValue([{ id: 7, name: "[DEMO] EV 2027" } as ProjectProgress]);
  vi.mocked(createSmallJob).mockResolvedValue(workOrderDetail(42, "Support de capteur"));
  vi.mocked(approveSmallJob).mockResolvedValue(workOrderDetail(42, "Support de capteur"));
  vi.mocked(updateWorkOrder).mockResolvedValue(workOrderDetail(42, "Support de capteur"));
});

async function fill(user: ReturnType<typeof userEvent.setup>, deadlineLabel: string) {
  await user.type(await screen.findByLabelText("Titre"), "Support de capteur");
  await user.selectOptions(await screen.findByLabelText("Projet"), "7");
  await user.selectOptions(screen.getByLabelText("Département"), "10");
  await user.selectOptions(screen.getByLabelText("Personne"), "2");
  await user.clear(screen.getByLabelText("Date de début"));
  await user.type(screen.getByLabelText("Date de début"), "2027-01-04");
  await user.type(screen.getByLabelText(deadlineLabel), "2027-01-15");
  await user.type(screen.getByLabelText("C’est terminé quand…"), "Le support tient");
}

const SENT = {
  title: "Support de capteur",
  project: 7,
  department: 10,
  person: 2,
  start_date: "2027-01-04",
  deadline: "2027-01-15",
  acceptance_criteria: "Le support tient",
};

describe("NewSmallJob", () => {
  it("creates and starts it for a Head, with a budget of 1 unless changed", async () => {
    vi.mocked(fetchWorkMe).mockResolvedValue(HEAD);
    const user = userEvent.setup();
    renderWithProviders(<NewSmallJob />);
    await fill(user, "Échéance");
    expect(screen.getByLabelText("Budget (1 à 5)")).toHaveValue("1");
    await user.selectOptions(screen.getByLabelText("Budget (1 à 5)"), "2");
    await user.click(screen.getByRole("button", { name: "Créer et démarrer" }));
    await waitFor(() => expect(vi.mocked(createSmallJob).mock.calls[0][0]).toEqual({ ...SENT, budget_tier: 2 }));
    await waitFor(() => expect(replace).toHaveBeenCalledWith("/work/orders/42"));
  });

  it("starts with the project of the page it comes from, unless the season does not have it", async () => {
    vi.mocked(fetchWorkMe).mockResolvedValue(HEAD);
    search = "project=7";
    const { unmount } = renderWithProviders(<NewSmallJob />);
    await waitFor(() => expect(screen.getByLabelText("Projet")).toHaveValue("7"));
    unmount();

    search = "project=99";
    const user = userEvent.setup();
    renderWithProviders(<NewSmallJob />);
    await screen.findByRole("option", { name: "[DEMO] EV 2027" });
    expect(screen.getByLabelText("Projet")).toHaveValue("");
    await user.click(screen.getByRole("button", { name: "Créer et démarrer" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Projet"); // asked for, never sent as 99
    expect(createSmallJob).not.toHaveBeenCalled();
  });

  it("sends a proposal for anybody else: a suggested deadline, and nothing about a budget", async () => {
    vi.mocked(fetchWorkMe).mockResolvedValue(workMe());
    const user = userEvent.setup();
    renderWithProviders(<NewSmallJob />);
    await user.selectOptions(await screen.findByLabelText("Département"), "10");
    await fill(user, "Échéance suggérée");
    expect(screen.getByText(/ce sera une proposition/)).toBeInTheDocument();
    expect(document.body).not.toHaveTextContent(/budget/i);
    await user.click(screen.getByRole("button", { name: "Soumettre la proposition" }));
    await waitFor(() => expect(vi.mocked(createSmallJob).mock.calls[0][0]).toEqual(SENT));
  });

  it("shows no budget to a Head who may not see them", async () => {
    vi.mocked(fetchWorkMe).mockResolvedValue({ ...HEAD, sets_budgets: false });
    const user = userEvent.setup();
    renderWithProviders(<NewSmallJob />);
    await user.selectOptions(await screen.findByLabelText("Département"), "10");
    expect(screen.getByRole("button", { name: "Créer et démarrer" })).toBeInTheDocument();
    expect(document.body).not.toHaveTextContent(/budget/i);
  });

  it("says what is missing and sends nothing", async () => {
    vi.mocked(fetchWorkMe).mockResolvedValue(HEAD);
    const user = userEvent.setup();
    renderWithProviders(<NewSmallJob />);
    await user.click(await screen.findByRole("button", { name: "Créer et démarrer" }));
    expect(
      screen.getByText("Il manque : Titre, Projet, Département, Personne, Échéance, C’est terminé quand…."),
    ).toBeInTheDocument();
    await fill(user, "Échéance");
    await user.clear(screen.getByLabelText("Échéance"));
    await user.type(screen.getByLabelText("Échéance"), "2027-01-01");
    await user.click(screen.getByRole("button", { name: "Créer et démarrer" }));
    expect(screen.getByText("L’échéance ne peut pas précéder la date de début.")).toBeInTheDocument();
    expect(createSmallJob).not.toHaveBeenCalled();
  });
});

describe("Deciding on a small job", () => {
  it("lets the Head change the deadline while approving, from the inbox", async () => {
    vi.mocked(fetchWorkMe).mockResolvedValue(HEAD);
    vi.mocked(fetchProposals).mockResolvedValue({
      to_decide: { work_orders: [workOrder(42, "Support de capteur", PENDING)], deliverables: [], dependencies: [] },
      mine: { work_orders: [], deliverables: [], dependencies: [] },
    });
    vi.mocked(fetchWorkOrder).mockResolvedValue(
      workOrderDetail(42, "Support de capteur", { ...PENDING, small_job: JOB, budget_tier: null }),
    );
    const user = userEvent.setup();
    renderWithProviders(<ProposalsInbox />);
    await user.click(await screen.findByRole("button", { name: "Approuver" }));
    const dialog = await screen.findByRole("dialog");
    const deadline = await within(dialog).findByLabelText("Échéance");
    expect(deadline).toHaveValue("2027-01-15");
    await waitFor(() => expect(within(dialog).getByLabelText("Personne")).toHaveValue("2"));
    await user.clear(deadline);
    await user.click(within(dialog).getByRole("button", { name: "Approuver et démarrer" }));
    expect(within(dialog).getByText("Il manque : Échéance.")).toBeInTheDocument();
    expect(approveSmallJob).not.toHaveBeenCalled();
    await user.type(deadline, "2027-02-01");
    await user.click(within(dialog).getByRole("button", { name: "Approuver et démarrer" }));
    await waitFor(() =>
      expect(approveSmallJob).toHaveBeenCalledWith(42, {
        person: 2,
        start_date: "2027-01-04",
        deadline: "2027-02-01",
        acceptance_criteria: "Le support tient",
        budget_tier: 1,
        note: "",
      }),
    );
  });

  it("shows its author what was proposed, and lets them correct a rejected one", async () => {
    vi.mocked(fetchWorkMe).mockResolvedValue(workMe());
    vi.mocked(fetchWorkOrder).mockResolvedValue(
      workOrderDetail(42, "Support de capteur", {
        ...PENDING,
        proposal_status: "rejected",
        proposal_note: "Trop court",
        small_job: JOB,
        rights: { edit: true, submit_proposal: true },
      }),
    );
    const user = userEvent.setup();
    renderWithProviders(<WorkOrderView />);
    const banner = await screen.findByRole("region", { name: "Proposition" });
    expect(within(banner).getByText("Rayan Demo")).toBeInTheDocument();
    expect(within(banner).getByText("Le support tient")).toBeInTheDocument();
    expect(document.body).not.toHaveTextContent(/budget/i);
    await user.click(screen.getByRole("button", { name: "Modifier" }));
    const deadline = screen.getByLabelText("Échéance suggérée");
    await user.clear(deadline);
    await user.type(deadline, "2027-01-29");
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));
    await waitFor(() =>
      expect(updateWorkOrder).toHaveBeenCalledWith(
        42,
        expect.objectContaining({ small_job: expect.objectContaining({ person: 2, deadline: "2027-01-29" }) }),
      ),
    );
  });

  it("links back to the session it comes from, for whoever receives it", async () => {
    vi.mocked(fetchWorkMe).mockResolvedValue(workMe());
    vi.mocked(fetchWorkOrder).mockResolvedValue(
      workOrderDetail(42, "Support de capteur", { meeting: { id: 5, title: "Point électronique" } }),
    );
    renderWithProviders(<WorkOrderView />);
    expect(await screen.findByRole("link", { name: "Point électronique" })).toHaveAttribute("href", "/fr/meetings/5");
  });
});
