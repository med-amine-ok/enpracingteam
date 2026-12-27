"use client";

import {
  AlarmClock,
  BadgeCheck,
  CalendarCheck,
  CalendarClock,
  CalendarPlus,
  CalendarX,
  ClipboardList,
  CalendarOff,
  Hammer,
  HandHelping,
  TimerOff,
  ShieldX,
  Flag,
  GraduationCap,
  HeartHandshake,
  CalendarHeart,
  Target,
  FileWarning,
  Trophy,
  HandHeart,
  Handshake,
  PackageCheck,
  FileCheck,
  FileClock,
  FileX,
  ShieldQuestion,
  ClipboardCheck,
  Clock,
  Megaphone,
  Package,
  PackageMinus,
  RotateCcw,
  Send,
  ShieldAlert,
  ShieldCheck,
  ShoppingCart,
  WalletMinimal,
  Check,
  ChevronRight,
  Link2,
  MessageSquare,
  OctagonX,
  type LucideIcon,
} from "lucide-react";
import { useFormatter, useNow, useTranslations } from "next-intl";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Link } from "@/i18n/navigation";
import { cn } from "@/lib/utils";
import type { Ground, SeriousGround } from "@/features/discipline/api";
import type { Notification, NotificationData, NotificationKind } from "./api";
import { useMarkRead } from "./queries";

const ICONS: Record<NotificationKind, LucideIcon> = {
  message: Megaphone,
  validation_requested: ShieldAlert,
  validation_signed: ShieldCheck,
  purchase_approval_requested: ClipboardCheck,
  purchase_to_order: ShoppingCart,
  purchase_updated: Package,
  stock_low: PackageMinus,
  budget_exceeded: WalletMinimal,
  sponsor_assigned: Handshake,
  sponsor_follow_up: Handshake,
  sponsor_expiring: Handshake,
  meeting_scheduled: CalendarPlus,
  meeting_updated: CalendarX,
  meeting_reminder: CalendarClock,
  excuse_requested: ShieldQuestion,
  excuse_decided: CalendarCheck,
  action_assigned: ClipboardList,
  minutes_published: FileCheck,
  document_review_requested: FileClock,
  document_reviewed: FileX,
  loan_requested: HandHelping,
  loan_decided: PackageCheck,
  loan_overdue: TimerOff,
  loan_return_asked: HandHelping,
  reservation_cancelled: CalendarOff,
  certification_granted: Hammer,
  contribution_proposed: HandHeart,
  contribution_decided: HandHeart,
  ranking_published: Trophy,
  ranking_to_publish: Megaphone,
  warning_reported: Flag,
  warning_issued: FileWarning,
  exclusion_pending: ShieldX,
  objective_set: Target,
  training_planned: GraduationCap,
  volunteering_to_validate: HeartHandshake,
  volunteering_decided: HeartHandshake,
  volunteering_reminder: CalendarHeart,
  work_event: ClipboardList,
  bom_submitted: Send,
  bom_approved: BadgeCheck,
  bom_changes_requested: RotateCcw,
  deliverable_reminder: Clock,
  deliverable_late: AlarmClock,
};

/** The work events with an icon of their own; the others have the one of "work_event". */
const WORK_ICONS: Record<string, LucideIcon> = {
  deliverable_submitted: PackageCheck,
  deliverable_validated: Check,
  deliverable_revision_requested: RotateCcw,
  deliverable_commented: MessageSquare,
  blocker_reported: OctagonX,
  blocker_assigned: OctagonX,
  blocker_confirmed: OctagonX,
  blocker_not_confirmed: OctagonX,
  blocker_resolved: Check,
  dependency_added: Link2,
  dependency_released: Link2,
  dependency_proposed: Link2,
  dependency_proposal_approved: Link2,
  dependency_proposal_rejected: Link2,
  relief_claimed: CalendarClock,
  relief_approved: CalendarClock,
  relief_rejected: CalendarClock,
};

/** Red: late, blocked or over budget. Amber: something to put right or to answer. The sentence says it too. */
const RED: string[] = ["deliverable_late", "loan_overdue", "budget_exceeded", "blocker_reported"];
const AMBER: string[] = [
  "deliverable_revision_requested",
  "bom_changes_requested",
  "stock_low",
  "excuse_requested",
  "loan_return_asked",
  "volunteering_reminder",
  "sponsor_follow_up",
  "sponsor_expiring",
];

/** The ground of a breach or warning, or the serious behaviour of an exclusion, in the reader's language. */
function disciplineGround(data: NotificationData, t: ReturnType<typeof useTranslations<"Discipline">>) {
  const ground = data.ground ?? "";
  if (data.cause !== undefined) {
    return ground ? t(`serious.${ground as SeriousGround}`) : "";
  }
  return t(`ground.${ground as Ground}`);
}

