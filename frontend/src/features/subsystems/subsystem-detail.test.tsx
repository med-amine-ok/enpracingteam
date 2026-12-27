import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { fetchMembers } from "@/features/members/api";
import { lifecycleStep, member, subsystem } from "@/test/fixtures";
import { renderWithProviders } from "@/test/render";
import {
  changeSubsystemStatus,
  createSubsystemCustomStep,
  fetchSubsystemDetail,
  fetchSubsystemMembers,
  fetchSubsystemStatusHistory,
  fetchSubsystemStepsConfig,
  fetchSubsystemsList,
  toggleSubsystemStep,
  transitionSubsystemAssignment,
  type MemberSubsystem,
  type SubsystemDetail,
  type SubsystemStatusHistory,
} from "./api";
import { SubsystemDetailView } from "./subsystem-detail";

vi.mock("next/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("next/navigation")>()),
  useParams: () => ({ id: "11" }),
}));
vi.mock("@/i18n/navigation", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/i18n/navigation")>()),
  useRouter: () => ({ push: vi.fn() }),
}));
vi.mock("@/features/members/api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("@/features/members/api")>()),
  fetchMembers: vi.fn(),
}));
vi.mock("./api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api")>()),
  fetchSubsystemDetail: vi.fn(),
  fetchSubsystemStatusHistory: vi.fn(),
  fetchSubsystemStepsConfig: vi.fn(),
  fetchSubsystemMembers: vi.fn(),
  fetchSubsystemsList: vi.fn(),
  toggleSubsystemStep: vi.fn(),
  createSubsystemCustomStep: vi.fn(),
  changeSubsystemStatus: vi.fn(),
  transitionSubsystemAssignment: vi.fn(),
}));

const activeAssignment: MemberSubsystem = {
  id: 77,
  subsystem_id: 11,
  subsystem_code: "ev-hv-wiring-harness",
  subsystem_name: "HV Wiring Harness",
  member_id: 5,
  member: { id: 5, first_name: "Hani Sofiane", last_name: "Chikhar" },
  member_full_name: "Hani Sofiane Chikhar",
  member_level: "main",
  start_date: "2026-10-01",
  end_date: null,
  is_active: true,
  note: "",
  created_at: "2026-10-01T10:00:00Z",
};

const detailFixture: SubsystemDetail = {
  ...subsystem(11, "HV Wiring Harness", {
    code: "ev-hv-wiring-harness",
    description: "Main HV loom",
    status: "active",
    completed_steps: 1,
    total_steps: 2,
    progress_pct: 50,
    active_members_count: 1,
  }),
  children: [],
  step_progress: [
    {
      id: 101,
      subsystem_id: 11,
      lifecycle_step_id: 1,
      step_order: 1,
      step_name: "Study & research",
      raw_step_name: "Étude & recherche",
      is_custom: false,
      default_is_validation_step: false,
      is_validation_step_override: null,
      is_validation_step: false,
      is_complete: true,
      completed_at: "2026-10-02T10:00:00Z",
      validated_by_id: null,
      validated_by_name: null,
      notes: "",
      updated_at: "2026-10-02T10:00:00Z",
    },
    {
      id: 102,
      subsystem_id: 11,
      lifecycle_step_id: 2,
      step_order: 2,
      step_name: "CAD design",
      raw_step_name: "Conception CAD",
      is_custom: false,
      default_is_validation_step: false,
      is_validation_step_override: null,
      is_validation_step: false,
      is_complete: false,
      completed_at: null,
      validated_by_id: null,
      validated_by_name: null,
      notes: "",
      updated_at: "2026-10-02T10:00:00Z",
    },
  ],
  active_members: [activeAssignment],
  counts: {
    children_count: 0,
    documents_count: 2,
    parts_count: 5,
    purchase_requests_count: 1,
    deliverables_count: 3,
    telemetry_sessions_count: 0,
  },
  can_manage: true,
  can_configure_lifecycle: true,
};

const historyFixture: SubsystemStatusHistory[] = [
  {
    id: 1,
    subsystem_id: 11,
    from_status: "planned",
    to_status: "active",
    source: "lifecycle_step",
    changed_by_id: 5,
    changed_by_name: "Hani Sofiane Chikhar",
    reason: "Lifecycle step completed",
    changed_at: "2026-10-02T10:00:00Z",
  },
];

