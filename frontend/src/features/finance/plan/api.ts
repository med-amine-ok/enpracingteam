import { API_URL, api } from "@/lib/api/client";
import { dataOf, send } from "@/lib/api/errors";
import type { components, operations } from "@/lib/api/schema";
import { withSessionRefresh } from "@/lib/api/session";

type Schemas = components["schemas"];

export type BudgetBlock = Schemas["BudgetBlock"];
export type BudgetBlockSummary = Schemas["BudgetBlockSummary"];
export type BudgetContingencyLine = Schemas["BudgetContingencyLine"];
export type BudgetItem = Schemas["BudgetItem"];
export type BudgetItemWrite = Schemas["BudgetItemRequest"];
export type BudgetItemChange = Schemas["PatchedBudgetItemRequest"];
export type BudgetBlockChange = Schemas["PatchedBudgetBlockRequest"];
export type BudgetPlanSeasonList = Schemas["BudgetPlanSeasonList"];
export type BudgetPlanSeasonRow = Schemas["BudgetPlanSeasonRow"];
export type BudgetPlanStart = Schemas["BudgetPlanStartRequest"];
export type BudgetPlanSummary = Schemas["BudgetPlanSummary"];
export type BudgetPlanBlockListResponse = Schemas["BudgetPlanBlockListResponse"];
export type BudgetPlanBlockDetailResponse = Schemas["BudgetPlanBlockDetailResponse"];
export type BudgetPlanItemListResponse = Schemas["BudgetPlanItemListResponse"];
export type BudgetPlanItemWithSummary = Schemas["BudgetPlanItemWithSummary"];
export type BudgetPlanPhotoResponse = Schemas["BudgetPlanPhotoResponse"];
export type PlanLineChoice = Schemas["PlanLineChoice"];
export type PurchasePlan = Schemas["PurchasePlan"];
export type PurchasesWithoutLine = Schemas["PurchasesWithoutLine"];
export type BudgetPriority = Schemas["BudgetPriorityEnum"];
export type BudgetSponsorshipStatus = Schemas["BudgetSponsorshipStatusEnum"];
export type BudgetSubBlock = Schemas["BudgetSubBlockEnum"];

export type BudgetPlanItemFilters = Omit<
  NonNullable<operations["finance_plan_items_list"]["parameters"]["query"]>,
  "page" | "page_size"
>;

export const BUDGET_PRIORITIES: BudgetPriority[] = ["P1", "P2"];
export const BUDGET_STATUSES: BudgetSponsorshipStatus[] = [
  "secured_file",
  "secured",
  "estimate",
  "unsecured",
  "to_fund",
  "to_build",
  "to_confirm",
];
export const ROV_SUB_BLOCKS: BudgetSubBlock[] = ["rov", "flotteur", "excellence"];

function call<T extends { response: Response }>(request: () => Promise<T>) {
  return send(() => withSessionRefresh(request));
}

/**
 * Resolves a budget item's photo URL for `<img src>`.
 * Private local photos return `/api/finance/plan/items/<id>/photo/` (SEC-07, never `/media/`),
 * which must target `API_URL` so the browser attaches the Django session cookies.
 */
export function resolvePlanPhotoSrc(photo: string | null | undefined): string | null {
  if (!photo) {
    return null;
  }
  if (photo.startsWith("/")) {
    return `${API_URL}${photo}`;
  }
  return photo;
}

/** The seasons with a plan, and those an admin may start. There is one plan per season. */
export async function fetchPlanSeasons() {
  return dataOf(await call(() => api.GET("/api/finance/plan/seasons/")));
}

/** Starts the plan of a season, empty or copied from another one (club admins). */
export async function startPlan(body: BudgetPlanStart) {
  return dataOf(await call(() => api.POST("/api/finance/plan/seasons/", { body })));
}

/** `season`: a season id; without it, the current season. */
export async function fetchPlanSummary(season?: number) {
  return dataOf(await call(() => api.GET("/api/finance/plan/summary/", { params: { query: { season } } })));
}

export async function fetchPlanBlocks(season?: number) {
  return dataOf(await call(() => api.GET("/api/finance/plan/blocks/", { params: { query: { season } } })));
}

export async function updatePlanBlock(code: string, body: BudgetBlockChange, season: number) {
  return dataOf(
    await call(() =>
      api.PATCH("/api/finance/plan/blocks/{code}/", { params: { path: { code }, query: { season } }, body }),
    ),
  );
}

/**
 * Fetches all matching budget items across pages (up to 500 per page) together with the latest live summary.
 */
export async function fetchPlanItems(filters: BudgetPlanItemFilters = {}): Promise<BudgetPlanItemListResponse> {
  const results: BudgetItem[] = [];
  let page = 1;
  let last: BudgetPlanItemListResponse | null = null;
  while (page <= 20) {
    const data = dataOf(
      await call(() =>
        api.GET("/api/finance/plan/items/", {
          params: { query: { ...filters, page, page_size: 200 } },
        }),
      ),
    );
    results.push(...data.results);
    last = data;
    if (!data.next) {
      break;
    }
    page += 1;
  }
  if (!last) {
    throw new Error("Empty budget plan response.");
  }
  return { ...last, results, count: results.length, next: null, previous: null };
}

export async function createPlanItem(body: BudgetItemWrite, season: number) {
  return dataOf(await call(() => api.POST("/api/finance/plan/items/", { params: { query: { season } }, body })));
}

export async function updatePlanItem(id: number, body: BudgetItemChange) {
  return dataOf(await call(() => api.PATCH("/api/finance/plan/items/{id}/", { params: { path: { id } }, body })));
}

export async function deletePlanItem(id: number) {
  return dataOf(await call(() => api.DELETE("/api/finance/plan/items/{id}/", { params: { path: { id } } })));
}

export async function uploadPlanItemPhoto(id: number, file: File) {
  return dataOf(
    await call(() =>
      api.POST("/api/finance/plan/items/{id}/photo/", {
        params: { path: { id } },
        body: { file: file as unknown as string },
        bodySerializer() {
          const form = new FormData();
          form.append("file", file);
          return form;
        },
      }),
    ),
  );
}

export async function deletePlanItemPhoto(id: number) {
  return dataOf(await call(() => api.DELETE("/api/finance/plan/items/{id}/photo/", { params: { path: { id } } })));
}

/** The line of the plan a purchase is on, with what it has left. */
export async function fetchPurchasePlan(purchaseId: number) {
  return dataOf(
    await call(() => api.GET("/api/finance/plan/purchases/{id}/", { params: { path: { id: purchaseId } } })),
  );
}

/** `line`: a line of the plan, or null to take the purchase off it. */
export async function putPurchaseOnLine(purchaseId: number, line: number | null) {
  return dataOf(
    await call(() =>
      api.PUT("/api/finance/plan/purchases/{id}/", { params: { path: { id: purchaseId } }, body: { line } }),
    ),
  );
}

/** The purchases of a season on no line of its plan. */
export async function fetchPurchasesWithoutLine(season?: number) {
  return dataOf(await call(() => api.GET("/api/finance/plan/purchases/", { params: { query: { season } } })));
}
