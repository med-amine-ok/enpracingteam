import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMembers, fetchOrgUnits } from "@/features/members/api";
import { fetchProjectCreating } from "@/features/work/api";
import { lifecycleStep, member, membership, project, role, unit } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { ProjectWizardEditor, ProjectWizardHub } from "./project-wizard";
import {
  commitWizardDraft,
  checkWizardEmails,
  createWizardDraft,
  discardWizardDraft,
  fetchWizardBootstrap,
  fetchWizardDraft,
  fetchWizardDrafts,
  saveWizardStep,
  validateWizardDraft,
  type WizardBootstrap,
  type WizardDraft,
} from "./wizard-api";

const router = { push: vi.fn() };

vi.mock("next/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("next/navigation")>()),
  useParams: () => ({ draftId: "draft-uuid-1" }),
}));
vi.mock("@/i18n/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/i18n/navigation")>()),
  useRouter: () => router,
}));
vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  fetchProjectCreating: vi.fn(),
}));
vi.mock("@/features/members/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/members/api")>()),
  fetchMembers: vi.fn(),
  fetchOrgUnits: vi.fn(),
}));
vi.mock("./wizard-api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./wizard-api")>()),
  fetchWizardBootstrap: vi.fn(),
  fetchWizardDrafts: vi.fn(),
  createWizardDraft: vi.fn(),
  fetchWizardDraft: vi.fn(),
  discardWizardDraft: vi.fn(),
  saveWizardStep: vi.fn(),
  checkWizardEmails: vi.fn(),
  validateWizardDraft: vi.fn(),
  commitWizardDraft: vi.fn(),
}));

const rootUnit = unit(1, "ENP Racing Team", { code: "enp-racing-team", type: "root", parent: null });
const deptProjet = unit(4, "Project Department", { code: "dept-projet", type: "club_department", parent: 1 });
const deptMedia = unit(6, "Media Department", { code: "dept-media", type: "club_department", parent: 1 });
const fsTeam = unit(10, "Formula Student Team", { code: "fs-team", type: "technical_team", parent: 4 });
const fsElec = unit(15, "Electronics", {
  code: "fs-electronics",
  type: "technical_department",
  parent: 10,
  member_count: 8,
});
const fsTeamBoard = unit(17, "Team Board", {
  code: "fs-team-board",
  type: "technical_department",
  parent: 10,
  member_count: 4,
});
const rovTeam = unit(16, "MATE ROV Team", { code: "rov-team", type: "technical_team", parent: 4 });

const elecLeadRole = role(27, "Electronics Lead Engineer", {
  role_type: "head_of_department",
  scope: "technical",
  is_leadership: true,
});
const elecEngRole = role(32, "Electronics Engineer", {
  role_type: "member",
  scope: "technical",
});
const teamLeadRole = role(19, "Team Lead", {
  role_type: "admin",
  scope: "technical",
  is_leadership: true,
  can_be_project_manager: true,
});
const chiefEngRole = role(20, "Chief Engineer", {
  role_type: "admin",
  scope: "technical",
  is_leadership: true,
});
const mediaMemberRole = role(14, "Producer", {
  role_type: "member",
  scope: "club",
});

const ibrahim = member(16, "Ibrahim", "Khial", {
  memberships: [membership(fsElec, elecLeadRole, { is_primary: true })],
});
const yanir = member(58, "Yanir", "Louni", {
  memberships: [membership(fsElec, elecEngRole, { is_primary: true, member_level: "main" })],
});
const youcef = member(6, "Youcef", "Bengoumida", {
  memberships: [membership(fsTeamBoard, teamLeadRole, { is_primary: false })],
});
const aimen = member(9, "Aimen", "Hamour", {
  memberships: [membership(fsTeamBoard, chiefEngRole, { is_primary: true })],
});
const lina = member(1, "Lina", "Media", {
  memberships: [membership(deptMedia, mediaMemberRole, { is_primary: true, member_level: "main" })],
});

const clubDraft: WizardDraft = {
  id: "draft-uuid-1",
  created_by_id: 1,
  created_by_email: "admin@example.invalid",
  created_by_name: "Lina Media",
  workflow_type: "club",
  status: "in_progress",
  current_step: "basics",
  allowed_steps: ["basics", "org_structure", "roles", "members_assignments"],
  version: 1,
  payload: {},
  committed_project_id: null,
  committed_project_name: null,
  commit_summary: {},
  committed_at: null,
  created_at: "2026-10-01T10:00:00Z",
  updated_at: "2026-10-01T10:00:00Z",
};

const adminRights: WizardBootstrap["rights"] = {
  can_create_programs: true,
  can_create_parts: true,
  can_create_club_projects: true,
  can_create_units: true,
  can_create_roles: true,
  can_name_manager: true,
  unit_ids: [4, 6, 10, 16],
  member_unit_ids: [4, 6, 10, 15, 16, 17],
  assignable_role_ids: [14, 19, 20, 27, 32],
};
const mayCreate = { can_create: true, can_name_manager: true, can_use_wizard: true, unit_ids: [4, 6, 10, 16] };

