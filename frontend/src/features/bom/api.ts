import { API_URL, api } from "@/lib/api/client";
import { dataOf, ensureOk, send } from "@/lib/api/errors";
import type { components, operations } from "@/lib/api/schema";
import { withSessionRefresh } from "@/lib/api/session";
import { saveBlob } from "@/lib/csv";

type Schemas = components["schemas"];

export type BomTemplate = Schemas["BomTemplate"];
export type BomRateCatalogItem = Schemas["BomRateCatalogItem"];
export type BomRateCatalogWrite = Schemas["BomRateCatalogItemRequest"];
export type BomRateCatalogChange = Schemas["PatchedBomRateCatalogItemRequest"];
export type BomDocumentList = Schemas["BomDocumentList"];
export type BomDocumentDetail = Schemas["BomDocumentDetail"];
export type BomDocumentCreate = Schemas["BomDocumentCreateRequest"];
export type BomDocumentUpdate = Schemas["PatchedBomDocumentUpdateRequest"];
export type BomSection = Schemas["BomSection"];
export type BomSectionWrite = Schemas["BomSectionWriteRequest"];
export type BomAssembly = Schemas["BomAssembly"];
export type BomAssemblyWrite = Schemas["BomAssemblyWriteRequest"];
export type BomLine = Schemas["BomLine"];
export type BomLineWrite = Schemas["BomLineWriteRequest"];
export type BomCostItem = Schemas["BomCostItem"];
export type BomCostItemWrite = Schemas["BomCostItemWriteRequest"];
export type BomApprovalLog = Schemas["BomApprovalLog"];
export type BomCompleteness = Schemas["BomCompletenessResponse"];
export type BomProcurementItem = Schemas["BomProcurementItem"];
export type BomProcurementPreview = Schemas["BomProcurementPreviewResponse"];
export type BomGeneratePrRequest = Schemas["BomGeneratePurchaseRequestsRequestRequest"];
export type BomGeneratePrResponse = Schemas["BomGeneratePurchaseRequestsResponse"];
export type BomStatus = Schemas["BomStatusEnum"];
export type BomCurrency = Schemas["BomCurrencyEnum"];
export type BomUnit = Schemas["BomUnitEnum"];
export type MakeOrBuy = Schemas["MakeOrBuyEnum"];
export type CostItemType = Schemas["CostItemTypeEnum"];

export type BomListFilters = NonNullable<operations["bom_list"]["parameters"]["query"]>;
export type RateCatalogFilters = NonNullable<operations["bom_rate_catalog_list"]["parameters"]["query"]>;

export const BOM_STATUSES: BomStatus[] = ["draft", "in_review", "approved", "superseded", "archived"];
export const BOM_CURRENCIES: BomCurrency[] = ["EUR", "DZD", "USD", "GBP"];
export const BOM_UNITS: BomUnit[] = ["pcs", "kg", "g", "m", "mm", "m2", "L", "h", "min", "set"];
export const COST_ITEM_TYPES: CostItemType[] = ["P", "M", "F", "T"];
export const MAKE_OR_BUY_OPTIONS: MakeOrBuy[] = ["b", "m"];

function call<T extends { response: Response }>(request: () => Promise<T>) {
  return send(() => withSessionRefresh(request));
}

/** Resolves private authenticated BOM cover/logo URLs against API_URL (never /media/). */
export function resolveBomImageSrc(path: string | null | undefined): string | null {
  if (!path) {
    return null;
  }
  return path.startsWith("/") ? `${API_URL}${path}` : path;
}

// --- Templates & Rate Catalog ---

export async function fetchBomTemplates() {
  return dataOf(await call(() => api.GET("/api/bom/templates/")));
}

export async function fetchRateCatalog(query: RateCatalogFilters = {}) {
  return dataOf(await call(() => api.GET("/api/bom/rate-catalog/", { params: { query } })));
}

export async function createRateCatalogItem(body: BomRateCatalogWrite) {
  return dataOf(await call(() => api.POST("/api/bom/rate-catalog/", { body })));
}

export async function updateRateCatalogItem(id: number, body: BomRateCatalogChange) {
  return dataOf(await call(() => api.PATCH("/api/bom/rate-catalog/{id}/", { params: { path: { id } }, body })));
}

export async function deleteRateCatalogItem(id: number) {
  ensureOk(await call(() => api.DELETE("/api/bom/rate-catalog/{id}/", { params: { path: { id } } })));
}

// --- BOM Documents ---

export async function fetchBoms(query: BomListFilters = {}) {
  return dataOf(await call(() => api.GET("/api/bom/", { params: { query } })));
}

export async function fetchBom(id: number, includeStock = false) {
  return dataOf(
    await call(() =>
      api.GET("/api/bom/{id}/", {
        params: { path: { id }, query: includeStock ? { include_stock: true } : {} },
      }),
    ),
  );
}

export async function createBom(body: BomDocumentCreate) {
  return dataOf(await call(() => api.POST("/api/bom/", { body })));
}

export async function updateBom(id: number, body: BomDocumentUpdate) {
  return dataOf(await call(() => api.PATCH("/api/bom/{id}/", { params: { path: { id } }, body })));
}

