import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMe } from "@/features/auth/api";
import { fetchOrgUnits } from "@/features/members/api";
import { fetchProjects } from "@/features/work/api";
import { me, project, subsystem, unit } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import {
  createSubsystem,
  fetchMySubsystems,
  fetchSubsystemsList,
  fetchSubsystemTree,
  type SubsystemDetail,
  type SubsystemTreeNode,
} from "./api";
import { SubsystemsExplorer } from "./subsystems-explorer";

vi.mock("@/features/auth/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/auth/api")>()),
  fetchMe: vi.fn(),
}));
vi.mock("@/features/members/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/members/api")>()),
  fetchOrgUnits: vi.fn(),
}));
vi.mock("@/features/work/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/work/api")>()),
  fetchProjects: vi.fn(),
}));
vi.mock("./api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api")>()),
  fetchSubsystemTree: vi.fn(),
  fetchSubsystemsList: vi.fn(),
  fetchMySubsystems: vi.fn(),
  createSubsystem: vi.fn(),
}));

const evProject = project(2, "EV 2027", { project_type: "technical", hierarchy_role: "part" });
const elecDept = unit(5, "Electronics", { type: "technical_department", code: "fs-electronics" });

const hvTree: SubsystemTreeNode[] = [
  {
    id: 10,
    code: "ev-hv-system",
    name: "HV System",
    description: "High-voltage architecture",
    project_id: 2,
    project_name: "EV 2027",
    org_unit_id: 5,
    org_unit_name: "Electronics",
    parent_subsystem_id: null,
    status: "active",
    completed_steps: 2,
    total_steps: 4,
    progress_pct: 50,
    active_members_count: 1,
    children: [
      {
        id: 11,
        code: "ev-hv-wiring-harness",
        name: "HV Wiring Harness",
        description: "",
        project_id: 2,
        project_name: "EV 2027",
        org_unit_id: 5,
        org_unit_name: "Electronics",
        parent_subsystem_id: 10,
        status: "active",
        completed_steps: 2,
        total_steps: 4,
        progress_pct: 50,
        active_members_count: 2,
        children: [],
      },
    ],
  },
];

describe("SubsystemsExplorer", () => {
  beforeEach(() => {
    vi.mocked(fetchMe)
      .mockReset()
      .mockResolvedValue(
        me({
          capabilities: {
            ...me().capabilities,
            is_club_admin: true,
            is_system_admin: true,
            can_manage_subsystems: true,
          },
        }),
      );
    vi.mocked(fetchProjects).mockReset().mockResolvedValue([evProject]);
    vi.mocked(fetchOrgUnits).mockReset().mockResolvedValue([elecDept]);
    vi.mocked(fetchSubsystemTree).mockReset().mockResolvedValue(hvTree);
    vi.mocked(fetchSubsystemsList)
      .mockReset()
      .mockResolvedValue([
        subsystem(11, "HV Wiring Harness", { completed_steps: 2, total_steps: 4, progress_pct: 50 }),
      ]);
    vi.mocked(fetchMySubsystems)
      .mockReset()
      .mockResolvedValue([
        subsystem(11, "HV Wiring Harness", { completed_steps: 2, total_steps: 4, progress_pct: 50 }),
      ]);
  });

  it("renders nested hierarchy tree and switches to flat and my-subsystems tabs", async () => {
    const user = userEvent.setup();
    renderWithProviders(<SubsystemsExplorer />, { locale: "en" });

    expect(await screen.findByRole("heading", { level: 2, name: "HV System" })).toBeInTheDocument();
    expect(screen.getByRole("heading", { level: 2, name: "HV Wiring Harness" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "New subsystem" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Clone blueprint" })).toBeInTheDocument();

    await user.click(screen.getByRole("tab", { name: "All subsystems" }));
    await waitFor(() => expect(fetchSubsystemsList).toHaveBeenCalled());

    await user.click(screen.getByRole("tab", { name: "My subsystems" }));
    await waitFor(() => expect(fetchMySubsystems).toHaveBeenCalledWith(false));
  });

  it("closes and opens a branch of the tree from the keyboard, and a search opens it again", async () => {
    const user = userEvent.setup();
    renderWithProviders(<SubsystemsExplorer />, { locale: "en" });

    const toggle = await screen.findByRole("button", { name: "Subsystems of HV System" });
    expect(toggle).toHaveAttribute("aria-expanded", "true");
    toggle.focus();
    await user.keyboard("{Enter}");
    expect(toggle).toHaveAttribute("aria-expanded", "false");
    expect(screen.queryByRole("link", { name: "HV Wiring Harness" })).not.toBeInTheDocument();

    await user.type(screen.getByLabelText("Search"), "harness");
    expect(screen.getByRole("link", { name: "HV Wiring Harness" })).toBeInTheDocument();
  });

  it("says the validated steps in words and names the engineers", async () => {
    vi.mocked(fetchSubsystemsList).mockResolvedValue([
      subsystem(11, "HV Wiring Harness", {
        completed_steps: 9,
        total_steps: 21,
        progress_pct: 42.9,
        active_members_count: 2,
        members: [
          { member: { id: 5, first_name: "Lina", last_name: "Demo" }, member_level: "main" },
          { member: { id: 6, first_name: "Rayan", last_name: "Demo" }, member_level: "junior" },
        ],
      }),
    ]);
    const user = userEvent.setup();
    renderWithProviders(<SubsystemsExplorer />, { locale: "en" });

    await user.click(await screen.findByRole("tab", { name: "All subsystems" }));
    expect(await screen.findByRole("img", { name: "9/21 steps complete" })).toBeInTheDocument();
    expect(screen.getByText("9/21")).toBeInTheDocument();
    expect(screen.getByText("43%")).toBeInTheDocument();
    expect(screen.getByText("Lina Demo, Rayan Demo")).toBeInTheDocument();
  });

  it("hides creation and cloning controls for regular members", async () => {
    vi.mocked(fetchMe).mockResolvedValue(me());
    renderWithProviders(<SubsystemsExplorer />, { locale: "en" });

    expect(await screen.findByRole("heading", { level: 2, name: "HV System" })).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "New subsystem" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Clone blueprint" })).not.toBeInTheDocument();
  });

  it("creates a new subsystem via the inline creation form", async () => {
    const created: SubsystemDetail = {
      ...subsystem(99, "Inverter Box"),
      children: [],
      step_progress: [],
      active_members: [],
      counts: {
        children_count: 0,
        documents_count: 0,
        parts_count: 0,
        purchase_requests_count: 0,
        deliverables_count: 0,
        telemetry_sessions_count: 0,
      },
      can_manage: true,
      can_configure_lifecycle: true,
    };
    vi.mocked(createSubsystem).mockReset().mockResolvedValue(created);

    const user = userEvent.setup();
    renderWithProviders(<SubsystemsExplorer />, { locale: "en" });

    await user.click(await screen.findByRole("button", { name: "New subsystem" }));
    await user.type(screen.getByLabelText("Name"), "Inverter Box");
    await user.selectOptions(screen.getByLabelText("Technical project"), "2");
    await user.selectOptions(screen.getByLabelText("Technical department"), "5");
    await user.click(screen.getByRole("button", { name: "Create subsystem" }));

    await waitFor(() =>
      expect(createSubsystem).toHaveBeenCalledWith(
        expect.objectContaining({
          name: "Inverter Box",
          project_id: 2,
          org_unit_id: 5,
        }),
      ),
    );
  });
});