const sampleBootstrap: WizardBootstrap = {
  rights: adminRights,
  seasons: [{ id: 1, code: "s2026-2027", year: 2027, label: "2026-2027", is_active: true }],
  org_units: [
    {
      id: 1,
      code: "enp-racing-team",
      name: "ENP Racing Team",
      type: "root",
      parent: null,
      children: [
        {
          id: 4,
          code: "dept-projet",
          name: "Project Department",
          type: "club_department",
          parent: 1,
          children: [
            {
              id: 10,
              code: "fs-team",
              name: "Formula Student Team",
              type: "technical_team",
              parent: 4,
              children: [
                {
                  id: 15,
                  code: "fs-electronics",
                  name: "Electronics",
                  type: "technical_department",
                  parent: 10,
                  member_count: 8,
                  children: [],
                },
                {
                  id: 17,
                  code: "fs-team-board",
                  name: "Team Board",
                  type: "technical_department",
                  parent: 10,
                  member_count: 4,
                  children: [],
                },
              ],
            },
            {
              id: 16,
              code: "rov-team",
              name: "MATE ROV Team",
              type: "technical_team",
              parent: 4,
              children: [],
            },
          ],
        },
        {
          id: 6,
          code: "dept-media",
          name: "Media Department",
          type: "club_department",
          parent: 1,
          children: [],
        },
      ],
    },
  ],
  defaults: {
    root_org_unit_id: 1,
    project_department_id: 4,
    default_technical_parent_id: 4,
  },
  program_team_board_defaults: {
    department: { name: "Team Board", short_name: "TB", type: "technical_department" },
    team_lead_role: {
      name: "Team Lead",
      role_type: "admin",
      scope: "technical",
      permission_group_id: 1,
      permission_group_name: "Admins",
      default_scope_level: "branch",
      can_be_project_manager: true,
      is_leadership: true,
      mandatory: true,
    },
    team_manager_role: {
      name: "Team Manager",
      role_type: "admin",
      scope: "technical",
      permission_group_id: 1,
      permission_group_name: "Admins",
      default_scope_level: "branch",
      can_be_project_manager: false,
      is_leadership: true,
      mandatory: false,
    },
  },
  programs: [
    {
      id: 1,
      code: "fs-2027",
      name: "Formula Student 2026-2027",
      project_type: "technical",
      hierarchy_role: "program",
      org_unit_id: 10,
      org_unit__code: "fs-team",
      org_unit__name: "Formula Student Team",
      season_id: 1,
      status: "active",
      department_ids: [15, 17],
      role_ids: [27, 32],
      member_ids: [16, 58, 6, 9],
    },
    {
      id: 4,
      code: "rov-2027",
      name: "MATE ROV Pioneer 2027",
      project_type: "technical",
      hierarchy_role: "program",
      org_unit_id: 16,
      org_unit__code: "rov-team",
      org_unit__name: "MATE ROV Team",
      season_id: 1,
      status: "planned",
      department_ids: [],
      role_ids: [],
      member_ids: [],
    },
  ],
  technical_programs: [
    {
      id: 1,
      code: "fs-2027",
      name: "Formula Student 2026-2027",
      project_type: "technical",
      hierarchy_role: "program",
      org_unit_id: 10,
      org_unit__code: "fs-team",
      org_unit__name: "Formula Student Team",
      season_id: 1,
      status: "active",
      department_ids: [15, 17],
      role_ids: [27, 32],
      member_ids: [16, 58, 6, 9],
    },
    {
      id: 4,
      code: "rov-2027",
      name: "MATE ROV Pioneer 2027",
      project_type: "technical",
      hierarchy_role: "program",
      org_unit_id: 16,
      org_unit__code: "rov-team",
      org_unit__name: "MATE ROV Team",
      season_id: 1,
      status: "planned",
      department_ids: [],
      role_ids: [],
      member_ids: [],
    },
  ],
  technical_projects: [
    {
      id: 1,
      code: "fs-2027",
      name: "Formula Student 2026-2027",
      project_type: "technical",
      hierarchy_role: "program",
      parent_project_id: null,
      parent_project_name: null,
      org_unit_id: 10,
      org_unit_name: "Formula Student Team",
      status: "active",
    },
    {
      id: 3,
      code: "ev-2027",
      name: "Formula Student EV 2027",
      project_type: "technical",
      hierarchy_role: "part",
      parent_project_id: 1,
      parent_project_name: "Formula Student 2026-2027",
      org_unit_id: 10,
      org_unit_name: "Formula Student Team",
      status: "active",
    },
    {
      id: 4,
      code: "rov-2027",
      name: "MATE ROV Pioneer 2027",
      project_type: "technical",
      hierarchy_role: "program",
      parent_project_id: null,
      parent_project_name: null,
      org_unit_id: 16,
      org_unit_name: "MATE ROV Team",
      status: "planned",
    },
  ],
  blueprint_projects: [
    {
      id: 3,
      code: "ev-2027",
      name: "Formula Student EV 2027",
      project_type: "technical",
      hierarchy_role: "part",
      org_unit_id: 10,
      org_unit_name: "Formula Student Team",
      subsystems_tree: [],
    },
  ],
  existing_subsystems: [
    {
      id: 18,
      code: "ev-hv-battery-bms",
      name: "HV Battery & BMS",
      description: "",
      project_id: 3,
      project_name: "Formula Student EV 2027",
      org_unit_id: 15,
      org_unit_name: "Electronics",
      parent_subsystem_id: null,
      status: "active",
      lifecycle_steps: [
        { id: 1, step_order: 1, name: "Étude & recherche", is_validation_step: false, is_custom: false },
        { id: 4, step_order: 2, name: "Validation par le chef", is_validation_step: true, is_custom: false },
      ],
      active_members: [{ member_id: 58, member_level: "main" }],
    },
  ],
  department_roles: { "15": [27, 32], "17": [19, 20] },
  department_members: {
    "15": [
      {
        member_id: 16,
        first_name: "Ibrahim",
        last_name: "Khial",
        email: "ibrahim@example.invalid",
        role_id: 27,
        role_name: "Electronics Lead Engineer",
        role_type: "head_of_department",
        member_level: null,
      },
      {
        member_id: 58,
        first_name: "Yanir",
        last_name: "Louni",
        email: "yanir@example.invalid",
        role_id: 32,
        role_name: "Electronics Engineer",
        role_type: "member",
        member_level: "main",
      },
    ],
    "17": [
      {
        member_id: 6,
        first_name: "Youcef",
        last_name: "Bengoumida",
        email: "youcef@example.invalid",
        role_id: 19,
        role_name: "Team Lead",
        role_type: "admin",
        member_level: null,
      },
      {
        member_id: 9,
        first_name: "Aimen",
        last_name: "Hamour",
        email: "aimen@example.invalid",
        role_id: 20,
        role_name: "Chief Engineer",
        role_type: "admin",
        member_level: null,
      },
    ],
  },
  lifecycle_steps: [
    lifecycleStep(1, "Étude & recherche"),
    lifecycleStep(2, "Conception CAD"),
    lifecycleStep(4, "Validation par le chef", { is_validation_step: true, requires_validation: true }),
  ],
  roles: [elecLeadRole, elecEngRole, teamLeadRole, chiefEngRole, mediaMemberRole],
  permission_groups: [
    {
      id: 1,
      name: "Department Heads",
      category: "operational",
      description: "Department head",
      scope_summary: "Department",
      grants_django_admin_staff: true,
      permissions_count: 10,
    },
    {
      id: 2,
      name: "Members",
      category: "operational",
      description: "Regular member",
      scope_summary: "Standard access",
      grants_django_admin_staff: false,
      permissions_count: 15,
    },
  ],
  workflow_steps: {
    club: ["basics", "org_structure", "roles", "members_assignments"],
    technical: ["basics", "org_structure", "child_departments", "subsystems", "roles", "members_assignments"],
  },
};

