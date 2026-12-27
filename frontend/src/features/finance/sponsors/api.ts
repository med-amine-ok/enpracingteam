import { api } from "@/lib/api/client";
import { dataOf, ensureOk, send } from "@/lib/api/errors";
import type { components, operations } from "@/lib/api/schema";
import { withSessionRefresh } from "@/lib/api/session";
import { saveBlob } from "@/lib/csv";

type Schemas = components["schemas"];

export type Sponsorship = Schemas["Sponsorship"];
export type SponsorshipDetail = Schemas["SponsorshipDetail"];
export type SponsorshipStatus = Schemas["SponsorshipStatusEnum"];
export type SponsorshipType = Schemas["SponsorshipTypeEnum"];
export type SponsorshipWrite = Schemas["SponsorshipWriteRequest"];
export type SponsorshipChange = Schemas["PatchedSponsorshipWriteRequest"];
export type SponsorshipSummary = Schemas["SponsorshipSummary"];
export type SponsorAmounts = Schemas["SponsorAmounts"];
export type SponsorPack = Schemas["SponsorPack"];
export type SponsorPackCreate = Schemas["SponsorPackCreateRequest"];
export type SponsorPackChange = Schemas["PatchedSponsorPackRequest"];
export type SponsorLink = Schemas["SponsorLink"];
export type SponsorLinkKind = Schemas["SponsorLinkKindEnum"];
export type SponsorQuery = NonNullable<operations["finance_sponsorships_list"]["parameters"]["query"]>;
export type SponsorOrdering = NonNullable<SponsorQuery["ordering"]>;
export type SponsorFilters = Omit<SponsorQuery, "page" | "page_size" | "ordering">;

/** The stages a sponsor goes through ("declined" is kept for the sponsors saved with it before). */
export const SPONSOR_STATUSES: SponsorshipStatus[] = [
  "prospect",
  "contacted",
  "negotiating",
  "confirmed",
  "received",
  "ended",
];
export const SPONSOR_TYPES: SponsorshipType[] = ["finances", "material", "software", "service", "expertise"];
export const PAGE_SIZE = 25;

/** An API call with the session renewed if needed, a network failure becoming ApiError(0). */
function call<T extends { response: Response }>(request: () => Promise<T>) {
  return send(() => withSessionRefresh(request));
}

/** One page of the table. */
export async function fetchSponsors(query: SponsorQuery = {}) {
  return dataOf(
    await call(() => api.GET("/api/finance/sponsorships/", { params: { query: { page_size: PAGE_SIZE, ...query } } })),
  );
}

export async function fetchSponsorSummary(query: SponsorFilters = {}) {
  return dataOf(await call(() => api.GET("/api/finance/sponsorships/summary/", { params: { query } })));
}

export async function fetchSponsor(id: number) {
  return dataOf(await call(() => api.GET("/api/finance/sponsorships/{id}/", { params: { path: { id } } })));
}

export async function createSponsor(body: SponsorshipWrite) {
  return dataOf(await call(() => api.POST("/api/finance/sponsorships/", { body })));
}

export async function changeSponsor(id: number, body: SponsorshipChange) {
  return dataOf(await call(() => api.PATCH("/api/finance/sponsorships/{id}/", { params: { path: { id } }, body })));
}

export async function deleteSponsor(id: number) {
  ensureOk(await call(() => api.DELETE("/api/finance/sponsorships/{id}/", { params: { path: { id } } })));
}

/** The lines of the table as an Excel file, in the language of the page. */
export async function exportSponsors(
  query: SponsorFilters & { ordering?: SponsorOrdering },
  lang: "fr" | "en" | "ar",
  name: string,
) {
  const blob = dataOf(
    await call(() =>
      api.GET("/api/finance/sponsorships/export/", { params: { query: { ...query, lang } }, parseAs: "blob" }),
    ),
  ) as unknown as Blob;
  saveBlob(blob, name);
}

export async function fetchSponsorPacks() {
  return dataOf(await call(() => api.GET("/api/finance/sponsor-packs/")));
}

export async function createSponsorPack(body: SponsorPackCreate) {
  return dataOf(await call(() => api.POST("/api/finance/sponsor-packs/", { body })));
}

export async function deleteSponsorPack(code: string) {
  ensureOk(await call(() => api.DELETE("/api/finance/sponsor-packs/{code}/", { params: { path: { code } } })));
}

export async function changeSponsorPack(code: string, body: SponsorPackChange) {
  return dataOf(
    await call(() => api.PATCH("/api/finance/sponsor-packs/{code}/", { params: { path: { code } }, body })),
  );
}

/** The agreement is a document of the ERP (a Drive link), seen by those who follow the sponsors only. */
export async function addAgreement(id: number, title: string, link: string) {
  return dataOf(
    await call(() =>
      api.POST("/api/finance/sponsorships/{id}/agreements/", { params: { path: { id } }, body: { title, link } }),
    ),
  );
}

/** What may still be linked to a sponsor: without one yet. */
export async function fetchCandidates(kind: SponsorLinkKind, search: string) {
  return dataOf(
    await call(() => api.GET("/api/finance/sponsorships/candidates/", { params: { query: { kind, search } } })),
  );
}

export async function linkToSponsor(id: number, kind: SponsorLinkKind, itemId: number, linked: boolean) {
  return dataOf(
    await call(() =>
      api.POST("/api/finance/sponsorships/{id}/links/", {
        params: { path: { id } },
        body: { kind, id: itemId, linked },
      }),
    ),
  );
}
