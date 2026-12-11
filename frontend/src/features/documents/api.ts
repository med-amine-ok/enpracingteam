import { api } from "@/lib/api/client";
import { dataOf, ensureOk, send } from "@/lib/api/errors";
import { fetchAllPages } from "@/lib/api/pagination";
import type { components, operations } from "@/lib/api/schema";
import { withSessionRefresh } from "@/lib/api/session";
import { saveBlob } from "@/lib/csv";
import { safeWebUrl } from "@/lib/links";

type Schemas = components["schemas"];

export type DocumentItem = Schemas["Document"];
export type DocumentDetail = Schemas["DocumentDetail"];
export type DocumentVersion = Schemas["DocumentVersion"];
export type DocumentType = Schemas["DocumentTypeEnum"];
export type Folder = Schemas["Folder"];
export type KnowledgeCategory = Schemas["KnowledgeCategoryEnum"];
export type DocumentChange = Schemas["PatchedDocumentWriteRequest"];
export type Lesson = Schemas["Lesson"];
export type LessonWrite = Schemas["LessonRequest"];
export type LessonChange = Schemas["PatchedLessonRequest"];
export type DocumentFilters = Omit<NonNullable<operations["documents_list"]["parameters"]["query"]>, "page">;
export type LessonFilters = Omit<NonNullable<operations["lessons_list"]["parameters"]["query"]>, "page">;

export const DOCUMENT_TYPES: DocumentType[] = [
  "technical_doc",
  "report",
  "procedure",
  "tutorial",
  "cad",
  "drawing",
  "admin",
  "faq",
  "media",
  "other",
];
export const CATEGORIES: KnowledgeCategory[] = [
  "team_management",
  "mechanical",
  "electronics",
  "circuit_pcb",
  "aerodynamics",
  "software",
  "manufacturing",
  "sponsoring",
  "competition",
  "administration",
  "previous_projects",
];
/** A Drive link the API takes: a web address (http or https). The files stay in the member's Drive folder. */
export function isWebLink(value: string) {
  return safeWebUrl(value) !== null;
}

/** An API call with the session renewed if needed, a network failure becoming ApiError(0). */
function call<T extends { response: Response }>(request: () => Promise<T>) {
  return send(() => withSessionRefresh(request));
}

// --- Documents ---

export function fetchDocuments(query: DocumentFilters = {}) {
  return fetchAllPages(async (page) =>
    dataOf(await call(() => api.GET("/api/documents/", { params: { query: { ...query, page } } }))),
  );
}

/** The folders of the files the viewer sees: department, project, season, with how many files. */
export async function fetchFolders() {
  return dataOf(await call(() => api.GET("/api/documents/folders/")));
}

export async function fetchDocument(id: number) {
  return dataOf(await call(() => api.GET("/api/documents/{id}/", { params: { path: { id } } })));
}

export type NewDocument = {
  title: string;
  description: string;
  type: DocumentType;
  category: KnowledgeCategory | "";
  org_unit_id: number | null;
  project_id: number | null;
  subsystem_id: number | null;
  season: number;
  link: string;
  note: string;
};

/** A document with its first version's Drive link (the ERP stores no file since 11/12/2026). */
export async function createDocument(fields: NewDocument) {
  return dataOf(await call(() => api.POST("/api/documents/", { body: fields })));
}

export async function updateDocument(id: number, body: DocumentChange) {
  return dataOf(await call(() => api.PATCH("/api/documents/{id}/", { params: { path: { id } }, body })));
}

export async function deleteDocument(id: number) {
  ensureOk(await call(() => api.DELETE("/api/documents/{id}/", { params: { path: { id } } })));
}

/** A new version's Drive link: it becomes the current one at once (nothing is reviewed since decision D-020). */
export async function addVersion(id: number, link: string, note: string) {
  return dataOf(
    await call(() => api.POST("/api/documents/{id}/versions/", { params: { path: { id } }, body: { link, note } })),
  );
}

/** A version's file uploaded before 11/12/2026, fetched with the session, then saved by the browser under its own name. */
export async function downloadVersion(id: number, version: DocumentVersion) {
  const blob = dataOf(
    await call(() =>
      api.GET("/api/documents/{id}/versions/{version_id}/download/", {
        params: { path: { id, version_id: version.id } },
        parseAs: "blob",
      }),
    ),
  ) as unknown as Blob;
  saveBlob(blob, version.file_name);
}

// --- Lessons learned ---

export function fetchLessons(query: LessonFilters = {}) {
  return fetchAllPages(async (page) =>
    dataOf(await call(() => api.GET("/api/lessons/", { params: { query: { ...query, page } } }))),
  );
}

export async function fetchLesson(id: number) {
  return dataOf(await call(() => api.GET("/api/lessons/{id}/", { params: { path: { id } } })));
}

export async function createLesson(body: LessonWrite) {
  return dataOf(await call(() => api.POST("/api/lessons/", { body })));
}

export async function updateLesson(id: number, body: LessonChange) {
  return dataOf(await call(() => api.PATCH("/api/lessons/{id}/", { params: { path: { id } }, body })));
}

export async function deleteLesson(id: number) {
  ensureOk(await call(() => api.DELETE("/api/lessons/{id}/", { params: { path: { id } } })));
}