describe("SubsystemDetailView", () => {
  beforeEach(() => {
    vi.mocked(fetchSubsystemDetail).mockReset().mockResolvedValue(detailFixture);
    vi.mocked(fetchSubsystemStatusHistory).mockReset().mockResolvedValue(historyFixture);
    vi.mocked(fetchSubsystemStepsConfig)
      .mockReset()
      .mockResolvedValue({
        subsystem_id: 11,
        project_id: 1,
        can_configure: true,
        step_progress: detailFixture.step_progress,
        available_steps: [lifecycleStep(1, "Study & research"), lifecycleStep(2, "CAD design")],
      });
    vi.mocked(fetchSubsystemMembers).mockReset().mockResolvedValue([activeAssignment]);
    vi.mocked(fetchMembers)
      .mockReset()
      .mockResolvedValue([member(5, "Hani Sofiane", "Chikhar")]);
    vi.mocked(fetchSubsystemsList)
      .mockReset()
      .mockResolvedValue([detailFixture, subsystem(12, "HV Battery & BMS")]);
  });

  it("renders subsystem details, lifecycle checklist, status history, and toggles a step", async () => {
    vi.mocked(toggleSubsystemStep)
      .mockReset()
      .mockResolvedValue({
        ...detailFixture.step_progress[1],
        is_complete: true,
        subsystem_status: "active",
      });

    const user = userEvent.setup();
    renderWithProviders(<SubsystemDetailView />, { locale: "en" });

    expect(await screen.findByRole("heading", { level: 1, name: "HV Wiring Harness" })).toBeInTheDocument();
    expect(screen.getByText("Lifecycle step completed")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Hani Sofiane Chikhar" })).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "2. CAD design" }));
    await waitFor(() => expect(toggleSubsystemStep).toHaveBeenCalledWith(11, 2, { is_complete: true }));
  });

  it("adds a custom project-scoped lifecycle step and records a status change with reason", async () => {
    vi.mocked(createSubsystemCustomStep)
      .mockReset()
      .mockResolvedValue({
        step: lifecycleStep(99, "HV Insulation Test", { project_id: 1, is_custom: true }),
        progress: detailFixture.step_progress[0],
      });
    vi.mocked(changeSubsystemStatus)
      .mockReset()
      .mockResolvedValue({
        subsystem: { ...detailFixture, status: "blocked" },
        history_entry: historyFixture[0],
      });

    const user = userEvent.setup();
    renderWithProviders(<SubsystemDetailView />, { locale: "en" });

    const customInput = await screen.findByPlaceholderText("New project-scoped custom step name…");
    await user.type(customInput, "HV Insulation Test");
    await user.click(screen.getByRole("button", { name: "Add custom step" }));
    await waitFor(() =>
      expect(createSubsystemCustomStep).toHaveBeenCalledWith(11, {
        name: "HV Insulation Test",
        is_validation_step: false,
      }),
    );

    await user.click(screen.getByRole("button", { name: "Change status" }));
    await user.selectOptions(screen.getByLabelText("Status"), "blocked");
    await user.type(screen.getByPlaceholderText("Reason for status change (recorded in history)…"), "Connector delay");
    await user.click(screen.getByRole("button", { name: "Save status" }));
    await waitFor(() => expect(changeSubsystemStatus).toHaveBeenCalledWith(11, "blocked", "Connector delay"));
  });

  it("transitions an assigned engineer atomically to another subsystem", async () => {
    vi.mocked(transitionSubsystemAssignment)
      .mockReset()
      .mockResolvedValue({
        ended_assignment: { ...activeAssignment, is_active: false, end_date: "2026-10-15" },
        new_assignment: { ...activeAssignment, id: 78, subsystem_id: 12, subsystem_name: "HV Battery & BMS" },
      });

    const user = userEvent.setup();
    renderWithProviders(<SubsystemDetailView />, { locale: "en" });

    await user.click(await screen.findByRole("button", { name: "Transition" }));
    await user.selectOptions(screen.getByLabelText("Target subsystem"), "12");
    await user.click(screen.getByRole("button", { name: "Confirm transition" }));

    await waitFor(() =>
      expect(transitionSubsystemAssignment).toHaveBeenCalledWith(77, {
        to_subsystem_id: 12,
        member_level: "main",
        note: "",
      }),
    );
  });
});