/** The sentence of a purchase update, from what happened (and, for an approval, how far it went). */
function purchaseUpdateKey(data: NotificationData) {
  switch (data.action) {
    case "approved":
      return data.status === "a_valider_operations" ? "purchase_approved_leader" : "purchase_approved";
    case "refused":
      return "purchase_refused";
    case "ordered":
      return "purchase_ordered";
    case "order_cancelled":
      return "purchase_order_cancelled";
    case "received":
      return "purchase_received";
    case "partly_received":
      return "purchase_partly_received";
    case "closed_short":
      return "purchase_closed_short";
    case "cancelled":
      return "purchase_cancelled";
    default:
      return "purchase_updated";
  }
}

const EXCUSE_REASON_KEYS = { exam: 1, illness: 1, family: 1, mission: 1 } as const;
type ExcuseReasonKey = keyof typeof EXCUSE_REASON_KEYS;

/** The page a notification leads to (none for a message written by hand). */
export function notificationHref(notification: Notification) {
  const { target } = notification;
  const data = notification.data as NotificationData;
  if (target?.type === "bom") {
    return `/bom/${target.id}`;
  }
  if (target?.type === "work_order") {
    return `/work/orders/${target.id}`;
  }
  if (target?.type === "deliverable") {
    return `/work/deliverables/${target.id}`;
  }
  if (target?.type === "blocker") {
    return "/work/blockers";
  }
  if (target?.type === "dependency_link" || target?.type === "dependency_proposal") {
    return "/work/dependencies";
  }
  if (target?.type === "project") {
    return `/projects/${target.id}`;
  }
  if (target?.type === "subsystem" && data.project_id) {
    return `/projects/${data.project_id}?tab=subsystems`;
  }
  if (target?.type === "purchase_request") {
    return `/purchasing/requests/${target.id}`;
  }
  if (target?.type === "stock_item") {
    return `/stock/${target.id}`;
  }
  if (target?.type === "document") {
    return `/documents/${target.id}`;
  }
  if (target?.type === "meeting") {
    return `/meetings/${target.id}`;
  }
  if (target?.type === "equipment") {
    return `/workshop/${target.id}`;
  }
  if (target?.type === "warning") {
    return `/discipline/warnings/${target.id}`;
  }
  if (target?.type === "discipline_report" || target?.type === "exclusion") {
    return "/discipline";
  }
  if (target?.type === "contribution") {
    return "/ranking/contributions";
  }
  if (target?.type === "ranking") {
    return notification.kind === "ranking_to_publish" ? "/ranking/team" : "/ranking";
  }
  if (target?.type === "objective") {
    return "/engagement/objectives";
  }
  if (target?.type === "training") {
    return "/engagement/trainings";
  }
  if (target?.type === "volunteering") {
    return "/engagement";
  }
  if (target?.type === "budget") {
    return `/finance/budgets/${target.id}`;
  }
  if (target?.type === "sponsorship") {
    return `/finance/sponsors/${target.id}`;
  }
  return null;
}

