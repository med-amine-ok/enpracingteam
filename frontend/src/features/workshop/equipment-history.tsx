"use client";

import {
  Archive,
  ArchiveRestore,
  ArrowDownToLine,
  ArrowUpFromLine,
  MapPin,
  Pencil,
  Plus,
  RefreshCw,
  TriangleAlert,
  Wrench,
  type LucideIcon,
} from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import {
  CATEGORIES,
  CONDITIONS,
  STATUSES,
  type EquipmentEvent,
  type EquipmentEventData,
  type EquipmentEventKind,
} from "./api";
import { useEquipmentHistory } from "./queries";
import { personName, useDay } from "./workshop-parts";

const KINDS: Record<EquipmentEventKind, { icon: LucideIcon; tone: string }> = {
  created: { icon: Plus, tone: "bg-navy/5 text-navy" },
  edited: { icon: Pencil, tone: "bg-navy/5 text-navy" },
  moved: { icon: MapPin, tone: "bg-navy/5 text-navy" },
  borrowed: { icon: ArrowUpFromLine, tone: "bg-progress/10 text-progress" },
  returned: { icon: ArrowDownToLine, tone: "bg-green/10 text-green" },
  damaged: { icon: TriangleAlert, tone: "bg-amber/10 text-amber" },
  maintenance: { icon: Wrench, tone: "bg-navy/5 text-navy" },
  status: { icon: RefreshCw, tone: "bg-navy/5 text-navy" },
  retired: { icon: Archive, tone: "bg-navy/5 text-muted" },
  restored: { icon: ArchiveRestore, tone: "bg-green/10 text-green" },
};

/** The names of the fields a change is about, as on the form. */
const FIELDS = {
  name: "nameLabel",
  reference: "referenceLabel",
  serial_number: "serialLabel",
  category: "categoryLabel",
  condition: "itemConditionLabel",
  description: "descriptionLabel",
  requires_certification: "requiresCertificationLabel",
  loanable: "loanableLabel",
  purchased_at: "purchasedLabel",
} as const;

/** Who did what and when on an item, the latest first. Nobody can change it. */
export function HistoryCard({ id }: { id: number }) {
  const t = useTranslations("Workshop");
  const tErrors = useTranslations("Errors");
  const history = useEquipmentHistory(id);
  const events = history.data?.pages.flatMap((page) => page.results);
  return (
    <Card flush title={t("history.title")} description={t("history.intro")}>
      {history.isError ? (
        <div className="p-4 sm:p-5">
          <Alert tone="error">{errorText(history.error, tErrors)}</Alert>
        </div>
      ) : null}
      {events ? (
        events.length === 0 ? (
          <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("history.empty")}</p>
        ) : (
          <ol aria-label={t("history.title")} className="divide-y divide-line">
            {events.map((event) => (
              <HistoryLine key={event.id} event={event} />
            ))}
          </ol>
        )
      ) : history.isPending ? (
        <div className="p-4 sm:p-5">
          <LinesPlaceholder lines={4} />
        </div>
      ) : null}
      {history.hasNextPage ? (
        <div className="border-t border-line px-4 py-3 text-center sm:px-5">
          <Button
            variant="secondary"
            size="sm"
            loading={history.isFetchingNextPage}
            onClick={() => history.fetchNextPage()}
          >
            {t("showMore")}
          </Button>
        </div>
      ) : null}
    </Card>
  );
}

