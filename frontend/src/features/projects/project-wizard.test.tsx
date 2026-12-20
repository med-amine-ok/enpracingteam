import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { fetchMembers } from "@/features/members/api";
import { me, member, project } from "@/test/fixtures";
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

const sampleDraft: WizardDraft = {
  id: "draft-uuid-1",
  created_by_id: 1,
  created_by_email: "admin@example.invalid",
  created_by_name: "Lina Demo",
  workflow_type: "club",
  status: "in_progress",
  current_step: "basics",
  allowed_steps: ["basics", "org_structure", "roles", "roster", "assignments"],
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
    { id: 10, code: "dept-projet", name: "Project Department", type: "club_department", parent: null, children: [] },
  ],
  defaults: {
    root_org_unit_id: 1,
    project_department_id: 10,
    default_technical_parent_id: 10,
    fs_team_id: 20,
  },
  technical_programs: [],
  blueprint_projects: [],
  lifecycle_steps: [],
  roles: [],
  permission_groups: [
    {
      id: 1,
      name: "Members",
      category: "operational",
      description: "Regular member",
      scope_summary: "Standard access",
      grants_django_admin_staff: false,
      permissions_count: 15,
    },
  ],
  workflow_steps: {
    club: ["basics", "org_structure", "roles", "roster", "assignments"],
    technical: ["basics", "org_structure", "child_departments", "subsystems", "roles", "roster", "assignments"],
  },
};

describe("ProjectWizard", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.mocked(fetchMe).mockResolvedValue(
      me({ capabilities: { ...me().capabilities, is_club_admin: true, is_system_admin: true } }),
    );
    vi.mocked(fetchMembers).mockResolvedValue([member(1, "Lina", "Demo")]);
    vi.mocked(fetchWizardDrafts).mockResolvedValue([sampleDraft]);
    vi.mocked(createWizardDraft).mockResolvedValue(sampleDraft);
    vi.mocked(fetchWizardBootstrap).mockResolvedValue(sampleBootstrap);
    vi.mocked(fetchWizardDraft).mockResolvedValue(sampleDraft);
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

  it("saves a step, runs dry-run validation, and commits atomically", async () => {
    const user = userEvent.setup();
    vi.mocked(saveWizardStep).mockResolvedValue({
      draft: { ...sampleDraft, version: 2, current_step: "basics" },
      step_errors: [],
      step_warnings: [],
    });
    vi.mocked(validateWizardDraft).mockResolvedValue({
      is_valid: true,
      errors: [],
      errors_by_step: {},
      warnings: [],
      creation_summary: {},
    });
    vi.mocked(commitWizardDraft).mockResolvedValue({
      idempotent_replay: false,
      project: project(99, "ENP Summit 2027"),
      summary: {},
    });

    renderWithProviders(<ProjectWizardEditor />);
    const nameField = await screen.findByLabelText("Nom du projet");
    await user.type(nameField, "ENP Summit 2027");
    await user.click(screen.getByRole("button", { name: "Enregistrer et continuer" }));
    await waitFor(() =>
      expect(saveWizardStep).toHaveBeenCalledWith(
        "draft-uuid-1",
        "basics",
        1,
        expect.objectContaining({ name: "ENP Summit 2027", category: "club_project" }),
      ),
    );

    // Jump to Review & Launch step, validate, and commit
    await user.click(screen.getByRole("button", { name: /Revue & Lancement/ }));
    await user.click(screen.getByRole("button", { name: "Lancer la validation à blanc" }));
    expect(await screen.findByText("Validation réussie. Prêt pour la création atomique.")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Créer et lancer le projet" }));
    expect(await screen.findByText("Le projet « ENP Summit 2027 » a été créé avec succès.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Ouvrir le projet" })).toHaveAttribute("href", "/fr/projects/99");
  });
});