/** The sentence, in the language of the page: names typed by members are kept in their own direction. */
export function NotificationText({ notification }: { notification: Notification }) {
  const t = useTranslations("Notifications");
  const tMeetings = useTranslations("Meetings");
  const tDiscipline = useTranslations("Discipline");
  const format = useFormatter();
  const data = notification.data as NotificationData;
  const actor = notification.actor ? `${notification.actor.first_name} ${notification.actor.last_name}` : t("someone");
  const tags = {
    who: (chunks: ReactNode) => <bdi>{chunks}</bdi>,
    what: (chunks: ReactNode) => <bdi>{chunks}</bdi>,
    quote: (chunks: ReactNode) => <bdi>{chunks}</bdi>,
  };
  const date = data.due_date
    ? format.dateTime(new Date(data.due_date), { day: "numeric", month: "long", numberingSystem: "latn" })
    : "";
  const values = {
    actor,
    subsystem: data.subsystem ?? "",
    excerpt: data.excerpt ?? "",
    date,
    part: data.part ?? "",
    quantity: String(data.quantity ?? ""),
    received: data.received ?? 0,
    requester: data.requester ?? "",
    supplier: data.supplier ?? "",
    reason: data.reason ?? "",
    place: data.location || t("noPlace"),
    threshold: String(data.threshold ?? ""),
    unit: data.unit ?? "",
    year: data.fiscal_year ?? "",
    spent: format.number(Number(data.spent ?? 0), { maximumFractionDigits: 2, numberingSystem: "latn" }),
    allocated: format.number(Number(data.allocated ?? 0), { maximumFractionDigits: 2, numberingSystem: "latn" }),
    meeting: data.meeting ?? "",
    when: data.starts_at
      ? format.dateTime(new Date(data.starts_at), {
          weekday: "short",
          day: "numeric",
          month: "short",
          hour: "2-digit",
          minute: "2-digit",
          numberingSystem: "latn",
        })
      : "",
    member: data.member ?? "",
    document: data.document ?? "",
    equipment: data.equipment ?? "",
    count: data.points ?? 0,
    level: String(data.number ?? ""),
    ground: data.ground ? disciplineGround(data, tDiscipline) : "",
    note: data.note ?? "",
    month: data.month
      ? format.dateTime(new Date(`${data.month}-15T12:00:00Z`), {
          month: "long",
          year: "numeric",
          numberingSystem: "latn",
        })
      : "",
    slot:
      data.reserved_from && data.reserved_to
        ? format.dateTimeRange(new Date(data.reserved_from), new Date(data.reserved_to), {
            day: "numeric",
            month: "short",
            hour: "2-digit",
            minute: "2-digit",
            numberingSystem: "latn",
          })
        : "",
    version: String(data.version ?? ""),
    reasonLabel:
      data.reason && data.reason in EXCUSE_REASON_KEYS ? tMeetings(`reason.${data.reason as ExcuseReasonKey}`) : "",
    objective: data.objective ?? "",
    training: data.training ?? "",
    volunteering: data.volunteering ?? "",
    bom: data.bom ?? "",
    revision: data.revision ?? "",
    title: data.title ?? "",
    daysLeft: data.days_left ?? 0,
    daysOverdue: data.days_overdue ?? 0,
    issue: data.issue ?? "none",
    sponsor: data.sponsor ?? "",
    day: data.date
      ? format.dateTime(new Date(`${data.date}T12:00:00Z`), { day: "numeric", month: "long", numberingSystem: "latn" })
      : "",
  };

  switch (notification.kind) {
    case "purchase_approval_requested":
      return data.level === "operations"
        ? t.rich("kinds.purchase_approval_requested_operations", { ...values, ...tags })
        : t.rich("kinds.purchase_approval_requested", { ...values, ...tags });
    case "purchase_updated":
      return t.rich(`kinds.${purchaseUpdateKey(data)}`, { ...values, ...tags });
    case "meeting_scheduled":
      return data.mandatory
        ? t.rich("kinds.meeting_scheduled_mandatory", { ...values, ...tags })
        : t.rich("kinds.meeting_scheduled", { ...values, ...tags });
    case "meeting_updated":
      return data.cancelled
        ? t.rich("kinds.meeting_cancelled", { ...values, ...tags })
        : t.rich("kinds.meeting_updated", { ...values, ...tags });
    case "document_reviewed":
      return data.approved
        ? t.rich("kinds.document_approved", { ...values, ...tags })
        : t.rich("kinds.document_rejected", { ...values, ...tags });
    case "contribution_decided":
      return data.approved
        ? t.rich("kinds.contribution_approved", { ...values, ...tags })
        : t.rich("kinds.contribution_refused", { ...values, ...tags });
    case "loan_decided":
      return data.approved
        ? t.rich("kinds.loan_approved", { ...values, ...tags })
        : t.rich("kinds.loan_refused", { ...values, ...tags });
    case "loan_return_asked":
      return data.message
        ? t.rich("kinds.loan_return_asked_message", { ...values, ...tags, message: data.message })
        : t.rich("kinds.loan_return_asked", { ...values, ...tags });
    case "reservation_cancelled":
      if (data.unavailable) {
        return t.rich("kinds.reservation_unavailable", { ...values, ...tags });
      }
      return data.excerpt
        ? t.rich("kinds.reservation_cancelled_reason", { ...values, ...tags })
        : t.rich("kinds.reservation_cancelled", { ...values, ...tags });
    case "objective_set":
      return data.due_date
        ? t.rich("kinds.objective_set_due", { ...values, ...tags })
        : t.rich("kinds.objective_set", { ...values, ...tags });
    case "training_planned":
      return data.starts_at
        ? t.rich("kinds.training_planned_session", { ...values, ...tags })
        : t.rich("kinds.training_planned", { ...values, ...tags });
    case "volunteering_decided":
      return data.approved
        ? t.rich("kinds.volunteering_validated", { ...values, ...tags })
        : t.rich("kinds.volunteering_refused", { ...values, ...tags });
    case "sponsor_expiring":
      return data.notice === 0
        ? t.rich("kinds.sponsor_ended", { ...values, ...tags })
        : t.rich("kinds.sponsor_expiring", { ...values, ...tags });
    case "excuse_decided":
      return data.accepted
        ? t.rich("kinds.excuse_accepted", { ...values, ...tags })
        : t.rich("kinds.excuse_refused", { ...values, ...tags });
    case "bom_changes_requested":
      return data.reason
        ? t.rich("kinds.bom_changes_requested_reason", { ...values, ...tags })
        : t.rich("kinds.bom_changes_requested", { ...values, ...tags });
    case "work_event": {
      const sentence = { ...values, title: data.title ?? "", ...tags };
      const event = `workEvents.${data.event}`;
      // What somebody wrote: a comment, a reason, what to fix (`note`: the rejections saved before).
      const written = data.excerpt || data.note;
      return (
        <>
          {t.has(event as "workEvents.wo_activated")
            ? t.rich(event as "workEvents.wo_activated", sentence)
            : t.rich("kinds.work_event", sentence)}
          {written ? <> {t.rich("written", { ...sentence, excerpt: written })}</> : null}
        </>
      );
    }
    case "message":
      return <bdi>{notification.message}</bdi>;
    default:
      return t.rich(`kinds.${notification.kind}`, { ...values, ...tags });
  }
}

