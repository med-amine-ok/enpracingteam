"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ExternalLink, FileText, Mail, Pencil, Phone, Plus, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useDeferredValue, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LoadError } from "@/components/ui/load-error";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { isWebLink } from "@/features/documents/api";
import { Fact } from "@/features/workflow/summary-card";
import { Link, useRouter } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { safeWebUrl } from "@/lib/links";
import { PanelButtons, PanelFrame } from "../expense-row";
import { useDay } from "../finance-parts";
import {
  addAgreement,
  deleteSponsor,
  linkToSponsor,
  type SponsorLink,
  type SponsorLinkKind,
  type SponsorshipDetail,
} from "./api";
import { refreshSponsors, sponsorKeys, useCandidates, useSponsor } from "./queries";
import { SponsorForm } from "./sponsor-form";
import { inChargeOf, SponsorStatusBadge, useAmount, useTypeNames } from "./sponsor-parts";

/** A sponsor: what it offers, its contact, its agreement, and what it gave or pays for. */
export function SponsorView() {
  const t = useTranslations("Sponsors");
  const { id } = useParams<{ id: string }>();
  const sponsor = useSponsor(Number(id));
  const [editing, setEditing] = useState(false);
  const data = sponsor.data;
  return (
    <PageShell>
      <BackLink href="/finance/sponsors">{t("title")}</BackLink>
      {sponsor.isError ? (
        <LoadError error={sponsor.error} />
      ) : !data ? (
        <Card>
          <LinesPlaceholder lines={4} />
        </Card>
      ) : editing ? (
        <SponsorForm sponsor={data} onClose={() => setEditing(false)} />
      ) : (
        <>
          <Header sponsor={data} onEdit={() => setEditing(true)} />
          <div className="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_24rem]">
            <div className="min-w-0 space-y-5">
              <Offer sponsor={data} />
              {data.permissions.see_amounts ? <Agreements sponsor={data} /> : null}
              {data.permissions.see_amounts || data.equipment.length + data.stock_entries.length > 0 ? (
                <Gifts sponsor={data} />
              ) : null}
              {data.permissions.see_amounts ? <BudgetLines sponsor={data} /> : null}
            </div>
            <FollowUp sponsor={data} />
          </div>
        </>
      )}
    </PageShell>
  );
}

function Header({ sponsor, onEdit }: { sponsor: SponsorshipDetail; onEdit: () => void }) {
  const t = useTranslations("Sponsors");
  const tErrors = useTranslations("Errors");
  const router = useRouter();
  const queryClient = useQueryClient();
  const [confirming, setConfirming] = useState(false);
  const linked =
    sponsor.agreements.length + sponsor.equipment.length + sponsor.stock_entries.length + sponsor.budget_lines.length;
  const remove = useMutation({
    mutationFn: () => deleteSponsor(sponsor.id),
    onSuccess: async () => {
      router.replace("/finance/sponsors");
      queryClient.removeQueries({ queryKey: sponsorKeys.one(sponsor.id) });
      await refreshSponsors(queryClient);
    },
  });
  return (
    <div className="space-y-3">
      <PageHeader
        eyebrow={t("one")}
        title={<bdi className="block break-words rtl:text-right">{sponsor.sponsor_name}</bdi>}
      >
        {!sponsor.permissions.edit ? null : confirming ? (
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => remove.mutate()} loading={remove.isPending} autoFocus>
              {t("remove.confirm")}
            </Button>
            <Button variant="ghost" onClick={() => setConfirming(false)}>
              {t("cancel")}
            </Button>
          </div>
        ) : (
          <div className="flex flex-wrap gap-2">
            {/* A sponsor with something linked is ended, not removed. */}
            {linked === 0 ? (
              <Button variant="ghost" onClick={() => setConfirming(true)}>
                <Trash2 className="size-4" aria-hidden="true" />
                {t("remove.button")}
              </Button>
            ) : null}
            <Button variant="secondary" onClick={onEdit}>
              <Pencil className="size-4" aria-hidden="true" />
              {t("edit")}
            </Button>
          </div>
        )}
      </PageHeader>
      <div className="flex flex-wrap items-center gap-2">
        <SponsorStatusBadge status={sponsor.status} />
        {sponsor.pack ? (
          <Badge tone="info">
            <bdi>{t("packBadge", { pack: sponsor.pack })}</bdi>
          </Badge>
        ) : null}
        {sponsor.follow_up_due ? <Badge tone="warning">{t("followUpDue")}</Badge> : null}
        {sponsor.ends_soon ? <Badge tone="warning">{t("endsSoon")}</Badge> : null}
      </div>
      {confirming ? <p className="text-sm text-muted">{t("remove.text")}</p> : null}
      {remove.isError ? <Alert tone="error">{errorText(remove.error, tErrors)}</Alert> : null}
    </div>
  );
}

