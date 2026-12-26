"use client";

import {
  CalendarClock,
  CalendarPlus,
  ClipboardList,
  ClipboardPlus,
  Inbox,
  ListChecks,
  OctagonAlert,
  PackageCheck,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";
import { useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LoadError } from "@/components/ui/load-error";
import { MoreLink } from "@/components/ui/more-link";
import { PageShell } from "@/components/ui/page-shell";
import { StatStrip } from "@/components/ui/stat-strip";
import { Link } from "@/i18n/navigation";
import type { Activity, Blocker, Deliverable, WorkDashboard as Dashboard, Workload } from "../api";
import { ImpactBadge, SeverityBadge } from "../badges";
import { useWorkDashboard } from "../queries";
import { DeliverableRow, codeAndTitle } from "../rows";
import { WorkflowHeader } from "../workflow-header";
import { deadlineOf, Empty, isoDay, personName, useDates } from "./parts";
import { WorkSearch } from "./work-search";

/**
 * The work module's home (front guide §5): the member's own work, and for a Head the decisions and risks of the
 * departments they lead. Operational only: no figure here comes from the scoring (guide §2.1).
 */
export function WorkDashboard() {
  const t = useTranslations("WorkHub");
  const dashboard = useWorkDashboard();
  return (
    <PageShell>
      <WorkflowHeader current="dashboard" description={t("dashboard.intro")}>
        <div className="flex flex-wrap gap-2.5 max-sm:w-full max-sm:*:flex-1">
          <Link href="/work/blockers" className={buttonClassName("secondary")}>
            <OctagonAlert className="size-4 shrink-0" aria-hidden="true" />
            {t("dashboard.reportBlocker")}
          </Link>
          <Link href="/work/orders/new" className={buttonClassName()}>
            <ClipboardPlus className="size-4 shrink-0" aria-hidden="true" />
            {t("dashboard.proposeOrder")}
          </Link>
        </div>
      </WorkflowHeader>
      <WorkSearch />
      {dashboard.isError ? (
        <div className="space-y-3">
          <LoadError error={dashboard.error} />
          <Button variant="secondary" onClick={() => dashboard.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !dashboard.data ? (
        <LinesPlaceholder lines={6} />
      ) : (
        <Content member={dashboard.data.member} head={dashboard.data.head} />
      )}
    </PageShell>
  );
}

function Content({ member, head }: { member: Dashboard["member"]; head: Dashboard["head"] }) {
  const t = useTranslations("WorkHub");
  const today = isoDay();
  const upcoming = member.deliverables
    .filter((item) => {
      const deadline = deadlineOf(item);
      return deadline && deadline >= today;
    })
    .sort((a, b) => (deadlineOf(a) ?? "").localeCompare(deadlineOf(b) ?? ""))
    .slice(0, 8);
  const upcomingCard = (
    <Card flush title={t("dashboard.upcoming")}>
      {upcoming.length === 0 ? (
        <Empty inset>{t("dashboard.upcomingEmpty")}</Empty>
      ) : (
        <ul className="divide-y divide-line">
          {upcoming.map((item) => (
            <UpcomingLine key={item.id} item={item} />
          ))}
        </ul>
      )}
    </Card>
  );
  return (
    <>
      <Figures cards={member.cards} />
      <div className="grid grid-cols-1 items-start gap-5 lg:grid-cols-3">
        <div className="space-y-5 lg:col-span-2">
          <Card
            flush
            title={t("dashboard.today")}
            action={<MoreLink href="/work/my">{t("dashboard.openMyWork")}</MoreLink>}
          >
            <DeliverableList items={member.deliverables} empty={t("dashboard.todayEmpty")} />
          </Card>
          {head ? (
            <>
              <Card flush title={t("dashboard.head.toReviewList")}>
                <DeliverableList items={head.to_review} empty={t("dashboard.head.toReviewEmpty")} />
              </Card>
              <div id="attention" className="scroll-mt-24">
                <Card flush title={t("dashboard.head.attentionList")} description={t("dashboard.head.attentionIntro")}>
                  <DeliverableList items={head.attention} empty={t("dashboard.head.attentionEmpty")} />
                </Card>
              </div>
            </>
          ) : null}
          <Card flush title={t("dashboard.recent")}>
            {member.recent.length === 0 ? (
              <Empty inset>{t("dashboard.recentEmpty")}</Empty>
            ) : (
              <ul className="divide-y divide-line">
                {member.recent.map((entry) => (
                  <ActivityLine key={entry.id} entry={entry} />
                ))}
              </ul>
            )}
          </Card>
        </div>
        <div className="space-y-5">
          {head ? (
            <>
              <Departments cards={head.cards} />
              <Card flush title={t("dashboard.head.workload")}>
                <div className="p-4 sm:p-5">
                  <WorkloadList rows={head.workload} />
                </div>
              </Card>
              <Card flush title={t("dashboard.head.highBlockers")}>
                {head.high_blockers.length === 0 ? (
                  <Empty inset>{t("dashboard.head.highBlockersEmpty")}</Empty>
                ) : (
                  <ul className="divide-y divide-line">
                    {head.high_blockers.map((blocker) => (
                      <HighBlocker key={blocker.id} blocker={blocker} />
                    ))}
                  </ul>
                )}
              </Card>
            </>
          ) : null}
          {upcomingCard}
        </div>
      </div>
    </>
  );
}

/** The member's own figures, each opening its list: coloured only when something asks for attention. */
function Figures({ cards }: { cards: Dashboard["member"]["cards"] }) {
  const t = useTranslations("WorkHub");
  const mine = "/work/deliverables?assignee=me";
  return (
    <StatStrip
      label={t("dashboard.myCards")}
      stats={[
        { key: "active", label: t("dashboard.cards.active"), value: cards.active, href: mine },
        {
          key: "dueSoon",
          label: t("dashboard.cards.dueSoon"),
          value: cards.due_soon,
          hint: t("dashboard.cards.dueSoonHint"),
          href: `${mine}&deadline_after=${isoDay()}&deadline_before=${isoDay(7)}`,
        },
        {
          key: "overdue",
          label: t("dashboard.cards.overdue"),
          value: cards.overdue,
          tone: cards.overdue > 0 ? "danger" : "neutral",
          href: `${mine}&deadline_before=${isoDay(-1)}&status=ready,in_progress,revision_requested`,
        },
        {
          key: "waiting",
          label: t("dashboard.cards.waiting"),
          value: cards.waiting,
          href: `${mine}&dep_state=waiting`,
        },
        {
          key: "revision",
          label: t("dashboard.cards.revision"),
          value: cards.revision_requested,
          tone: cards.revision_requested > 0 ? "warning" : "neutral",
          href: `${mine}&status=revision_requested`,
        },
        {
          key: "blockers",
          label: t("dashboard.cards.blockers"),
          value: cards.blockers,
          tone: cards.blockers > 0 ? "warning" : "neutral",
          href: "/work/blockers?mine=1",
        },
        {
          key: "validated",
          label: t("dashboard.cards.validated"),
          value: cards.validated,
          href: `${mine}&status=validated`,
        },
      ]}
    />
  );
}

function UpcomingLine({ item }: { item: Deliverable }) {
  const { day } = useDates();
  return (
    <li className="flex items-start gap-3 px-4 py-2.5 text-sm sm:px-5">
      <CalendarClock className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden="true" />
      <div className="min-w-0">
        <Link
          href={`/work/deliverables/${item.id}`}
          dir="auto"
          className="block font-medium break-words text-navy hover:text-racing"
        >
          {item.title}
        </Link>
        <p className="text-xs text-muted">{day(deadlineOf(item))}</p>
      </div>
    </li>
  );
}

function ActivityLine({ entry }: { entry: Activity }) {
  const tWorkflow = useTranslations("Workflow");
  const { moment } = useDates();
  const who = personName(entry.actor) || tWorkflow("system");
  const text = `${who} ${tWorkflow(`action.${entry.action}`)} · ${tWorkflow(`entity.${entry.entity_type}`)}`;
  return (
    <li className="flex flex-wrap items-baseline justify-between gap-x-3 gap-y-0.5 px-4 py-2.5 text-sm sm:px-5">
      {entry.deliverable ? (
        <Link href={`/work/deliverables/${entry.deliverable}`} className="text-ink hover:text-racing">
          {text}
        </Link>
      ) : (
        <span className="text-ink">{text}</span>
      )}
      <span className="text-xs text-muted">{moment(entry.occurred_at)}</span>
    </li>
  );
}

/** What the departments the viewer leads ask of them. */
function Departments({ cards }: { cards: NonNullable<Dashboard["head"]>["cards"] }) {
  const t = useTranslations("WorkHub");
  return (
    <Card flush title={t("dashboard.headTitle")}>
      <ul className="divide-y divide-line">
        <Count
          icon={Inbox}
          label={t("dashboard.head.proposals")}
          hint={t("dashboard.head.proposalsHint", {
            orders: cards.wo_proposals,
            deliverables: cards.deliverable_proposals,
          })}
          value={cards.wo_proposals + cards.deliverable_proposals}
          href="/work/proposals"
        />
        <Count
          icon={PackageCheck}
          label={t("dashboard.head.toReview")}
          value={cards.to_review}
          href="/work/deliverables?status=submitted"
        />
        <Count
          icon={OctagonAlert}
          label={t("dashboard.head.openBlockers")}
          value={cards.open_blockers}
          href="/work/blockers?status=open"
        />
        <Count
          icon={CalendarPlus}
          label={t("dashboard.head.relief")}
          hint={t("dashboard.head.reliefHint")}
          value={cards.relief_claims}
        />
        <Count icon={TriangleAlert} label={t("dashboard.head.attention")} value={cards.attention} href="#attention" />
        <Count
          icon={ClipboardList}
          label={t("dashboard.head.activeOrders")}
          value={cards.active_work_orders}
          href="/work/orders?status=active,in_progress"
        />
        <Count icon={ListChecks} label={t("dashboard.head.activeDeliverables")} value={cards.active_deliverables} />
      </ul>
    </Card>
  );
}

/** A figure on a line of its own, which opens its list when there is one. */
function Count({
  icon: Icon,
  label,
  hint,
  value,
  href,
}: {
  icon: LucideIcon;
  label: string;
  hint?: string;
  value: number;
  href?: string;
}) {
  const classes = "flex min-h-12 items-center gap-3 px-4 py-2.5 sm:px-5";
  const body: ReactNode = (
    <>
      <Icon className="size-4.5 shrink-0 text-muted" aria-hidden="true" />
      <span className="min-w-0 flex-1">
        <span className="block text-sm text-ink">{label}</span>
        {hint ? <span className="block text-xs text-muted">{hint}</span> : null}
      </span>
      <span className="font-display text-xl leading-none font-bold text-navy tabular-nums">{value}</span>
    </>
  );
  return (
    <li>
      {href ? (
        <Link href={href} className={`${classes} transition-colors hover:bg-canvas focus-visible:-outline-offset-2`}>
          {body}
        </Link>
      ) : (
        <div className={classes}>{body}</div>
      )}
    </li>
  );
}

function DeliverableList({ items, empty }: { items: Deliverable[]; empty: string }) {
  if (items.length === 0) {
    return <Empty inset>{empty}</Empty>;
  }
  return (
    <ul className="divide-y divide-line">
      {items.map((item) => (
        <DeliverableRow key={item.id} item={item} />
      ))}
    </ul>
  );
}

/** Open Deliverables by member: a load to balance, not a comparison of results. Hence one neutral colour. */
export function WorkloadList({ rows }: { rows: Workload[] }) {
  const t = useTranslations("WorkHub");
  if (rows.length === 0) {
    return <Empty>{t("workloadEmpty")}</Empty>;
  }
  // Ten segments stand for five Deliverables at least, so that one alone does not fill the bar.
  const most = Math.max(5, ...rows.map((row) => row.open_deliverables));
  return (
    <ul className="space-y-3">
      {rows.map((row) => (
        <li key={row.member_id} className="space-y-1.5">
          <div className="flex items-baseline justify-between gap-3 text-sm">
            <bdi className="font-medium text-ink">{row.name}</bdi>
            <span className="shrink-0 text-xs text-muted">
              {t("openDeliverables", { count: row.open_deliverables })}
            </span>
          </div>
          <span className="segments block h-1.5 overflow-hidden rounded-xs bg-line" aria-hidden="true">
            <span className="block h-full bg-navy" style={{ width: `${(row.open_deliverables / most) * 100}%` }} />
          </span>
        </li>
      ))}
    </ul>
  );
}

function HighBlocker({ blocker }: { blocker: Blocker }) {
  const target = blocker.target;
  return (
    <li className="space-y-1.5 px-4 py-3 sm:px-5">
      <p dir="auto" className="text-sm font-medium break-words text-navy">
        {blocker.description}
      </p>
      {target ? (
        <Link
          href={target.kind === "deliverable" ? `/work/deliverables/${target.id}` : `/work/orders/${target.id}`}
          dir="auto"
          className="block text-xs text-muted hover:text-racing"
        >
          {codeAndTitle(target)}
        </Link>
      ) : null}
      <div className="flex flex-wrap items-center gap-1.5">
        <SeverityBadge severity={blocker.severity} />
        {blocker.impact ? <ImpactBadge impact={blocker.impact} /> : null}
      </div>
    </li>
  );
}
