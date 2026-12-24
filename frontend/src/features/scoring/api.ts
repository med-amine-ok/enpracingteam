/**
 * The confidential scoring workspace (Policy D-3, front guide §2.3, §14), under /api/scoring/.
 * Every value shown comes from the backend (guide §16.3): the screens never compute a score, a factor or a rank.
 *
 * Strictly isolated to superusers and the 3 dedicated non-leadership Ranking roles/groups:
 * - Ranking Admins (read dashboards, scores, time inputs, audit; enter quality inputs)
 * - Ranking Config Admins (create/activate formula versions, view scoring config)
 * - Ranking Publish Admins (trigger runs & publish results)
 * Whoever lacks access gets 404 from every endpoint, as if the workspace did not exist (guide §17).
 */
import { api } from "@/lib/api/client";
import { ApiError, dataOf, send } from "@/lib/api/errors";
import type { components, operations } from "@/lib/api/schema";
import { withSessionRefresh } from "@/lib/api/session";

type Schemas = components["schemas"];

export type Member = Schemas["MemberSummary"];
export type FormulaOption = Schemas["FormulaOption"];
export type FormulaVersion = Schemas["FormulaVersion"];
export type FormulaVersionWrite = Schemas["FormulaVersionRequest"];
export type AuditEntry = Schemas["Audit"];
export type RunStatus = Schemas["RunStatusEnum"];
export type QualityDataStatus = Schemas["QualityDataStatusEnum"];
export type RunIssue = Schemas["RunIssue"];
export type Run = Schemas["Run"];
export type ValidationIssue = Schemas["ValidationIssue"];
export type ScoringDashboard = Schemas["ScoringDashboard"];
export type MemberRankingRow = Schemas["MemberRankingRow"];
export type DepartmentRankingRow = Schemas["DepartmentRankingRow"];
export type RunRankings = Schemas["RunRankings"];
export type RevisionRound = Schemas["RevisionRoundOut"];
export type ScoreDeliverable = Schemas["ScoreDeliverableBrief"];
export type ScoreSnapshot = Schemas["ScoreSnapshot"];
export type MemberScores = Schemas["MemberScores"];
export type QualityRound = Schemas["QualityRoundOut"];
export type QualityInputRow = Schemas["QualityInputRow"];
export type QualityWrite = Schemas["QualityWriteRequest"];
export type TimeInput = Schemas["TimeInput"];
export type DepartmentScoringDashboard = Schemas["DepartmentScoringDashboard"];

export type AuditFilters = NonNullable<operations["scoring_audit_list"]["parameters"]["query"]>;
export type TimeInputFilters = { season?: number | null; department?: number | null; deliverable?: number | null };

export const QUALITY_DATA_STATUSES: QualityDataStatus[] = [
  "incomplete",
  "complete",
  "requires_correction",
  "submitted",
];

/** The constants of a formula version (backend models/ranking.py FormulaVersion), grouped as on screen. */
export const FORMULA_GROUPS = {
  penalties: ["penalty_minor", "penalty_moderate", "penalty_major", "penalty_critical"],
  escalation: ["escalation_base", "penalty_round_cap", "revision_cap"],
  time: ["tf_early", "tf_on_time", "tf_late_25", "tf_late_50", "tf_late_over50", "tf_no_submit"],
  rubric: ["weight_effort", "weight_complexity", "weight_uncertainty", "weight_responsibility"],
} as const;
export type FormulaConstant = (typeof FORMULA_GROUPS)[keyof typeof FORMULA_GROUPS][number];
export const FORMULA_CONSTANTS = Object.values(FORMULA_GROUPS).flat() as FormulaConstant[];

/** The actions the backend writes to the scoring audit log (services: scoring, submissions, work_orders). */
export const AUDIT_ACTIONS = [
  "calculation_run",
  "calculation_failed",
  "published",
  "formula_created",
  "formula_set_current",
  "quality_input_changed",
  "budget_rubric_set",
] as const;
export const AUDIT_ENTITY_TYPES = ["calculation_run", "formula_version", "deliverable", "work_order"] as const;

/** An API call with the session renewed if needed, a network failure becoming ApiError(0). */
function call<T extends { response: Response }>(request: () => Promise<T>) {
  return send(() => withSessionRefresh(request));
}

/** A 404: not a scoring admin, or nothing there. Either way the screen shows a plain "page not found". */
export function isNotFound(error: unknown) {
  return error instanceof ApiError && error.status === 404;
}

// --- Dashboard and validation ---

export async function fetchScoringDashboard(season?: number | null): Promise<ScoringDashboard> {
  return dataOf(
    await call(() =>
      api.GET("/api/scoring/dashboard/", { params: { query: season != null ? { season } : {} } }),
    ),
  );
}

export async function fetchValidationIssues(season?: number | null): Promise<ValidationIssue[]> {
  return dataOf(
    await call(() =>
      api.GET("/api/scoring/dashboard/validation/", { params: { query: season != null ? { season } : {} } }),
    ),
  );
}

