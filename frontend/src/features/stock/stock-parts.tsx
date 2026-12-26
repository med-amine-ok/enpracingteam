"use client";

import { ArrowDownToLine, ArrowUpFromLine, Boxes, ClipboardCheck, History, type LucideIcon } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { PageTabs } from "@/components/ui/page-tabs";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";
import type { StockMovement, StockMovementType } from "./api";

const TABS = [
  { key: "lines", href: "/stock", icon: Boxes },
  { key: "journal", href: "/stock/movements", icon: History },
] as const;

/** The two pages of the stock module, side by side under its title. */
export function StockTabs({ current }: { current: (typeof TABS)[number]["key"] }) {
  const t = useTranslations("Stock");
  return (
    <PageTabs
      label={t("sections")}
      tabs={TABS.map((tab) => ({ ...tab, label: t(`tabs.${tab.key}`) }))}
      current={current}
    />
  );
}

/** "Out of stock" at zero, "Low" at the threshold or below, nothing otherwise. */
export function StockLevelBadge({ quantity, low }: { quantity: number; low: boolean }) {
  const t = useTranslations("Stock");
  if (quantity === 0) {
    return <Badge tone="danger">{t("level.empty")}</Badge>;
  }
  return low ? <Badge tone="warning">{t("level.low")}</Badge> : null;
}

/**
 * How much is left against the threshold: the mark stands at the threshold, a full gauge is three times as much.
 * Amber at the threshold or below, green above. Only a drawing: the numbers are always written beside it. A line
 * without a threshold has none.
 */
export function StockGauge({
  quantity,
  threshold,
  low,
  className,
}: {
  quantity: number;
  threshold: number;
  low: boolean;
  className?: string;
}) {
  if (threshold <= 0) {
    return null;
  }
  const percent = Math.min(100, (quantity / (threshold * 3)) * 100);
  return (
    <span className={cn("relative block py-1", className)} aria-hidden="true" data-testid="stock-gauge">
      <span className="segments block h-2 overflow-hidden rounded-xs bg-line">
        <span className={cn("block h-full", low ? "bg-amber" : "bg-green")} style={{ width: `${percent}%` }} />
      </span>
      <span className="absolute inset-y-0 start-1/3 w-0.5 bg-navy" />
    </span>
  );
}

/** What came in, what went out, what a count changed: neither good nor bad, so never in red. */
const KINDS: Record<StockMovementType, { icon: LucideIcon; tone: string }> = {
  in: { icon: ArrowDownToLine, tone: "bg-success-soft text-success" },
  out: { icon: ArrowUpFromLine, tone: "bg-info-soft text-navy" },
  adjustment: { icon: ClipboardCheck, tone: "bg-[#eef1f4] text-[#46535f]" },
};

/** Movements one under the other, the latest first. */
export function MovementList({
  movements,
  ...shown
}: {
  movements: StockMovement[];
  showPart?: boolean;
  showDeliverable?: boolean;
}) {
  return (
    <ol className="@container divide-y divide-line">
      {movements.map((movement) => (
        <MovementItem key={movement.id} movement={movement} {...shown} />
      ))}
    </ol>
  );
}

/** One movement: what came in or went out, who did it, for which deliverable or purchase, when. */
function MovementItem({
  movement,
  showPart = false,
  showDeliverable = true,
}: {
  movement: StockMovement;
  showPart?: boolean;
  showDeliverable?: boolean; // false on the deliverable's own page
}) {
  const deliverable = showDeliverable ? movement.deliverable : null;
  const t = useTranslations("Stock");
  const format = useFormatter();
  const { icon: Icon, tone } = KINDS[movement.movement_type];
  const who = `${movement.moved_by.first_name} ${movement.moved_by.last_name}`;
  const name = (chunks: ReactNode) => <bdi className="font-medium text-ink">{chunks}</bdi>;
  // Taken or put back by the member themselves, or recorded by a manager.
  const ownParts = movement.handed_to?.id === movement.moved_by.id;
  const kind =
    movement.movement_type === "adjustment"
      ? "count"
      : movement.movement_type === "out"
        ? ownParts
          ? "taken"
          : "take"
        : movement.handed_to
          ? "returned"
          : "add";
  return (
    <li className="grid grid-cols-[2rem_3.25rem_minmax(0,1fr)] items-start gap-x-3 gap-y-1 px-4 py-3.5 sm:px-5 @3xl:grid-cols-[2rem_3.75rem_minmax(0,1fr)_auto]">
      <span className={cn("grid size-8 place-items-center rounded-full", tone)} aria-hidden="true">
        <Icon className="size-4" />
      </span>
      <span className="pt-1.5 text-end font-display text-xl leading-none font-bold text-navy tabular-nums" dir="ltr">
        {movement.change > 0 ? `+${movement.change}` : String(movement.change)}
      </span>{" "}
      <div className="min-w-0 space-y-0.5 pt-1.5 text-sm break-words">
        <p className="text-ink">
          {showPart ? (
            <Link
              href={`/stock/${movement.stock_item.id}`}
              className="font-semibold text-navy hover:text-racing hover:underline"
            >
              <bdi>{movement.stock_item.part}</bdi>
            </Link>
          ) : null}{" "}
          {t.rich(`history.${kind}`, { who: name, actor: who })}
          {movement.handed_to && kind === "take" ? (
            <>
              {" "}
              ·{" "}
              {t.rich("history.handedTo", {
                who: name,
                name: `${movement.handed_to.first_name} ${movement.handed_to.last_name}`,
              })}
            </>
          ) : null}
        </p>
        {deliverable || movement.purchase_request_id ? (
          <p className="flex flex-wrap gap-x-2 text-muted">
            {deliverable ? (
              <Link
                href={`/work/deliverables/${deliverable.id}`}
                className="font-medium text-navy underline-offset-2 hover:underline"
              >
                {t("history.forDeliverable", {
                  code: deliverable.code ?? "",
                  title: deliverable.title,
                })}
              </Link>
            ) : null}
            {movement.purchase_request_id ? (
              <Link
                href={`/purchasing/requests/${movement.purchase_request_id}`}
                className="font-medium text-navy underline-offset-2 hover:underline"
              >
                {t("history.fromPurchase")}
              </Link>
            ) : null}
          </p>
        ) : null}
        {movement.notes ? (
          <p className="text-muted">
            «&nbsp;<bdi>{movement.notes}</bdi>&nbsp;»
          </p>
        ) : null}
        {showPart && movement.stock_item.location ? (
          <p className="text-xs text-muted">
            <bdi>{movement.stock_item.location}</bdi>
          </p>
        ) : null}
      </div>
      {/* Under the text in a narrow place, at the end of the line in a larger one. */}
      <time
        dateTime={movement.moved_at}
        className="col-start-3 text-xs text-muted @3xl:col-start-auto @3xl:pt-2 @3xl:text-end"
      >
        {format.dateTime(new Date(movement.moved_at), {
          dateStyle: "medium",
          timeStyle: "short",
          numberingSystem: "latn",
        })}
      </time>
    </li>
  );
}