const technicalSteps = ["basics", "org_structure", "child_departments", "subsystems", "roles", "members_assignments"];

/** A Part of Formula Student 2026-2027 that already uses its Electronics department. */
const partDraft: WizardDraft = {
  ...clubDraft,
  workflow_type: "technical",
  allowed_steps: technicalSteps,
  payload: {
    basics: {
      name: "FS IC 2027",
      project_type: "technical",
      hierarchy_role: "part",
      parent_project_id: 1,
      season_id: 1,
    },
    org_structure: { mode: "existing", existing_org_unit_id: 10, new_org_unit: null, participating_org_unit_ids: [] },
    child_departments: { existing_org_unit_ids: [15], new_departments: [] },
    subsystems: { selected_existing_subsystems: [], new_subsystems: [] },
    roles: { selected_roles: [], new_roles: [] },
    members_assignments: {},
  },
};

const programDraft: WizardDraft = {
  ...clubDraft,
  workflow_type: "technical",
  allowed_steps: technicalSteps,
  payload: { basics: { name: "Solar Drone 2028", project_type: "technical", hierarchy_role: "program" } },
};

const emptyValidation = {
  is_valid: true,
  errors: [],
  errors_by_step: {},
  warnings: [],
  creation_summary: {},
  preview_tree: {},
};

/** The server keeps each saved step and answers with the new draft. */
function openDraft(draft: WizardDraft, stepErrors: Record<string, string> = {}) {
  let current = draft;
  vi.mocked(fetchWizardDraft).mockImplementation(async () => current);
  vi.mocked(saveWizardStep).mockImplementation(async (_id, stepKey, version, data) => {
    expect(version).toBe(current.version);
    current = {
      ...current,
      version: version + 1,
      current_step: stepKey,
      payload: { ...(current.payload as Record<string, unknown>), [stepKey]: data },
    };
    const message = stepErrors[stepKey];
    return {
      draft: current,
      step_errors: message ? [{ step_key: stepKey, field: "raw_field", message, item_ref: null }] : [],
      step_warnings: [],
    };
  });
  return renderWithProviders(<ProjectWizardEditor />);
}