export async function uploadBomImage(id: number, field: "cover_image" | "competition_logo", file: File) {
  return dataOf(
    await call(() =>
      api.PATCH("/api/bom/{id}/", {
        params: { path: { id } },
        body: { [field]: file as unknown as string },
        bodySerializer() {
          const form = new FormData();
          form.append(field, file);
          return form;
        },
      }),
    ),
  );
}

export async function deleteBom(id: number) {
  ensureOk(await call(() => api.DELETE("/api/bom/{id}/", { params: { path: { id } } })));
}

export async function fetchBomCompleteness(id: number) {
  return dataOf(await call(() => api.GET("/api/bom/{id}/completeness/", { params: { path: { id } } })));
}

// --- Tree CRUD (Section -> Assembly -> Line -> CostItem) ---

export async function createBomSection(bomId: number, body: BomSectionWrite) {
  return dataOf(await call(() => api.POST("/api/bom/{id}/sections/", { params: { path: { id: bomId } }, body })));
}

export async function updateBomSection(id: number, body: BomSectionWrite) {
  return dataOf(await call(() => api.PATCH("/api/bom/sections/{id}/", { params: { path: { id } }, body })));
}

export async function deleteBomSection(id: number) {
  ensureOk(await call(() => api.DELETE("/api/bom/sections/{id}/", { params: { path: { id } } })));
}

export async function createBomAssembly(sectionId: number, body: BomAssemblyWrite) {
  return dataOf(
    await call(() =>
      api.POST("/api/bom/sections/{section_id}/assemblies/", {
        params: { path: { section_id: sectionId } },
        body,
      }),
    ),
  );
}

export async function updateBomAssembly(id: number, body: BomAssemblyWrite) {
  return dataOf(await call(() => api.PATCH("/api/bom/assemblies/{id}/", { params: { path: { id } }, body })));
}

export async function deleteBomAssembly(id: number) {
  ensureOk(await call(() => api.DELETE("/api/bom/assemblies/{id}/", { params: { path: { id } } })));
}

export async function createBomLine(assemblyId: number, body: BomLineWrite) {
  return dataOf(
    await call(() =>
      api.POST("/api/bom/assemblies/{assembly_id}/lines/", {
        params: { path: { assembly_id: assemblyId } },
        body,
      }),
    ),
  );
}

export async function updateBomLine(id: number, body: BomLineWrite) {
  return dataOf(await call(() => api.PATCH("/api/bom/lines/{id}/", { params: { path: { id } }, body })));
}

export async function deleteBomLine(id: number) {
  ensureOk(await call(() => api.DELETE("/api/bom/lines/{id}/", { params: { path: { id } } })));
}

export async function createBomCostItem(lineId: number, body: BomCostItemWrite) {
  return dataOf(
    await call(() =>
      api.POST("/api/bom/lines/{line_id}/cost-items/", {
        params: { path: { line_id: lineId } },
        body,
      }),
    ),
  );
}

export async function updateBomCostItem(id: number, body: BomCostItemWrite) {
  return dataOf(await call(() => api.PATCH("/api/bom/cost-items/{id}/", { params: { path: { id } }, body })));
}

export async function deleteBomCostItem(id: number) {
  ensureOk(await call(() => api.DELETE("/api/bom/cost-items/{id}/", { params: { path: { id } } })));
}

// --- Workflow & Revisions ---

export async function submitBom(id: number, comment = "") {
  return dataOf(await call(() => api.POST("/api/bom/{id}/submit/", { params: { path: { id } }, body: { comment } })));
}

export async function approveBom(id: number, comment = "") {
  return dataOf(await call(() => api.POST("/api/bom/{id}/approve/", { params: { path: { id } }, body: { comment } })));
}

export async function requestBomChanges(id: number, comment: string) {
  return dataOf(
    await call(() => api.POST("/api/bom/{id}/request-changes/", { params: { path: { id } }, body: { comment } })),
  );
}

export async function createBomRevision(id: number, comment = "") {
  return dataOf(
    await call(() => api.POST("/api/bom/{id}/create-revision/", { params: { path: { id } }, body: { comment } })),
  );
}

// --- Procurement Bridge ---

export async function fetchBomProcurementPreview(id: number) {
  return dataOf(await call(() => api.GET("/api/bom/{id}/procurement-preview/", { params: { path: { id } } })));
}

export async function generateBomPurchaseRequests(id: number, body: BomGeneratePrRequest) {
  return dataOf(
    await call(() => api.POST("/api/bom/{id}/generate-purchase-requests/", { params: { path: { id } }, body })),
  );
}

// --- Exports (PDF & CSV) ---

export async function downloadBomPdf(id: number, filename: string, coverBackdrop?: "readable_card" | "transparent") {
  const blob = dataOf(
    await call(() =>
      api.GET("/api/bom/{id}/export/pdf/", {
        params: { path: { id }, query: coverBackdrop ? { cover_backdrop: coverBackdrop } : {} },
        parseAs: "blob",
      }),
    ),
  ) as unknown as Blob;
  saveBlob(blob, filename);
}

export async function downloadBomCsv(id: number, filename: string) {
  const blob = dataOf(
    await call(() =>
      api.GET("/api/bom/{id}/export/csv/", {
        params: { path: { id } },
        parseAs: "blob",
      }),
    ),
  ) as unknown as Blob;
  saveBlob(blob, filename);
}