function HistoryLine({ event }: { event: EquipmentEvent }) {
  const t = useTranslations("Workshop");
  const format = useFormatter();
  const { icon: Icon, tone } = KINDS[event.kind];
  const when = format.dateTime(new Date(event.at), {
    dateStyle: "medium",
    timeStyle: "short",
    hourCycle: "h23",
    numberingSystem: "latn",
  });
  return (
    <li className="flex items-start gap-3 px-4 py-3.5 sm:px-5">
      <span className={cn("grid size-8 shrink-0 place-items-center rounded-full", tone)} aria-hidden="true">
        <Icon className="size-4" />
      </span>
      <div className="min-w-0 flex-1 space-y-0.5 text-sm break-words">
        <div className="text-ink">
          <WhatHappened event={event} />
        </div>
        {event.note ? (
          <p dir="auto" className="whitespace-pre-line text-muted rtl:text-right">
            {event.note}
          </p>
        ) : null}
        <p className="text-xs text-muted">
          {/* Isolated: in Arabic, a Latin name beside a date would mix their digits. */}
          {event.actor ? (
            <>
              {t.rich("history.by", { who: (chunks) => <bdi>{chunks}</bdi>, name: personName(event.actor) })}
              {" · "}
            </>
          ) : null}
          <time dateTime={event.at}>
            <bdi>{when}</bdi>
          </time>
        </p>
      </div>
    </li>
  );
}

function WhatHappened({ event }: { event: EquipmentEvent }) {
  const t = useTranslations("Workshop");
  const day = useDay();
  const data = (event.data ?? {}) as EquipmentEventData;
  const strong = (chunks: ReactNode) => <bdi className="font-semibold">{chunks}</bdi>;
  const who = event.member ? personName(event.member) : "—";

  switch (event.kind) {
    case "borrowed":
      return (
        <p>
          {t.rich("history.borrowed", { strong, name: who })}
          {data.due_date ? ` · ${t("history.until", { date: day(data.due_date) })}` : ""}
        </p>
      );
    case "returned":
      return (
        <p>
          {t.rich("history.returned", { strong, name: who })}
          {data.condition === "damaged" ? ` · ${t("itemCondition.damaged")}` : ""}
        </p>
      );
    case "moved":
      return (
        <p>
          {t("history.moved")} <Change change={data.location} />
        </p>
      );
    case "status":
      return (
        <p>
          {t("history.status")}{" "}
          <Change
            change={data.status}
            show={(value) => {
              const status = STATUSES.find((known) => known === value);
              return status ? t(`status.${status}`) : value;
            }}
          />
        </p>
      );
    case "maintenance":
      return (
        <>
          <p>
            {t("history.maintenance")}
            {data.date ? ` · ${day(data.date)}` : ""}
          </p>
          {data.work ? (
            <p dir="auto" className="whitespace-pre-line rtl:text-right">
              {data.work}
            </p>
          ) : null}
        </>
      );
    case "edited":
      return (
        <>
          <p>{t("history.edited")}</p>
          <ul>
            {Object.entries(data.changes ?? {}).map(([field, change]) => (
              <li key={field}>
                <ChangedField field={field} change={change} />
              </li>
            ))}
          </ul>
        </>
      );
    default:
      return <p>{t(`history.${event.kind}`)}</p>;
  }
}

function ChangedField({ field, change }: { field: string; change: [unknown, unknown] }) {
  const t = useTranslations("Workshop");
  const day = useDay();
  const label = field in FIELDS ? t(FIELDS[field as keyof typeof FIELDS]) : field;
  if (field === "description") {
    return <span className="text-muted">{label}</span>; // too long to be quoted twice
  }
  return (
    <>
      <span className="text-muted">{t("history.field", { name: label })}</span>{" "}
      <Change
        change={change}
        show={(value) => {
          const category = field === "category" && CATEGORIES.find((known) => known === value);
          const condition = field === "condition" && CONDITIONS.find((known) => known === value);
          return category
            ? t(`category.${category}`)
            : condition
              ? t(`itemCondition.${condition}`)
              : field === "purchased_at"
                ? day(value)
                : value;
        }}
      />
    </>
  );
}

/** "A → B", a dash where there was nothing. */
function Change({
  change,
  show = (value) => value,
}: {
  change?: [unknown, unknown];
  show?: (value: string) => string;
}) {
  const t = useTranslations("Workshop");
  const [from, to] = (change ?? ["", ""]).map((value) =>
    typeof value === "boolean" ? t(value ? "yes" : "no") : value ? show(String(value)) : "—",
  );
  return t.rich("history.change", {
    from: () => <bdi>{from}</bdi>,
    to: () => <bdi className="font-semibold">{to}</bdi>,
  });
}