const goTo = (user: ReturnType<typeof userEvent.setup>, name: RegExp) =>
  user.click(screen.getByRole("button", { name }));
const lastSaved = (stepKey: string) =>
  vi
    .mocked(saveWizardStep)
    .mock.calls.filter((call) => call[1] === stepKey)
    .at(-1)?.[3];

describe("ProjectWizard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(fetchProjectCreating).mockResolvedValue(mayCreate);
    vi.mocked(fetchMembers).mockResolvedValue([ibrahim, yanir, youcef, aimen, lina]);
    vi.mocked(fetchOrgUnits).mockResolvedValue([rootUnit, deptProjet, deptMedia, fsTeam, fsElec, fsTeamBoard, rovTeam]);
    vi.mocked(fetchWizardDrafts).mockResolvedValue([clubDraft]);
    vi.mocked(createWizardDraft).mockResolvedValue(clubDraft);
    vi.mocked(fetchWizardBootstrap).mockResolvedValue(sampleBootstrap);
    vi.mocked(fetchWizardDraft).mockResolvedValue(clubDraft);
    vi.mocked(validateWizardDraft).mockResolvedValue(emptyValidation);
    vi.mocked(checkWizardEmails).mockResolvedValue({ existing: [], available: [], invalid: [] });
  });

  it("keeps people who create no project out of the hub", async () => {
    vi.mocked(fetchProjectCreating).mockResolvedValue({
      can_create: false,
      can_name_manager: false,
      can_use_wizard: false,
      unit_ids: [],
    });
    renderWithProviders(<ProjectWizardHub />);
    expect(
      await screen.findByText("Seuls le Board, le Team Manager et les chefs d'unité créent les projets."),
    ).toBeInTheDocument();
    expect(fetchWizardBootstrap).not.toHaveBeenCalled();
  });

  it("starts a project and asks before discarding a draft", async () => {
    const user = userEvent.setup();
    renderWithProviders(<ProjectWizardHub />);
    expect(await screen.findByRole("link", { name: "Reprendre" })).toHaveAttribute(
      "href",
      "/fr/projects/wizard/draft-uuid-1",
    );
    await user.click(screen.getByRole("button", { name: "Abandonner" }));
    expect(discardWizardDraft).not.toHaveBeenCalled();
    await user.click(screen.getByRole("button", { name: "Garder le brouillon" }));
    expect(screen.queryByRole("button", { name: "Abandonner le brouillon" })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Abandonner" }));
    await user.click(screen.getByRole("button", { name: "Abandonner le brouillon" }));
    await waitFor(() => expect(discardWizardDraft).toHaveBeenCalledWith("draft-uuid-1"));

    await user.click(screen.getByRole("button", { name: "Nouveau projet technique" }));
    await waitFor(() => expect(createWizardDraft).toHaveBeenCalledWith("technical"));
    expect(router.push).toHaveBeenCalledWith("/projects/wizard/draft-uuid-1");
  });

  it("offers a team manager only the Parts of their Programs", async () => {
    vi.mocked(fetchWizardBootstrap).mockResolvedValue({
      ...sampleBootstrap,
      rights: {
        ...adminRights,
        can_create_programs: false,
        can_create_club_projects: false,
        can_create_units: false,
        can_create_roles: false,
      },
    });
    const hub = renderWithProviders(<ProjectWizardHub />);
    expect(await screen.findByRole("button", { name: "Nouveau projet technique" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Nouveau projet club" })).not.toBeInTheDocument();
    hub.unmount();

    const user = userEvent.setup();
    openDraft({ ...partDraft, payload: {} });
    const hierarchy = await screen.findByLabelText("Hiérarchie");
    expect([...hierarchy.querySelectorAll("option")].map((o) => o.value)).toEqual(["part"]);
    await user.selectOptions(screen.getByLabelText("Programme technique parent"), "1");
    await goTo(user, /3\. Départements/);
    await user.click(await screen.findByRole("checkbox", { name: /Electronics/ }));
    await goTo(user, /5\. Rôles/);
    expect(await screen.findByText("Electronics Engineer")).toBeInTheDocument();
    expect(screen.queryByLabelText("Nom du rôle")).not.toBeInTheDocument();
  });

  it("creates a club project linked to a technical one", async () => {
    const user = userEvent.setup();
    vi.mocked(commitWizardDraft).mockResolvedValue({
      idempotent_replay: false,
      project: project(99, "Sponsoring EV", { project_type: "club" }),
      summary: {},
    });
    openDraft(clubDraft);
    const name = await screen.findByLabelText("Nom du projet");
    expect(screen.queryByLabelText("Hiérarchie")).not.toBeInTheDocument();
    await user.type(name, "Sponsoring EV");
    await user.selectOptions(screen.getByLabelText("Lié à (projet technique)"), "3");
    await user.click(screen.getByRole("button", { name: "Enregistrer et continuer" }));
    expect(await screen.findByLabelText("Unité responsable")).toBeInTheDocument();
    expect(lastSaved("basics")).toMatchObject({
      name: "Sponsoring EV",
      project_type: "club",
      hierarchy_role: null,
      related_technical_project_id: 3,
    });

    await goTo(user, /Revue & Lancement/);
    expect(await screen.findByText("Tout est prêt, vous pouvez créer le projet.")).toBeInTheDocument();
    expect(validateWizardDraft).toHaveBeenLastCalledWith("draft-uuid-1", "active");
    await user.selectOptions(screen.getByLabelText("Statut au lancement"), "planned");
    await waitFor(() => expect(validateWizardDraft).toHaveBeenLastCalledWith("draft-uuid-1", "planned"));
    await user.click(await screen.findByRole("button", { name: "Créer le projet" }));
    expect(await screen.findByText("Le projet « Sponsoring EV » a été créé avec succès.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ouvrir le projet" })).toHaveAttribute("href", "/fr/projects/99");
  });

  it("saves the step when it is left, even backwards or with errors, but Next waits for a right step", async () => {
    const user = userEvent.setup();
    openDraft(partDraft, { basics: "La date de fin est avant le début." });
    await user.type(await screen.findByLabelText("Description (facultative)"), "Voiture thermique");
    await user.click(screen.getByRole("button", { name: "Enregistrer et continuer" }));
    expect(await screen.findByText("La date de fin est avant le début.")).toBeInTheDocument();
    expect(screen.queryByText(/raw_field/)).not.toBeInTheDocument();
    expect(screen.getByLabelText("Description (facultative)")).toHaveValue("Voiture thermique");

    await user.type(screen.getByLabelText("Description (facultative)"), " 2027");
    await goTo(user, /3\. Départements/);
    expect(await screen.findByRole("checkbox", { name: /Electronics/ })).toBeChecked();
    expect(lastSaved("basics")).toMatchObject({ description: "Voiture thermique 2027", season_id: null });

    const saves = vi.mocked(saveWizardStep).mock.calls.length;
    await user.click(screen.getByRole("button", { name: "Retour" }));
    expect(await screen.findByText("Équipe technique héritée du Programme parent")).toBeInTheDocument();
    expect(saveWizardStep).toHaveBeenCalledTimes(saves);
  });

  it("saves what changed when the page is left through the menu", async () => {
    const user = userEvent.setup();
    const view = openDraft(partDraft);
    await user.type(await screen.findByLabelText("Description (facultative)"), "Essai");
    expect(saveWizardStep).not.toHaveBeenCalled();
    view.unmount();
    await waitFor(() => expect(lastSaved("basics")).toMatchObject({ description: "Essai" }));
  });

  it("warns about a name typed in an Add form but not added", async () => {
    const user = userEvent.setup();
    openDraft(partDraft);
    await screen.findByLabelText("Nom du projet");
    await goTo(user, /3\. Départements/);
    await user.type(await screen.findByLabelText("Nom du département"), "Moteur");
    await goTo(user, /4\. Sous-systèmes/);
    expect(screen.getByText(/« Moteur » est saisi mais pas encore ajouté/)).toBeInTheDocument();
    expect(screen.getByLabelText("Nom du département")).toHaveValue("Moteur");
    await user.click(screen.getByRole("button", { name: "Continuer sans l'ajouter" }));
    expect(await screen.findByLabelText("Nom du sous-système")).toBeInTheDocument();
  });

  it("takes the unit and the season of the Program for a Part", async () => {
    openDraft(partDraft);
    const user = userEvent.setup();
    const parent = await screen.findByLabelText("Programme technique parent");
    expect(within(parent).queryByRole("option", { name: /Formula Student EV 2027/ })).not.toBeInTheDocument();
    expect(screen.getByLabelText("Saison")).toHaveValue("2026-2027");
    expect(screen.getByLabelText("Saison")).toHaveAttribute("readonly");
    // Another Program has another unit: the departments of the first one go.
    await user.selectOptions(parent, "4");
    await goTo(user, /3\. Départements/);
    expect(await screen.findByText(/n'a pas encore de départements/)).toBeInTheDocument();
    expect(lastSaved("child_departments")).toMatchObject({ existing_org_unit_ids: [] });
  });

  it("makes a chosen subsystem a separate one and refuses the same name twice in a department", async () => {
    const user = userEvent.setup();
    openDraft(partDraft);
    await screen.findByLabelText("Nom du projet");
    await goTo(user, /4\. Sous-systèmes/);
    const choice = await screen.findByRole("button", { name: /HV Battery & BMS \(Formula Student EV 2027\)/ });
    await user.click(choice);
    expect(screen.getByText("Séparé de Formula Student EV 2027")).toBeInTheDocument();
    await user.type(screen.getByLabelText("Nom du sous-système"), "hv battery & bms");
    await user.selectOptions(screen.getByLabelText("Département"), "15");
    expect(screen.getByText(/existe déjà dans ce département pour ce projet/)).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Ajouter un sous-système" })).toBeDisabled();
    await user.clear(screen.getByLabelText("Nom du sous-système"));
    await goTo(user, /5\. Rôles/);
    await waitFor(() =>
      expect(lastSaved("subsystems")).toMatchObject({
        selected_existing_subsystems: [{ source_subsystem_id: 18, org_unit_ref: 15 }],
      }),
    );
  });

  it("keeps the head of an existing department and lets members be ticked with their role", async () => {
    const user = userEvent.setup();
    openDraft({
      ...partDraft,
      payload: {
        ...(partDraft.payload as Record<string, unknown>),
        subsystems: {
          selected_existing_subsystems: [],
          new_subsystems: [
            { temp_id: "tmp-sub-1", name: "Wiring", org_unit_ref: 15, lifecycle_steps: { mode: "default" } },
          ],
        },
      },
    });
    await screen.findByLabelText("Nom du projet");
    await goTo(user, /5\. Rôles/);
    const roles = await screen.findByRole("region", { name: "Electronics" });
    expect(within(roles).getByText("Electronics Lead Engineer")).toBeInTheDocument();
    expect(within(roles).getByText("Ne change pas")).toBeInTheDocument();
    expect(screen.queryByLabelText(/^Sous-système/)).not.toBeInTheDocument();
    // Only member roles can be added to a department that has its head.
    await user.selectOptions(screen.getByLabelText("Département"), "15");
    expect(screen.getByRole("radio", { name: /^Membre/ })).toBeChecked();
    expect(screen.getByRole("radio", { name: /déjà son rôle de chef : Electronics Lead Engineer/ })).toBeDisabled();
    expect(screen.getByRole("radio", { name: /^Administrateur|^Admin/ })).toBeDisabled();

    await goTo(user, /6\. Membres & Affectations/);
    const team = await screen.findByRole("region", { name: "Electronics" });
    expect(within(team).getByText("Ibrahim Khial")).toBeInTheDocument();
    expect(within(team).queryByRole("checkbox", { name: "Ibrahim Khial" })).not.toBeInTheDocument();
    expect(within(team).queryByText("Chef à désigner")).not.toBeInTheDocument();
    expect(within(team).queryByRole("button", { name: "Wiring" })).not.toBeInTheDocument();
    await user.click(within(team).getByRole("checkbox", { name: "Yanir Louni" }));
    await user.click(within(team).getByRole("button", { name: "Wiring" }));
    expect(within(team).getByRole("button", { name: "Wiring" })).toHaveAttribute("aria-pressed", "true");
    // Nobody can be made head or admin there.
    expect(within(team).queryByLabelText(/Chef du département/)).not.toBeInTheDocument();
    await user.click(within(team).getByRole("button", { name: "Ajouter des membres" }));
    expect(within(team).getByText("Rôle donné : Electronics Engineer")).toBeInTheDocument();
    expect(within(team).queryByRole("checkbox", { name: /Ibrahim/ })).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Enregistrer et continuer" }));
    await waitFor(() =>
      expect(lastSaved("members_assignments")).toMatchObject({
        existing_member_ids: [58],
        org_memberships: [{ member_ref: 58, org_unit_ref: 15, role_ref: 32, member_level: "main" }],
        subsystem_assignments: [{ member_ref: 58, subsystem_ref: "tmp-sub-1", member_level: "main" }],
      }),
    );
  });

  it("gives a department its own roles only, and asks no head of a Team Board", async () => {
    const user = userEvent.setup();
    const tree = structuredClone(sampleBootstrap.org_units) as Array<Record<string, unknown>>;
    const children = (node: Record<string, unknown>) => node.children as Array<Record<string, unknown>>;
    const team = children(children(tree[0])[0])[0];
    children(team)[1].is_team_board = true;
    children(team).push({ id: 18, name: "Aero", type: "technical_department", parent: 10, children: [] });
    vi.mocked(fetchWizardBootstrap).mockResolvedValue({
      ...sampleBootstrap,
      org_units: tree as WizardBootstrap["org_units"],
    });
    openDraft({
      ...partDraft,
      payload: {
        ...(partDraft.payload as Record<string, unknown>),
        child_departments: { existing_org_unit_ids: [17, 18], new_departments: [] },
        // An older draft gave the Team Board a head with a title from another department.
        members_assignments: {
          existing_member_ids: [58],
          org_memberships: [{ member_ref: 58, org_unit_ref: 17, role_ref: 27, member_level: null }],
        },
      },
    });
    await screen.findByLabelText("Nom du projet");
    await goTo(user, /6\. Membres & Affectations/);
    const board = await screen.findByRole("region", { name: "Team Board" });
    expect(within(board).queryByLabelText(/Chef du département/)).not.toBeInTheDocument();
    expect(within(board).queryByText("Chef à désigner")).not.toBeInTheDocument();
    expect(within(board).getByText(/n'a pas de rôle de membre/)).toBeInTheDocument();
    await user.click(within(board).getByRole("button", { name: "Retirer Yanir Louni" }));
    expect(within(board).queryByText("Electronics Lead Engineer")).not.toBeInTheDocument();
    const aero = screen.getByRole("region", { name: "Aero" });
    expect(within(aero).getByText(/n'a pas de rôle de chef/)).toBeInTheDocument();
    expect(within(aero).queryByRole("combobox")).not.toBeInTheDocument();

    // The missing roles are added in the Roles step.
    await goTo(user, /5\. Rôles/);
    const boardRoles = await screen.findByRole("region", { name: "Team Board" });
    expect(within(boardRoles).queryByRole("button", { name: /Team Manager/ })).not.toBeInTheDocument();
    await user.click(within(boardRoles).getByRole("button", { name: "Ajouter le rôle « Team Board Member »" }));
    await user.click(
      within(screen.getByRole("region", { name: "Aero" })).getByRole("button", { name: /Aero Lead.*Aero Member/ }),
    );
    await goTo(user, /6\. Membres & Affectations/);
    await user.click(
      within(await screen.findByRole("region", { name: "Team Board" })).getByRole("button", {
        name: "Ajouter des membres",
      }),
    );
    expect(screen.getByText("Rôle donné : Team Board Member")).toBeInTheDocument();
    expect(screen.getByLabelText("Chef du département (Aero Lead)")).toBeInTheDocument();
  });

  it("asks for the head and the members of a new department of a Part", async () => {
    const user = userEvent.setup();
    openDraft(partDraft);
    await screen.findByLabelText("Nom du projet");
    await goTo(user, /3\. Départements/);
    await user.type(await screen.findByLabelText("Nom du département"), "Moteur");
    await user.click(screen.getByRole("button", { name: "Ajouter un nouveau département enfant" }));
    await goTo(user, /6\. Membres & Affectations/);
    const team = await screen.findByRole("region", { name: "Moteur" });
    expect(within(team).getByText("Chef à désigner")).toBeInTheDocument();
    expect(within(team).getByText("Membre à ajouter")).toBeInTheDocument();
    // One head only: someone else takes the place.
    const head = within(team).getByLabelText("Chef du département (Moteur Lead)");
    await user.selectOptions(head, "9");
    await user.selectOptions(head, "6");
    expect(head).toHaveValue("6");
    await user.click(within(team).getByRole("button", { name: "Ajouter des membres" }));
    await user.type(within(team).getByLabelText("Chercher des personnes"), "producer");
    await user.click(within(team).getByRole("checkbox", { name: /Lina Media/ }));
    await user.clear(within(team).getByLabelText("Chercher des personnes"));
    await user.click(within(team).getByRole("checkbox", { name: /Yanir Louni/ }));
    expect(within(team).queryByText("Chef à désigner")).not.toBeInTheDocument();
    expect(within(team).queryByText("Membre à ajouter")).not.toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Enregistrer et continuer" }));
    await waitFor(() =>
      expect(lastSaved("members_assignments")).toMatchObject({
        existing_member_ids: [6, 1, 58],
        org_memberships: [
          { member_ref: 6, member_level: null },
          { member_ref: 1, member_level: "main" },
          { member_ref: 58, member_level: "main" },
        ],
      }),
    );

    // Removing the department takes its roles and its people away.
    await goTo(user, /3\. Départements/);
    await user.click(await screen.findByRole("button", { name: "Retirer" }));
    await goTo(user, /Revue/);
    await screen.findByText("Tout est prêt, vous pouvez créer le projet.");
    expect(lastSaved("roles")).toMatchObject({ new_roles: [] });
    expect(lastSaved("members_assignments")).toMatchObject({ org_memberships: [], project_members: [] });
  });

  it("keeps the role and the manager when an invited person is already a member", async () => {
    const user = userEvent.setup();
    vi.mocked(checkWizardEmails).mockResolvedValue({
      existing: [{ email: "lina@example.invalid", member_id: 1, first_name: "Lina", last_name: "Media" }],
      available: [],
      invalid: [],
    } as unknown as Awaited<ReturnType<typeof checkWizardEmails>>);
    openDraft(partDraft);
    await screen.findByLabelText("Nom du projet");
    await goTo(user, /6\. Membres & Affectations/);
    await user.type(await screen.findByLabelText("Prénom"), "Lina");
    await user.type(screen.getByLabelText("Nom"), "M");
    await user.type(screen.getByLabelText("E-mail"), "Lina@example.invalid");
    await user.click(screen.getByRole("button", { name: "Ajouter l'invitation" }));
    await user.selectOptions(screen.getByLabelText(/Chef de projet/), "tmp-mem-1");
    const team = screen.getByRole("region", { name: "Electronics" });
    await user.click(within(team).getByRole("button", { name: "Ajouter des membres" }));
    await user.click(within(team).getByRole("checkbox", { name: /^Lina M(?!edia)/ }));
    await user.click(await screen.findByRole("button", { name: "Utiliser le membre existant" }));
    await user.click(screen.getByRole("button", { name: "Enregistrer et continuer" }));
    await waitFor(() =>
      expect(lastSaved("members_assignments")).toMatchObject({
        existing_member_ids: [1],
        new_members: [],
        project_manager_ref: 1,
        org_memberships: [{ member_ref: 1, org_unit_ref: 15, role_ref: 32 }],
      }),
    );
  });

  it("creates a Program in its own new unit, named after it", async () => {
    const user = userEvent.setup();
    openDraft(programDraft);
    const name = await screen.findByLabelText("Nom du projet");
    await user.clear(name);
    await user.type(name, "Drone 2028");
    await goTo(user, /2\. Structure/);
    expect(await screen.findByLabelText("Nom de la nouvelle unité")).toHaveValue("Drone 2028");
    expect(screen.queryByText("Utiliser une unité existante")).not.toBeInTheDocument();

    await goTo(user, /3\. Départements/);
    expect(await screen.findByText("Automatique · Obligatoire")).toBeInTheDocument();
    expect(screen.queryByText("Electronics")).not.toBeInTheDocument();
    await user.type(screen.getByLabelText("Nom du département"), "Avionics");
    await user.click(screen.getByRole("button", { name: "Ajouter un nouveau département enfant" }));

    await goTo(user, /4\. Sous-systèmes/);
    await user.type(await screen.findByLabelText("Nom du sous-système"), "Flight Controller");
    await user.selectOptions(screen.getByLabelText("Département"), "tmp-org-dept-1");
    await user.click(screen.getByRole("button", { name: "Ajouter un sous-système" }));
    expect(screen.getByText("Flight Controller", { selector: "span" })).toBeInTheDocument();

    await goTo(user, /5\. Rôles/);
    // A new department has its head and member roles; a second head role is not offered.
    const avionics = await screen.findByRole("region", { name: "Avionics" });
    expect(within(avionics).getByText("Avionics Lead")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Département"), "tmp-org-dept-1");
    expect(screen.getByRole("radio", { name: /déjà son rôle de chef : Avionics Lead/ })).toBeDisabled();
    await user.type(screen.getByLabelText("Titre affiché"), "Pilot");
    await user.click(screen.getByRole("button", { name: "Ajouter un rôle" }));
    await user.click(within(avionics).getByRole("button", { name: "Retirer Avionics Lead" }));
    expect(screen.getByRole("radio", { name: /^Chef de département/ })).toBeEnabled();
    await user.click(within(avionics).getByRole("button", { name: "Ajouter le rôle « Avionics Lead »" }));
    expect(screen.queryByLabelText(/^Sous-système/)).not.toBeInTheDocument();

    await goTo(user, /6\. Membres & Affectations/);
    await user.selectOptions(await screen.findByLabelText("Team Lead — Chef de projet (obligatoire)"), "6");
    const manager = screen.getByLabelText("Team Manager (facultatif)");
    expect(within(manager).queryByRole("option", { name: "Youcef Bengoumida" })).not.toBeInTheDocument();
    expect(screen.queryByText("Team Lead à désigner")).not.toBeInTheDocument();

    // One person can hold several roles, and keeps their subsystems while one of them is a member role.
    const team = screen.getByRole("region", { name: "Avionics" });
    expect(within(team).getByText(/Personne pour l'instant sur : Flight Controller/)).toBeInTheDocument();
    await user.click(within(team).getByRole("button", { name: "Ajouter des membres" }));
    await user.click(within(team).getByRole("checkbox", { name: /Yanir Louni/ }));
    await user.selectOptions(within(team).getByLabelText("Rôle à donner"), "Pilot (Membre)");
    await user.click(within(team).getByRole("checkbox", { name: /Yanir Louni/ }));
    await user.click(within(team).getByRole("button", { name: "Flight Controller" }));
    await user.selectOptions(within(team).getByLabelText("Niveau de Yanir Louni"), "junior");
    await user.click(within(team).getByRole("button", { name: "Retirer le rôle Avionics Member de Yanir Louni" }));
    await user.click(screen.getByRole("button", { name: "Enregistrer et continuer" }));
    await waitFor(() => {
      const saved = lastSaved("members_assignments") as {
        project_manager_ref: number;
        org_memberships: { member_ref: number; member_level: string | null }[];
      };
      expect(saved).toMatchObject({
        project_manager_ref: 6,
        subsystem_assignments: [{ member_ref: 58, member_level: "junior" }],
      });
      expect(saved.org_memberships.map((row) => [row.member_ref, row.member_level])).toEqual([
        [6, null],
        [58, "junior"],
      ]);
    });
  });

  it("does not say a head is missing in an existing club unit that has one", async () => {
    vi.mocked(fetchWizardBootstrap).mockResolvedValue({
      ...sampleBootstrap,
      department_members: {
        ...sampleBootstrap.department_members,
        "6": [
          { ...sampleBootstrap.department_members["15"][0], role_name: "Head of Media" },
          sampleBootstrap.department_members["15"][1],
        ],
      },
    });
    const user = userEvent.setup();
    openDraft({
      ...clubDraft,
      payload: {
        basics: { name: "Vidéo", project_type: "club" },
        org_structure: { mode: "existing", existing_org_unit_id: 6, participating_org_unit_ids: [] },
      },
    });
    await screen.findByLabelText("Nom du projet");
    await goTo(user, /4\. Membres & Affectations/);
    expect((await screen.findByText("Media Department:")).parentElement).toHaveTextContent("Chef ✓ · Membre ✓");
  });
});