export async function fetchDepartmentScoringDashboard(
  departmentId: number,
  season?: number | null,
): Promise<DepartmentScoringDashboard> {
  return dataOf(
    await call(() =>
      api.GET("/api/scoring/dashboards/department/{department_id}/", {
        params: { path: { department_id: departmentId }, query: season != null ? { season } : {} },
      }),
    ),
  );
}

// --- Calculation runs ---

export async function fetchRunFormulaOptions(): Promise<FormulaOption[]> {
  return dataOf(await call(() => api.GET("/api/scoring/runs/formula-options/")));
}

export async function fetchRuns(season?: number | null): Promise<Run[]> {
  return dataOf(
    await call(() => api.GET("/api/scoring/runs/", { params: { query: season != null ? { season } : {} } })),
  );
}

export async function fetchRun(id: number): Promise<Run> {
  return dataOf(await call(() => api.GET("/api/scoring/runs/{id}/", { params: { path: { id } } })));
}

export async function startRun(body: { season: number; formula_version?: number; notes: string }): Promise<Run> {
  return dataOf(await call(() => api.POST("/api/scoring/runs/", { body })));
}

export async function publishRun(id: number, reason: string): Promise<Run> {
  return dataOf(
    await call(() => api.POST("/api/scoring/runs/{id}/publish/", { params: { path: { id } }, body: { reason } })),
  );
}

export async function fetchRunRankings(id: number, department?: number | null): Promise<RunRankings> {
  return dataOf(
    await call(() =>
      api.GET("/api/scoring/runs/{id}/rankings/", {
        params: { path: { id }, query: department != null ? { department } : {} },
      }),
    ),
  );
}

// --- Scores ---

export async function fetchMemberScores(member: number, run?: number | null): Promise<MemberScores> {
  return dataOf(
    await call(() =>
      api.GET("/api/scoring/scores/member/{member_id}/", {
        params: { path: { member_id: member }, query: run != null ? { run } : {} },
      }),
    ),
  );
}

// --- Time inputs (read-only computed time factors) ---

export async function fetchTimeInputs(filters: TimeInputFilters = {}): Promise<TimeInput[]> {
  const query: NonNullable<operations["scoring_inputs_time_list"]["parameters"]["query"]> = {
    ...(filters.season != null ? { season: filters.season } : {}),
    ...(filters.department != null ? { department: filters.department } : {}),
    ...(filters.deliverable != null ? { deliverable: filters.deliverable } : {}),
  };
  return dataOf(await call(() => api.GET("/api/scoring/inputs/time/", { params: { query } })));
}

export async function fetchTimeInput(deliverable: number): Promise<TimeInput> {
  return dataOf(await call(() => api.GET("/api/scoring/inputs/time/{id}/", { params: { path: { id: deliverable } } })));
}

// --- Formula versions & active scoring config ---

export async function fetchFormulaVersions(): Promise<FormulaVersion[]> {
  return dataOf(await call(() => api.GET("/api/scoring/formula-versions/")));
}

export async function fetchScoringConfig(): Promise<FormulaVersion> {
  return dataOf(await call(() => api.GET("/api/scoring/scoring-config/")));
}

export async function createFormulaVersion(body: FormulaVersionWrite): Promise<FormulaVersion> {
  return dataOf(await call(() => api.POST("/api/scoring/formula-versions/", { body })));
}

export async function setCurrentFormula(id: number, reason: string): Promise<FormulaVersion> {
  return dataOf(
    await call(() =>
      api.POST("/api/scoring/formula-versions/{id}/set-current/", { params: { path: { id } }, body: { reason } }),
    ),
  );
}

// --- Audit ---

export async function fetchAudit(filters: AuditFilters = {}): Promise<AuditEntry[]> {
  const query: AuditFilters = {
    ...(filters.action ? { action: filters.action } : {}),
    ...(filters.entity_type ? { entity_type: filters.entity_type } : {}),
    ...(filters.entity_id != null ? { entity_id: filters.entity_id } : {}),
    ...(filters.actor != null ? { actor: filters.actor } : {}),
    ...(filters.search ? { search: filters.search } : {}),
  };
  return dataOf(await call(() => api.GET("/api/scoring/audit/", { params: { query } })));
}

// --- Quality inputs (Ranking Admins for all depts; Department Heads strictly own dept) ---

export async function fetchQualityInputs(season?: number | null): Promise<QualityInputRow[]> {
  return dataOf(
    await call(() =>
      api.GET("/api/scoring/quality-inputs/", { params: { query: season != null ? { season } : {} } }),
    ),
  );
}

/** Enters or corrects a validated Deliverable's quality mark (0–5, one decimal) and its data status. The backend
 * checks the mark and audits the change with its reason. */
export async function saveQualityInput(deliverable: number, body: QualityWrite): Promise<QualityInputRow> {
  return dataOf(
    await call(() => api.PUT("/api/scoring/quality-inputs/{id}/", { params: { path: { id: deliverable } }, body })),
  );
}
