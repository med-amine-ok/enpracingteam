import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { fetchMembers, fetchOrgUnits } from "@/features/members/api";
import { lifecycleStep, me, member, membership, project, role, unit } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import { ProjectWizardEditor, ProjectWizardHub } from "./project-wizard";
import {
  commitWizardDraft,
  createWizardDraft,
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
vi.mock("@/features/auth/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/auth/api")>()),
  fetchMe: vi.fn(),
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
const fsElec = unit(15, "Electronics", { code: "fs-electronics", type: "technical_department", parent: 10, member_count: 8 });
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

const sampleBootstrap: WizardBootstrap = {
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

describe("ProjectWizard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(fetchMe).mockResolvedValue(
      me({ capabilities: { ...me().capabilities, is_club_admin: true, is_system_admin: true } }),
    );
    vi.mocked(fetchMembers).mockResolvedValue([ibrahim, yanir, youcef, aimen, lina]);
    vi.mocked(fetchOrgUnits).mockResolvedValue([rootUnit, deptProjet, deptMedia, fsTeam, fsElec, fsTeamBoard, rovTeam]);
    vi.mocked(fetchWizardDrafts).mockResolvedValue([clubDraft]);
    vi.mocked(createWizardDraft).mockResolvedValue(clubDraft);
    vi.mocked(fetchWizardBootstrap).mockResolvedValue(sampleBootstrap);
    vi.mocked(fetchWizardDraft).mockResolvedValue(clubDraft);
  });

  it("blocks non-club-admins on the wizard hub", async () => {
    vi.mocked(fetchMe).mockResolvedValue(me());
    renderWithProviders(<ProjectWizardHub />);
    expect(
      await screen.findByText("Seuls les administrateurs du club peuvent lancer l'assistant de création de projet."),
    ).toBeInTheDocument();
  });

  it("lets club admins start a draft from the hub and lists existing drafts", async () => {
    const user = userEvent.setup();
    renderWithProviders(<ProjectWizardHub />);
    expect(await screen.findByRole("link", { name: "Reprendre" })).toHaveAttribute(
      "href",
      "/fr/projects/wizard/draft-uuid-1",
    );
    await user.click(screen.getByRole("button", { name: "Nouveau brouillon Projet Technique" }));
    await waitFor(() => expect(createWizardDraft).toHaveBeenCalledWith("technical"));
    expect(router.push).toHaveBeenCalledWith("/projects/wizard/draft-uuid-1");
  });

  it("locks Club project type, hides hierarchy, offers Related To technical projects, and renders Review Tree + Commit", async () => {
    const user = userEvent.setup();
    vi.mocked(saveWizardStep).mockResolvedValue({
      draft: {
        ...clubDraft,
        version: 2,
        current_step: "basics",
        payload: {
          basics: {
            name: "Sponsoring EV",
            project_type: "club",
            hierarchy_role: null,
            related_technical_project_id: 3,
          },
        },
      },
      step_errors: [],
      step_warnings: [],
    });
    vi.mocked(validateWizardDraft).mockResolvedValue({
      is_valid: true,
      errors: [],
      errors_by_step: {},
      warnings: [],
      creation_summary: {},
      preview_tree: {
        project: {
          name: "Sponsoring EV",
          code: null,
          key: "",
          project_type: "club",
          hierarchy_role: null,
          parent_program: null,
          related_technical_project: { id: 3, name: "Formula Student EV 2027", hierarchy_role: "part" },
          project_manager: { ref: 1, name: "Lina Media", role_name: null, is_new: false },
        },
        owning_org_unit: {
          ref: 6,
          name: "Media Department",
          type: "club_department",
          is_new: false,
          parent_name: "ENP Racing Team",
        },
        departments: [
          {
            ref: 6,
            name: "Media Department",
            type: "club_department",
            is_new: false,
            heads: [{ member_ref: 1, name: "Lina Media", role_name: "Lead", is_new_member: false }],
            members: [{ member_ref: 58, name: "Yanir Louni", role_name: "Producer", is_new_member: false }],
            roles: [],
            has_head: true,
            has_member: true,
            subsystems: [],
          },
        ],
      },
    });
    vi.mocked(commitWizardDraft).mockResolvedValue({
      idempotent_replay: false,
      project: project(99, "Sponsoring EV", { project_type: "club" }),
      summary: {},
    });

    renderWithProviders(<ProjectWizardEditor />);
    const nameField = await screen.findByLabelText("Nom du projet");
    // Project Type is locked (no editable dropdown) and Hierarchy is hidden on Club drafts
    expect(screen.queryByLabelText("Type de projet")).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Hiérarchie")).not.toBeInTheDocument();

    // Related To dropdown offers None + Technical Programs + Parts
    const relatedSelect = screen.getByLabelText("Lié à (projet technique)");
    expect(within(relatedSelect).getByRole("option", { name: /Formula Student 2026-2027/ })).toBeInTheDocument();
    expect(within(relatedSelect).getByRole("option", { name: /Formula Student EV 2027/ })).toBeInTheDocument();
    expect(within(relatedSelect).getByRole("option", { name: /MATE ROV Pioneer 2027/ })).toBeInTheDocument();

    await user.type(nameField, "Sponsoring EV");
    await user.selectOptions(relatedSelect, "3");
    await user.click(screen.getByRole("button", { name: "Enregistrer et continuer" }));
    await waitFor(() =>
      expect(saveWizardStep).toHaveBeenCalledWith(
        "draft-uuid-1",
        "basics",
        1,
        expect.objectContaining({
          name: "Sponsoring EV",
          project_type: "club",
          hierarchy_role: null,
          related_technical_project_id: 3,
        }),
      ),
    );

    // Jump to Review & Launch step -> auto-runs dry-run validation & renders Tree Preview!
    await user.click(screen.getByRole("button", { name: /Revue & Lancement/ }));
    expect(await screen.findByText("Validation réussie. Prêt pour la création atomique.")).toBeInTheDocument();
    expect(screen.getByText("Schéma arborescent du projet et de l'organigramme")).toBeInTheDocument();
    expect(screen.getByText("Lié à : Formula Student EV 2027")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Créer et lancer le projet" }));
    expect(await screen.findByText("Le projet « Sponsoring EV » a été créé avec succès.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ouvrir le projet" })).toHaveAttribute("href", "/fr/projects/99");
  });

  it("supports Technical Part (Programs-only parent, existing subsystems + custom new lifecycle, auto-role assignment on existing members)", async () => {
    const user = userEvent.setup();
    const techDraft: WizardDraft = {
      ...clubDraft,
      workflow_type: "technical",
      allowed_steps: ["basics", "org_structure", "child_departments", "subsystems", "roles", "members_assignments"],
      payload: {
        basics: {
          name: "FS Autonomous 2028",
          project_type: "technical",
          hierarchy_role: "part",
          parent_project_id: 1,
        },
        org_structure: {
          mode: "existing",
          existing_org_unit_id: 10,
          new_org_unit: null,
          participating_org_unit_ids: [],
        },
        child_departments: {
          existing_org_unit_ids: [15],
          new_departments: [],
        },
      },
    };
    vi.mocked(fetchWizardDraft).mockResolvedValue(techDraft);
    vi.mocked(saveWizardStep).mockImplementation(async (_id, stepKey, version, data) => ({
      draft: {
        ...techDraft,
        version: version + 1,
        current_step: stepKey,
        payload: { ...(techDraft.payload as Record<string, unknown>), [stepKey]: data },
      },
      step_errors: [],
      step_warnings: [],
    }));

    renderWithProviders(<ProjectWizardEditor />);

    // Step 1 Basics: Project Type locked, Hierarchy offers ONLY Program & Part, Parent Program lists ONLY Programs (NOT EV Part!)
    const hierarchySelect = await screen.findByLabelText("Hiérarchie");
    expect([...hierarchySelect.querySelectorAll("option")].map((o) => o.value)).toEqual(["program", "part"]);
    const parentSelect = screen.getByLabelText("Programme technique parent");
    expect(parentSelect).toBeRequired();
    expect(within(parentSelect).getByRole("option", { name: /Formula Student 2026-2027/ })).toBeInTheDocument();
    expect(within(parentSelect).getByRole("option", { name: /MATE ROV Pioneer 2027/ })).toBeInTheDocument();
    expect(within(parentSelect).queryByRole("option", { name: /Formula Student EV 2027/ })).not.toBeInTheDocument();

    // Step 2 Org Structure: inherited and locked to Formula Student Team
    await user.click(screen.getByRole("button", { name: /2\. Structure/ }));
    expect(await screen.findByText("Équipe technique héritée du Programme parent")).toBeInTheDocument();

    // Step 3 Departments: 1-click "Select parent Program departments" helper is visible
    await user.click(screen.getByRole("button", { name: /3\. Départements/ }));
    expect(
      await screen.findByRole("button", { name: /Sélectionner les départements du Programme parent/ }),
    ).toBeInTheDocument();

    // Step 4 Subsystems: pick existing HV Battery & BMS (read-only inherited steps) + add new subsystem with lifecycle editor
    await user.click(screen.getByRole("button", { name: /4\. Sous-systèmes/ }));
    await user.click(await screen.findByRole("button", { name: /HV Battery & BMS/ }));
    expect(screen.getByText(/Cycle de vie hérité \(2 étapes/)).toBeInTheDocument();

    await user.type(screen.getByLabelText("Nom du sous-système"), "LiDAR Perception");
    await user.selectOptions(screen.getByLabelText("Département"), "15");
    await user.click(screen.getByRole("button", { name: "Ajouter un sous-système" }));
    // Only the new subsystem opens lifecycle configuration!
    expect(screen.getByText("Cycle standard par défaut (7 étapes)")).toBeInTheDocument();

    // Step 5 Roles: linked roles of Electronics shown + create new subsystem-scoped role
    await user.click(screen.getByRole("button", { name: /5\. Rôles/ }));
    expect(await screen.findByText("Rôles liés aux départements sélectionnés")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Electronics Lead Engineer/ })).toBeInTheDocument();

    // Step 6 Members & Assignments: adding Yanir Louni auto-assigns his Electronics Engineer role AND HV Battery & BMS subsystem!
    await user.click(screen.getByRole("button", { name: /6\. Membres & Affectations/ }));
    const yanirSpans = await screen.findAllByText("Yanir Louni", { selector: "span" });
    const yanirRow = yanirSpans[0].closest("div")?.parentElement?.parentElement;
    expect(yanirRow).toBeTruthy();
    await user.click(within(yanirRow!).getByRole("button", { name: "Ajouter" }));

    // Roster card immediately shows Yanir's auto-assigned role AND subsystem!
    const rosterTitle = screen.getByText("Membres du projet et affectations (1)");
    expect(rosterTitle).toBeInTheDocument();
    const rosterSection = rosterTitle.parentElement!;
    expect(within(rosterSection).getByText("Electronics Engineer")).toBeInTheDocument();
    expect(within(rosterSection).getByText("HV Battery & BMS")).toBeInTheDocument();
  });

  it("handles Create New Org Unit (mode='new') on an Executable Technical Program including subsystems", async () => {
    const user = userEvent.setup();
    const newOrgDraft: WizardDraft = {
      ...clubDraft,
      workflow_type: "technical",
      allowed_steps: ["basics", "org_structure", "child_departments", "subsystems", "roles", "members_assignments"],
      payload: {
        basics: { name: "Solar Drone 2028", project_type: "technical", hierarchy_role: "program" },
        org_structure: {
          mode: "new",
          existing_org_unit_id: null,
          new_org_unit: {
            temp_id: "tmp-org-1",
            name: "Drone Team",
            short_name: "DRN",
            type: "technical_team",
            parent_id: 4,
          },
          participating_org_unit_ids: [],
        },
        child_departments: { existing_org_unit_ids: [], new_departments: [] },
      },
    };
    vi.mocked(fetchWizardDraft).mockResolvedValue(newOrgDraft);

    renderWithProviders(<ProjectWizardEditor />);
    // Step 2 Org Structure on a Technical Program: "Use existing org unit" option is removed; shows Create New Team directly
    await user.click(await screen.findByRole("button", { name: /2\. Structure/ }));
    expect(screen.queryByText("Utiliser une unité existante")).not.toBeInTheDocument();
    expect(screen.getByText("Créer une nouvelle unité sous le Département Projet")).toBeInTheDocument();
    expect(screen.getByLabelText("Nom de la nouvelle unité")).toHaveValue("Drone Team");

    await user.click(screen.getByRole("button", { name: /3\. Départements/ }));
    // Automatic mandatory Team Board is displayed and locked; no existing FS departments shown
    expect(screen.getByText("Team Board")).toBeInTheDocument();
    expect(screen.getByText("Automatique · Obligatoire")).toBeInTheDocument();
    expect(screen.queryByText("Electronics")).not.toBeInTheDocument();
    expect(screen.getByText(/Comme « Drone Team » est une nouvelle équipe technique/)).toBeInTheDocument();

    await user.type(screen.getByLabelText("Nom du département"), "Avionics");
    await user.click(screen.getByRole("button", { name: "Ajouter un nouveau département enfant" }));
    expect(screen.getByText("Avionics")).toBeInTheDocument();

    // Executable Technical Program CAN add subsystems directly (no longer blocked!)
    await user.click(screen.getByRole("button", { name: /4\. Sous-systèmes/ }));
    expect(
      await screen.findByText(/Un Programme technique peut posséder directement des sous-systèmes/),
    ).toBeInTheDocument();
    await user.type(screen.getByLabelText("Nom du sous-système"), "Flight Controller");
    await user.selectOptions(screen.getByLabelText("Département"), "tmp-org-dept-1");
    await user.click(screen.getByRole("button", { name: "Ajouter un sous-système" }));
    expect(screen.getByText("Flight Controller", { selector: "span" })).toBeInTheDocument();

    // Step 5 Roles on a new Technical Program:
    // - "Reusable club & team catalog roles" section is REMOVED
    // - Only predefined Team Board roles appear: Team Lead (mandatory/locked) + Team Manager (optional)
    // - Quick-add only targets operational departments (Avionics), never Team Board!
    await user.click(screen.getByRole("button", { name: /5\. Rôles/ }));
    expect(screen.queryByText("Rôles réutilisables du catalogue")).not.toBeInTheDocument();
    expect(screen.getByText("Rôles prédéfinis — Team Board")).toBeInTheDocument();
    expect(screen.getAllByText("Team Lead").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Obligatoire · Chef de projet").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Team Manager").length).toBeGreaterThan(0);
    expect(screen.getAllByText("Facultatif").length).toBeGreaterThan(0);
    expect(screen.getByRole("button", { name: /Ajouter Chef \+ Membre pour Avionics/ })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: /Ajouter Chef \+ Membre pour Team Board/ })).not.toBeInTheDocument();

    // Step 6 Members & Assignments: Team Lead = Project Manager (mandatory), Team Manager = optional (distinct from Team Lead!)
    await user.click(screen.getByRole("button", { name: /6\. Membres & Affectations/ }));
    const leadSelect = await screen.findByLabelText("Team Lead — Chef de projet (obligatoire)");
    const mgrSelect = screen.getByLabelText("Team Manager (facultatif)");
    expect(mgrSelect).not.toBeRequired();
    await user.selectOptions(leadSelect, "6");
    // Youcef (id=6) is now Team Lead (PM) -> excluded from Team Manager dropdown and satisfies Team Board coverage alone!
    expect(within(mgrSelect).queryByRole("option", { name: "Youcef Bengoumida" })).not.toBeInTheDocument();
    expect(screen.getByText("Team Lead ✓")).toBeInTheDocument();
  });

  it("loads all Team Board members and their exact roles on 1-click even if one was already in the roster and updates live coverage", async () => {
    const user = userEvent.setup();
    const tbDraft: WizardDraft = {
      ...clubDraft,
      workflow_type: "technical",
      current_step: "members_assignments",
      allowed_steps: ["basics", "org_structure", "child_departments", "subsystems", "roles", "members_assignments"],
      payload: {
        basics: {
          name: "FS EV 2028",
          project_type: "technical",
          hierarchy_role: "part",
          parent_project_id: 1,
        },
        org_structure: { mode: "existing", existing_org_unit_id: 10, participating_org_unit_ids: [] },
        child_departments: { existing_org_unit_ids: [15, 17], new_departments: [] },
        subsystems: {
          selected_existing_subsystems: [{ clone_ref: "tmp-clone-sub-18", source_subsystem_id: 18, org_unit_ref: 15 }],
          new_subsystems: [],
        },
        roles: { selected_roles: [], new_roles: [] },
        members_assignments: {
          // Youcef (id 6) is ALREADY in the roster without his Team Board role yet!
          existing_member_ids: [6],
          new_members: [],
          org_memberships: [],
          project_members: [],
          subsystem_assignments: [],
        },
      },
    };
    vi.mocked(fetchWizardDraft).mockResolvedValue(tbDraft);

    renderWithProviders(<ProjectWizardEditor />);
    const tbButton = await screen.findByRole("button", { name: /Team Board.*\(0\/2\)/ });
    await user.click(tbButton);

    // Both Youcef (already in roster!) AND Aimen get their Team Board roles assigned, button updates to (2/2),
    // and live coverage flips Team Board to Head ✓ · Member ✓!
    expect(screen.getByRole("button", { name: /Team Board.*\(2\/2\)/ })).toBeInTheDocument();
    const rosterTitle = screen.getByText("Membres du projet et affectations (2)");
    const rosterSection = rosterTitle.parentElement!;
    expect(within(rosterSection).getByText("Youcef Bengoumida")).toBeInTheDocument();
    expect(within(rosterSection).getByText("Aimen Hamour")).toBeInTheDocument();
    expect(within(rosterSection).getByText("Team Lead")).toBeInTheDocument();
    expect(within(rosterSection).getByText("Chief Engineer")).toBeInTheDocument();
    const tbCoverageBadge = screen.getByText("Team Board:").parentElement;
    expect(tbCoverageBadge).toHaveTextContent("Head ✓ · Member ✓");

    // Inline role assignment editor: BOTH Level (Main/Junior) AND Subsystem checkboxes are ONLY visible
    // when a role with role_type='member' is selected (never for head_of_department or admin)!
    const firstAssignBtn = within(rosterSection).getAllByRole("button", { name: "Attribuer un rôle" })[0];
    await user.click(firstAssignBtn);
    await user.selectOptions(within(rosterSection).getByLabelText("Département"), "15");
    expect(within(rosterSection).queryByLabelText("Niveau")).not.toBeInTheDocument();
    expect(within(rosterSection).queryByLabelText("HV Battery & BMS")).not.toBeInTheDocument();
    // Choosing head_of_department or admin keeps BOTH Level and Subsystems hidden
    await user.selectOptions(within(rosterSection).getByLabelText("Nom du rôle"), "27");
    expect(within(rosterSection).queryByLabelText("Niveau")).not.toBeInTheDocument();
    expect(within(rosterSection).queryByLabelText("HV Battery & BMS")).not.toBeInTheDocument();
    await user.selectOptions(within(rosterSection).getByLabelText("Nom du rôle"), "19");
    expect(within(rosterSection).queryByLabelText("Niveau")).not.toBeInTheDocument();
    expect(within(rosterSection).queryByLabelText("HV Battery & BMS")).not.toBeInTheDocument();
    // Choosing a member role reveals BOTH Level (Main / Junior) and Subsystems (HV Battery & BMS)
    await user.selectOptions(within(rosterSection).getByLabelText("Nom du rôle"), "32");
    expect(within(rosterSection).getByLabelText("Niveau")).toBeInTheDocument();
    expect(within(rosterSection).getByLabelText("HV Battery & BMS")).toBeInTheDocument();

    // Step 5 Roles: Target Subsystem dropdown is ALSO hidden for non-member permission groups!
    await user.click(screen.getByRole("button", { name: /5\. Rôles/ }));
    expect(await screen.findByLabelText("Affecter le rôle au sous-système (facultatif)")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText("Groupe de permissions"), "1");
    expect(screen.queryByLabelText("Affecter le rôle au sous-système (facultatif)")).not.toBeInTheDocument();
  });
});