function Offer({ sponsor }: { sponsor: SponsorshipDetail }) {
  const t = useTranslations("Sponsors");
  const amount = useAmount();
  const typeNames = useTypeNames();
  const seen = sponsor.permissions.see_amounts;
  const figures = [
    { key: "amount", label: t("form.amount"), value: sponsor.amount },
    { key: "estimated", label: t("form.estimatedValue"), value: sponsor.estimated_value },
    { key: "total", label: t("table.value"), value: sponsor.total_value },
  ].filter((figure) => figure.value !== null);
  return (
    <Card title={t("form.offerPart")}>
      <div className="space-y-4">
        <dl className="grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4">
          <Fact label={t("table.type")}>{sponsor.types.length > 0 ? typeNames(sponsor.types) : "—"}</Fact>
          {figures.map((figure) => (
            <Fact key={figure.key} label={figure.label}>
              <span className="font-display text-xl leading-none font-bold whitespace-nowrap text-navy tabular-nums">
                {amount(figure.value ?? 0, sponsor.currency)}
              </span>
            </Fact>
          ))}
        </dl>
        {sponsor.in_kind_description ? (
          <p dir="auto" className="text-sm break-words whitespace-pre-line text-ink rtl:text-right">
            {sponsor.in_kind_description}
          </p>
        ) : null}
        {!seen ? <p className="text-xs text-muted">{t("amountsHidden")}</p> : null}
        {sponsor.notes ? (
          <div className="space-y-1 border-t border-line pt-4">
            <h3 className="text-xs text-muted">{t("table.notes")}</h3>
            <p dir="auto" className="text-sm break-words whitespace-pre-line text-ink rtl:text-right">
              {sponsor.notes}
            </p>
          </div>
        ) : null}
      </div>
    </Card>
  );
}

