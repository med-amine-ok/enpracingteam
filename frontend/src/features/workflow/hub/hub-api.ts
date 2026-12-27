/**
 * The calls of the work hub that the shared foundation (../api.ts) does not carry: a project's setup and the
 * quality inputs (front guide §13, under /api/scoring/quality-inputs/). Under Policy D-3, Ranking Admins access
 * all departments and active Department Heads access strictly their own department(s); everybody else gets 404.
 */
import { api } from "@/lib/api/client";
import { dataOf, send } from "@/lib/api/errors";
import type { components, operations } from "@/lib/api/schema";
import { withSessionRefresh } from "@/lib/api/session";
import type { ProjectOverview } from "../api";

type Schemas = components["schemas"];

export type QualityDataStatus = Schemas["QualityDataStatusEnum"];
export type QualityWrite = Schemas["QualityWriteRequest"];
export type QualityAudit = Schemas["Audit"];
export type QualityRound = Schemas["QualityRoundOut"];
export type QualityRow = Schemas["QualityInputRow"];
export type QualityFilters = NonNullable<operations["scoring_quality_inputs_list"]["parameters"]["query"]>;

export const QUALITY_DATA_STATUSES: QualityDataStatus[] = [
  "incomplete",
  "complete",
  "requires_correction",
  "submitted",
];

function call<T extends { response: Response }>(request: () => Promise<T>) {
  return send(() => withSessionRefresh(request));
}

export async function fetchQualityInputs(query: QualityFilters = {}): Promise<QualityRow[]> {
  return dataOf(await call(() => api.GET("/api/scoring/quality-inputs/", { params: { query } })));
}

export async function saveQualityInput(deliverable: number, body: QualityWrite): Promise<QualityRow> {
  return dataOf(
    await call(() => api.PUT("/api/scoring/quality-inputs/{id}/", { params: { path: { id: deliverable } }, body })),
  );
}

export async function fetchQualityHistory(deliverable: number) {
  return dataOf(
    await call(() => api.GET("/api/scoring/quality-inputs/{id}/history/", { params: { path: { id: deliverable } } })),
  );
}

/** The project's season and its participating departments (club admins, the project's manager). */
export async function setupProject(
  project: number,
  body: { season: number | null; departments: number[] },
): Promise<ProjectOverview> {
  return dataOf(
    await call(() => api.POST("/api/work/projects/{id}/setup/", { params: { path: { id: project } }, body })),
  );
}