type NotificationItemProps = {
  notification: Notification;
  /** In the bell's panel, which is narrow: a red dot instead of the word "Unread", and no arrow. */
  compact?: boolean;
  /** After a click (the bell's panel closes). */
  onOpen?: () => void;
};

/** One notification: what happened, in which project, when; opening it marks it read. */
export function NotificationItem({ notification, compact, onOpen }: NotificationItemProps) {
  const t = useTranslations("Notifications");
  const format = useFormatter();
  const now = useNow({ updateInterval: 60_000 });
  const markRead = useMarkRead();
  const data = notification.data as NotificationData;
  const subject = notification.kind === "work_event" ? (data.event ?? "") : notification.kind;
  const Icon = WORK_ICONS[subject] ?? ICONS[notification.kind];
  const href = notificationHref(notification);
  const unread = !notification.is_read;

  function open() {
    if (unread) {
      markRead.mutate(notification.id);
    }
    onOpen?.();
  }

  const content = (
    <>
      <span
        className={cn(
          "grid shrink-0 place-items-center rounded-md",
          compact ? "size-8" : "size-10",
          RED.includes(subject)
            ? "bg-racing-soft text-racing-strong"
            : AMBER.includes(subject)
              ? "bg-warning-soft text-warning"
              : "bg-info-soft text-navy",
        )}
        aria-hidden="true"
      >
        <Icon className={compact ? "size-4" : "size-5"} />
      </span>
      {/* The word "Unread" stands at the end of the line, or under the sentence when there is no room (a phone). */}
      <span className="flex min-w-0 flex-1 flex-wrap items-center gap-x-4 gap-y-1.5">
        <span className={cn("min-w-0 flex-1 space-y-0.5", !compact && "basis-64")}>
          <span className={cn("block text-sm leading-snug break-words text-ink", unread && "font-semibold")}>
            <NotificationText notification={notification} />
          </span>
          <span className="block text-xs text-muted">
            {data.project ? (
              <>
                <bdi>{data.project}</bdi>
                {" · "}
              </>
            ) : null}
            <time dateTime={notification.created_at}>
              {format.relativeTime(new Date(notification.created_at), now)}
            </time>
          </span>
        </span>
        {unread && !compact ? <Badge tone="info">{t("unreadMark")}</Badge> : null}
      </span>
      {unread && compact ? (
        <>
          <span className="mt-1.5 size-2 shrink-0 self-start rounded-full bg-racing" aria-hidden="true" />
          <span className="sr-only">{t("unreadMark")}</span>
        </>
      ) : null}
      {href && !compact ? (
        <ChevronRight className="size-4 shrink-0 text-subtle rtl:rotate-180" aria-hidden="true" />
      ) : null}
    </>
  );
  const itemClass = cn(
    "flex w-full gap-3 border-s-4 text-start transition-colors hover:bg-canvas focus-visible:-outline-offset-2",
    compact ? "items-start py-2.5 ps-3 pe-4" : "items-center py-3 ps-3 pe-4 sm:gap-4 sm:ps-4 sm:pe-5",
    unread ? "border-racing bg-info-soft/40" : "border-transparent",
  );
  return href ? (
    <Link href={href} onClick={open} className={itemClass}>
      {content}
    </Link>
  ) : (
    <button type="button" onClick={open} className={itemClass}>
      {content}
    </button>
  );
}