function FollowUp({ sponsor }: { sponsor: SponsorshipDetail }) {
  const t = useTranslations("Sponsors");
  const day = useDay();
  const hasContact = sponsor.contact_name || sponsor.contact_phone || sponsor.contact_email;
  return (
    <div className="space-y-5">
      <Card title={t("form.contactPart")}>
        {hasContact ? (
          <div className="space-y-2 text-sm">
            {sponsor.contact_name ? (
              <p className="font-semibold text-ink">
                <bdi>{sponsor.contact_name}</bdi>
              </p>
            ) : null}
            {sponsor.contact_phone ? (
              <a
                href={`tel:${sponsor.contact_phone.replace(/[^+\d]/g, "")}`}
                className="flex min-h-9 items-center gap-2 text-ink hover:text-racing"
              >
                <Phone className="size-4 shrink-0 text-muted" aria-hidden="true" />
                <bdi dir="ltr">{sponsor.contact_phone}</bdi>
              </a>
            ) : null}
            {sponsor.contact_email ? (
              <a
                href={`mailto:${sponsor.contact_email}`}
                className="flex min-h-9 min-w-0 items-center gap-2 text-ink hover:text-racing"
              >
                <Mail className="size-4 shrink-0 text-muted" aria-hidden="true" />
                <bdi dir="ltr" className="min-w-0 break-all">
                  {sponsor.contact_email}
                </bdi>
              </a>
            ) : null}
          </div>
        ) : (
          <p className="text-sm text-muted">{t("noContact")}</p>
        )}
      </Card>
      <Card title={t("form.followPart")}>
        <dl className="grid grid-cols-2 gap-x-6 gap-y-4">
          <Fact label={t("table.inCharge")}>
            <bdi>{inChargeOf(sponsor) || t("form.nobody")}</bdi>
          </Fact>
          <Fact label={t("form.followUpAt")}>{sponsor.next_follow_up_at ? day(sponsor.next_follow_up_at) : "—"}</Fact>
          <Fact label={t("table.confirmedAt")}>{sponsor.confirmed_at ? day(sponsor.confirmed_at) : "—"}</Fact>
          <Fact label={t("table.endsAt")}>{sponsor.agreement_ends_at ? day(sponsor.agreement_ends_at) : "—"}</Fact>
          <Fact label={t("form.projects")} className="col-span-2">
            {sponsor.projects.length === 0 ? (
              "—"
            ) : (
              <ul className="space-y-1">
                {sponsor.projects.map((project) => (
                  <li key={project.id}>
                    <Link
                      href={`/projects/${project.id}`}
                      className="underline-offset-2 hover:text-racing hover:underline"
                    >
                      <bdi>{project.name}</bdi>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Fact>
        </dl>
      </Card>
    </div>
  );
}

function Agreements({ sponsor }: { sponsor: SponsorshipDetail }) {
  const t = useTranslations("Sponsors");
  const tDocuments = useTranslations("Documents");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [adding, setAdding] = useState(false);
  const [title, setTitle] = useState("");
  const [link, setLink] = useState("");
  const add = useMutation({
    mutationFn: () => addAgreement(sponsor.id, title.trim(), link.trim()),
    onSuccess: async () => {
      setAdding(false);
      setTitle("");
      setLink("");
      await refreshSponsors(queryClient);
    },
  });
  return (
    <Card
      title={t("agreements.title")}
      description={t("agreements.intro")}
      action={
        sponsor.permissions.edit && !adding ? (
          <Button variant="secondary" size="sm" onClick={() => setAdding(true)}>
            <Plus className="size-4" aria-hidden="true" />
            {t("agreements.add")}
          </Button>
        ) : null
      }
    >
      <div className="space-y-4">
        {sponsor.agreements.length === 0 ? (
          <p className="text-sm text-muted">{t("agreements.none")}</p>
        ) : (
          <ul className="divide-y divide-line">
            {sponsor.agreements.map((agreement) => {
              const url = safeWebUrl(agreement.link ?? "");
              return (
                <li key={agreement.id} className="flex flex-wrap items-center justify-between gap-3 py-2.5 text-sm">
                  <Link
                    href={`/documents/${agreement.id}`}
                    className="flex min-w-0 items-center gap-2 font-medium text-ink hover:text-racing"
                  >
                    <FileText className="size-4 shrink-0 text-muted" aria-hidden="true" />
                    <bdi className="min-w-0 break-words">{agreement.title}</bdi>
                  </Link>
                  {url ? (
                    <a href={url} target="_blank" rel="noreferrer" className={buttonClassName("ghost", "sm")}>
                      <ExternalLink className="size-4" aria-hidden="true" />
                      {tDocuments("openLink")}
                    </a>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
        {adding ? (
          <PanelFrame
            title={t("agreements.add")}
            onSubmit={(event) => {
              event.preventDefault();
              add.mutate();
            }}
          >
            <div className="grid gap-4 sm:grid-cols-2">
              <TextField
                label={t("agreements.name")}
                value={title}
                onChange={(event) => setTitle(event.target.value)}
                maxLength={255}
                autoFocus
              />
              <TextField
                label={tDocuments("linkLabel")}
                type="url"
                valueDir="ltr"
                placeholder="https://drive.google.com/…"
                value={link}
                onChange={(event) => setLink(event.target.value)}
              />
            </div>
            {add.isError ? <Alert tone="error">{errorText(add.error, tErrors)}</Alert> : null}
            <PanelButtons
              confirm={t("form.save")}
              pending={add.isPending}
              disabled={!title.trim() || !isWebLink(link)}
              onClose={() => setAdding(false)}
            />
          </PanelFrame>
        ) : null}
      </div>
    </Card>
  );
}

/** The equipment and the parts it gave: they stay where they are, in the workshop and in the stock. */
function Gifts({ sponsor }: { sponsor: SponsorshipDetail }) {
  const t = useTranslations("Sponsors");
  const day = useDay();
  const rows = [
    ...sponsor.equipment.map((link) => ({ kind: "equipment" as const, link, href: `/workshop/${link.page_id}` })),
    ...sponsor.stock_entries.map((link) => ({ kind: "stock_entry" as const, link, href: `/stock/${link.page_id}` })),
  ];
  return (
    <LinkedCard
      sponsor={sponsor}
      title={t("gifts.title")}
      intro={t("gifts.intro")}
      none={t("gifts.none")}
      add={t("gifts.add")}
      kinds={["equipment", "stock_entry"]}
      rows={rows.map(({ kind, link, href }) => ({
        kind,
        link,
        href,
        note: [
          t(`linkKind.${kind}`),
          link.quantity ? t("gifts.quantity", { quantity: String(Number(link.quantity)) }) : "",
          link.date ? day(link.date) : "",
        ]
          .filter(Boolean)
          .join(" · "),
      }))}
    />
  );
}

/** The lines of the budget plan it pays for or gives: only a mention, the plan keeps its costs. */
function BudgetLines({ sponsor }: { sponsor: SponsorshipDetail }) {
  const t = useTranslations("Sponsors");
  const amount = useAmount();
  return (
    <LinkedCard
      sponsor={sponsor}
      title={t("lines.title")}
      intro={t("lines.intro")}
      none={t("lines.none")}
      add={t("lines.add")}
      kinds={["budget_line"]}
      rows={sponsor.budget_lines.map((link) => ({
        kind: "budget_line",
        link,
        href: "/finance/plan",
        note: [link.season ?? "", link.cost ? amount(link.cost, "DZD") : ""].filter(Boolean).join(" · "),
      }))}
    />
  );
}

type LinkedRow = { kind: SponsorLinkKind; link: SponsorLink; href: string; note: string };

function LinkedCard({
  sponsor,
  title,
  intro,
  none,
  add,
  kinds,
  rows,
}: {
  sponsor: SponsorshipDetail;
  title: string;
  intro: string;
  none: string;
  add: string;
  kinds: SponsorLinkKind[];
  rows: LinkedRow[];
}) {
  const t = useTranslations("Sponsors");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [adding, setAdding] = useState(false);
  const change = useMutation({
    mutationFn: ({ kind, id, linked }: { kind: SponsorLinkKind; id: number; linked: boolean }) =>
      linkToSponsor(sponsor.id, kind, id, linked),
    onSuccess: async () => {
      setAdding(false);
      await refreshSponsors(queryClient);
    },
  });
  const canEdit = sponsor.permissions.edit;
  return (
    <Card
      title={title}
      description={intro}
      action={
        canEdit && !adding ? (
          <Button variant="secondary" size="sm" onClick={() => setAdding(true)}>
            <Plus className="size-4" aria-hidden="true" />
            {add}
          </Button>
        ) : null
      }
    >
      <div className="space-y-4">
        {rows.length === 0 ? (
          <p className="text-sm text-muted">{none}</p>
        ) : (
          <ul className="divide-y divide-line">
            {rows.map(({ kind, link, href, note }) => (
              <li
                key={`${kind}-${link.id}`}
                className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 py-2.5 text-sm"
              >
                <div className="min-w-0">
                  <Link href={href} className="font-medium text-ink hover:text-racing">
                    <bdi className="break-words">{link.label}</bdi>
                  </Link>
                  <p className="text-xs text-muted">{note}</p>
                </div>
                {canEdit ? (
                  <Button
                    variant="ghost"
                    size="sm"
                    aria-label={t("unlinkItem", { item: link.label })}
                    disabled={change.isPending}
                    onClick={() => change.mutate({ kind, id: link.id, linked: false })}
                  >
                    {t("unlink")}
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        )}
        {change.isError ? <Alert tone="error">{errorText(change.error, tErrors)}</Alert> : null}
        {adding ? (
          <LinkPicker
            title={add}
            kinds={kinds}
            pending={change.isPending}
            onPick={(kind, id) => change.mutate({ kind, id, linked: true })}
            onClose={() => setAdding(false)}
          />
        ) : null}
      </div>
    </Card>
  );
}

/** Finds what to link: only what has no sponsor yet. */
function LinkPicker({
  title,
  kinds,
  pending,
  onPick,
  onClose,
}: {
  title: string;
  kinds: SponsorLinkKind[];
  pending: boolean;
  onPick: (kind: SponsorLinkKind, id: number) => void;
  onClose: () => void;
}) {
  const t = useTranslations("Sponsors");
  const day = useDay();
  const amount = useAmount();
  const [kind, setKind] = useState(kinds[0]);
  const [search, setSearch] = useState("");
  const [chosen, setChosen] = useState("");
  const candidates = useCandidates(kind, useDeferredValue(search).trim());
  const known = candidates.data?.some((one) => String(one.id) === chosen) ?? false;
  return (
    <PanelFrame
      title={title}
      onSubmit={(event) => {
        event.preventDefault();
        if (known) {
          onPick(kind, Number(chosen));
        }
      }}
    >
      <div className="grid gap-4 sm:grid-cols-2">
        {kinds.length > 1 ? (
          <SelectField
            label={t("picker.kind")}
            value={kind}
            onChange={(event) => {
              setKind(event.target.value as SponsorLinkKind);
              setChosen("");
            }}
          >
            {kinds.map((one) => (
              <option key={one} value={one}>
                {t(`linkKind.${one}`)}
              </option>
            ))}
          </SelectField>
        ) : null}
        <TextField
          label={t("filters.search")}
          type="search"
          value={search}
          onChange={(event) => setSearch(event.target.value)}
        />
      </div>
      {candidates.isError ? (
        <LoadError error={candidates.error} />
      ) : candidates.data?.length === 0 ? (
        <p className="text-sm text-muted">{t(`picker.none.${kind}`)}</p>
      ) : (
        <SelectField
          label={t(`linkKind.${kind}`)}
          value={known ? chosen : ""}
          disabled={!candidates.data}
          onChange={(event) => setChosen(event.target.value)}
        >
          <option value="">{t("picker.choose")}</option>
          {candidates.data?.map((one) => (
            <option key={one.id} value={one.id}>
              {[
                one.label,
                one.quantity ? `× ${Number(one.quantity)}` : "",
                one.date ? day(one.date) : "",
                one.cost ? amount(one.cost, "DZD") : "",
                one.season ?? "",
              ]
                .filter(Boolean)
                .join(" · ")}
            </option>
          ))}
        </SelectField>
      )}
      <PanelButtons confirm={t("picker.confirm")} pending={pending} disabled={!known} onClose={onClose} />
    </PanelFrame>
  );
}
