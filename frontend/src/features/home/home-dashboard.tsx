"use client";

import {
  AlertTriangle,
  ArrowRight,
  Bell,
  Bot,
  Boxes,
  CalendarDays,
  ClipboardList,
  Clock,
  FileText,
  FolderKanban,
  HandHeart,
  ListChecks,
  MapPin,
  Network,
  OctagonX,
  ShieldAlert,
  ShoppingCart,
  Trophy,
  UserRound,
  Users,
  Wallet,
  Wrench,
} from "lucide-react";
import { useTranslations } from "next-intl";
import Image from "next/image";
import type { ReactNode } from "react";
import { Badge } from "@/components/ui/badge";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { CarStage } from "@/components/ui/car-stage";
import { DateTile } from "@/components/ui/date-tile";
import { PageShell } from "@/components/ui/page-shell";
import { ProgressBar } from "@/components/ui/progress-bar";
import { LoadError } from "@/components/ui/load-error";
import { StatStrip } from "@/components/ui/stat-strip";
import { useMe } from "@/features/auth/use-me";
import { useMemberLivery } from "@/features/members/use-member-livery";
import { MeetingBadges, useWhen } from "@/features/meetings/meeting-parts";
import { useMeetings } from "@/features/meetings/queries";
import { progressOf } from "@/features/projects/project-roadmap";
import type { Project } from "@/features/work/api";
import { useProjects } from "@/features/work/queries";
import type { Deliverable } from "@/features/workflow/api";
import { DeliverableStates } from "@/features/workflow/badges";
import { deadlineOf, isoDay } from "@/features/workflow/hub/parts";
import { useWorkDashboard } from "@/features/workflow/queries";
import { Link } from "@/i18n/navigation";
import { livery } from "@/lib/livery";
import { cn } from "@/lib/utils";

/** The home page, as the Figma's dashboard: the command centre, key figures, my deliverables, sessions, projects. */
export function HomeDashboard() {
  const t = useTranslations("Home");
  const me = useMe();
  const work = useWorkDashboard();
  const projects = useProjects();
  const canAccessRanking = Boolean(me.data?.capabilities?.ranking?.can_access_monthly);
  const canAccessFinance = Boolean(me.data?.capabilities?.can_access_finance);
  const mine = work.data?.member;
  const blocked = mine?.deliverables.filter((item) => item.execution_state !== "normal").length ?? 0;
  const active = projects.data?.filter((project) => project.status === "active") ?? [];
  // A project with nothing planned yet has no progress: it is left out, as in the season's own progress.
  const planned = active.filter((project) => project.work_progress !== null);
  const average = planned.length
    ? Math.round(planned.reduce((sum, project) => sum + progressOf(project), 0) / planned.length)
    : 0;

  return (
    <PageShell>
      <Hero progress={projects.data ? average : null} />

      <StatStrip
        label={t("figures")}
        stats={[
          {
            key: "open",
            label: t("kpiOpen"),
            value: mine ? mine.cards.active : "—",
            hint: t("kpiOpenHint"),
            icon: <ListChecks />,
            href: "/work/my",
          },
          {
            key: "overdue",
            label: t("kpiOverdue"),
            value: mine ? mine.cards.overdue : "—",
            hint: t("kpiOverdueHint"),
            icon: <AlertTriangle />,
            tone: mine && mine.cards.overdue > 0 ? "danger" : "neutral",
            href: "/work/my",
          },
          {
            key: "blocked",
            label: t("kpiBlocked"),
            value: mine ? blocked : "—",
            hint: t("kpiBlockedHint"),
            icon: <OctagonX />,
            tone: blocked > 0 ? "warning" : "neutral",
            href: "/work/my",
          },
          {
            key: "projects",
            label: t("kpiProjects"),
            value: projects.data ? active.length : "—",
            hint: projects.data ? t("kpiProjectsHint", { count: projects.data.length }) : undefined,
            icon: <FolderKanban />,
            href: "/projects",
          },
        ]}
      />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-5">
        <div className="lg:col-span-3">
          <MyDeliverables items={mine?.deliverables} error={work.error} overdue={mine?.cards.overdue ?? 0} />
        </div>
        <div className="space-y-5 lg:col-span-2">
          <NextMeeting />
          <ProjectsProgress projects={projects.data ? active : undefined} error={projects.error} />
        </div>
      </div>

      <section className="space-y-3 pt-1" aria-labelledby="shortcuts-title">
        <h2 id="shortcuts-title" className="heading text-xl font-bold tracking-wide text-navy">
          {t("shortcutsTitle")}
        </h2>
        <ul className="grid grid-cols-2 gap-2.5 lg:grid-cols-3 xl:grid-cols-4">
          <Shortcut href="/profile" icon={<UserRound />} title={t("shortcutProfile")} text={t("shortcutProfileText")} />
          <Shortcut
            href="/directory"
            icon={<Users />}
            title={t("shortcutDirectory")}
            text={t("shortcutDirectoryText")}
          />
          <Shortcut
            href="/org-chart"
            icon={<Network />}
            title={t("shortcutOrgChart")}
            text={t("shortcutOrgChartText")}
          />
          <Shortcut
            href="/projects"
            icon={<FolderKanban />}
            title={t("shortcutProjects")}
            text={t("shortcutProjectsText")}
          />
          <Shortcut href="/work/my" icon={<ClipboardList />} title={t("shortcutWork")} text={t("shortcutWorkText")} />
          <Shortcut
            href="/meetings"
            icon={<CalendarDays />}
            title={t("shortcutMeetings")}
            text={t("shortcutMeetingsText")}
          />
          <Shortcut
            href="/documents"
            icon={<FileText />}
            title={t("shortcutDocuments")}
            text={t("shortcutDocumentsText")}
          />
          <Shortcut href="/workshop" icon={<Wrench />} title={t("shortcutWorkshop")} text={t("shortcutWorkshopText")} />
          {canAccessRanking ? (
            <Shortcut href="/ranking" icon={<Trophy />} title={t("shortcutRanking")} text={t("shortcutRankingText")} />
          ) : null}
          <Shortcut
            href="/discipline"
            icon={<ShieldAlert />}
            title={t("shortcutDiscipline")}
            text={t("shortcutDisciplineText")}
          />
          <Shortcut
            href="/engagement"
            icon={<HandHeart />}
            title={t("shortcutEngagement")}
            text={t("shortcutEngagementText")}
          />
          <Shortcut href="/assistant" icon={<Bot />} title={t("shortcutAssistant")} text={t("shortcutAssistantText")} />
          <Shortcut
            href="/purchasing"
            icon={<ShoppingCart />}
            title={t("shortcutPurchasing")}
            text={t("shortcutPurchasingText")}
          />
          <Shortcut href="/stock" icon={<Boxes />} title={t("shortcutStock")} text={t("shortcutStockText")} />
          {canAccessFinance ? (
            <Shortcut href="/finance" icon={<Wallet />} title={t("shortcutFinance")} text={t("shortcutFinanceText")} />
          ) : null}
          <Shortcut
            href="/notifications"
            icon={<Bell />}
            title={t("shortcutNotifications")}
            text={t("shortcutNotificationsText")}
          />
        </ul>
      </section>
    </PageShell>
  );
}

/** The Figma's "command centre": the member's department and its car, and how far the projects are. */
function Hero({ progress }: { progress: number | null }) {
  const t = useTranslations("Home");
  const { data: member } = useMe();
  const mine = useMemberLivery();
  // The club's night blue and red, without a car, until the member's department is known.
  const colours = mine?.colours ?? livery("team");
  const lit = Math.round((progress ?? 0) / 10);
  return (
    <CarStage
      livery={{ color: colours.color, shade: colours.shade, car: mine?.car.car ?? null }}
      size="hero"
      className="flex min-h-68 flex-col justify-between gap-8 p-6 sm:px-8"
    >
      <div className="md:max-w-[48%]">
        <p className="flex min-h-9 items-center gap-3 text-sm font-semibold text-white/90">
          {mine ? (
            <>
              <span
                className="grid size-9 shrink-0 place-items-center rounded-full border-2 bg-black/45"
                style={{ borderColor: colours.color }}
              >
                <Image src={colours.logo} alt="" width={48} height={48} className="size-6 object-contain" />
              </span>
              <bdi>{mine.unit ?? t("heroEyebrow")}</bdi>
            </>
          ) : null}
        </p>
        {member ? (
          <h1 className="heading mt-4 text-4xl leading-none font-extrabold break-words sm:text-5xl sm:leading-none rtl:leading-tight">
            {t("greeting", { name: member.first_name })}
          </h1>
        ) : (
          <div className="mt-4 h-12 w-64 max-w-full animate-pulse rounded bg-white/10" aria-hidden="true" />
        )}
        <p className="mt-2.5 max-w-md text-sm leading-relaxed text-steel">{t("intro")}</p>
      </div>
      <div className="flex items-center gap-4">
        <p className="heading text-4xl leading-none font-bold tabular-nums">
          {progress === null ? "—" : `${progress}%`}
        </p>
        <div className="space-y-1.5">
          <p className="text-sm leading-tight text-steel">{t("projectsProgress")}</p>
          {/* Shift lights: white, whatever the department (the figure beside them says the same). */}
          <span className="flex gap-1" aria-hidden="true">
            {Array.from({ length: 10 }, (_, index) => (
              <span
                key={index}
                className={cn(
                  "h-2 w-4 -skew-x-[18deg] sm:w-5",
                  index < lit ? "bg-white shadow-[0_0_8px_rgb(255_255_255/0.45)]" : "bg-white/15",
                )}
              />
            ))}
          </span>
        </div>
      </div>
    </CarStage>
  );
}

/** "See them all", at the end of a card's title. */
function MoreLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <Link
      href={href}
      className="inline-flex shrink-0 items-center gap-1.5 text-sm font-semibold text-muted transition-colors hover:text-racing"
    >
      {children}
      <ArrowRight className="size-3.5 rtl:rotate-180" aria-hidden="true" />
    </Link>
  );
}

/** The deliverables assigned to me, the same list as "My work", the nearest deadlines (so the late ones) first. */
function MyDeliverables({
  items,
  error,
  overdue,
}: {
  items: Deliverable[] | undefined;
  error: Error | null;
  overdue: number;
}) {
  const t = useTranslations("Home");
  const shown = [...(items ?? [])]
    .sort((a, b) => (deadlineOf(a) ?? "9999").localeCompare(deadlineOf(b) ?? "9999"))
    .slice(0, 6);
  return (
    <Card
      flush
      className="flex h-full flex-col"
      title={t("myDeliverables")}
      badge={
        overdue > 0 ? (
          <Badge tone="danger">{t("overdueDeliverables", { count: overdue, shown: String(overdue) })}</Badge>
        ) : null
      }
      action={<MoreLink href="/work/my">{t("openMyWork")}</MoreLink>}
    >
      {error ? (
        <div className="p-4 sm:p-5">
          <LoadError error={error} />
        </div>
      ) : !items ? (
        <div className="p-4 sm:p-5">
          <LinesPlaceholder lines={4} />
        </div>
      ) : shown.length === 0 ? (
        <div className="grid flex-1 place-content-center justify-items-center gap-3 px-5 py-10 text-center text-sm text-muted">
          <ListChecks className="size-8 text-subtle" aria-hidden="true" />
          {t("noOpenDeliverables")}
        </div>
      ) : (
        <ul className="divide-y divide-line">
          {shown.map((item) => (
            <DeliverableRow key={item.id} item={item} />
          ))}
        </ul>
      )}
    </Card>
  );
}

function DeliverableRow({ item }: { item: Deliverable }) {
  const t = useTranslations("Home");
  const deadline = deadlineOf(item);
  const late = deadline !== null && deadline < isoDay() && item.status !== "submitted";
  return (
    <li>
      <Link
        href={`/work/deliverables/${item.id}`}
        className="flex items-center gap-4 px-4 py-2.5 transition-colors hover:bg-canvas focus-visible:-outline-offset-2 sm:px-5"
      >
        <DateTile date={deadline} tone={late ? "late" : "plain"} />
        <span className="flex min-w-0 flex-1 flex-wrap items-center gap-x-4 gap-y-1.5">
          {/* Written whole: cut short on an Arabic page, a French title would lose its beginning. */}
          <span className="min-w-0 flex-1 basis-44">
            <span className="block text-sm leading-snug font-semibold break-words text-navy">
              <bdi>{item.title}</bdi>
            </span>
            <span className="mt-0.5 block text-xs text-muted">
              <bdi>{item.work_order.project?.name ?? item.work_order.title}</bdi>
              {late ? <span className="font-semibold text-racing-strong"> · {t("kpiOverdue")}</span> : null}
            </span>
          </span>
          <DeliverableStates
            status={item.status ?? "draft"}
            depState={item.dep_state ?? "no_blocking_dependencies"}
            executionState={item.execution_state ?? "normal"}
          />
        </span>
      </Link>
    </li>
  );
}

/** The active projects with their progress, coloured as in the Figma. */
function ProjectsProgress({ projects, error }: { projects: Project[] | undefined; error: Error | null }) {
  const t = useTranslations("Home");
  return (
    <Card flush title={t("projectsTitle")} action={<MoreLink href="/projects">{t("allProjects")}</MoreLink>}>
      {error ? (
        <div className="p-4 sm:p-5">
          <LoadError error={error} />
        </div>
      ) : !projects ? (
        <div className="p-4 sm:p-5">
          <LinesPlaceholder lines={3} />
        </div>
      ) : projects.length === 0 ? (
        <p className="p-4 text-sm text-muted sm:p-5">{t("noProjects")}</p>
      ) : (
        <ul className="divide-y divide-line">
          {projects.map((project) => {
            const value = progressOf(project);
            return (
              <li key={project.id}>
                <Link
                  href={`/projects/${project.id}`}
                  className="block space-y-2 px-4 py-3 transition-colors hover:bg-canvas focus-visible:-outline-offset-2 sm:px-5"
                >
                  <span className="flex items-center justify-between gap-3">
                    <span className="flex min-w-0 flex-wrap items-center gap-x-2.5 gap-y-1">
                      <bdi className="max-w-full font-display text-base leading-tight font-bold tracking-wide text-navy uppercase">
                        {project.name}
                      </bdi>
                      {project.project_manager ? (
                        <bdi className="text-xs text-muted">
                          {project.project_manager.first_name} {project.project_manager.last_name}
                        </bdi>
                      ) : null}
                      {project.deliverables_blocked > 0 ? (
                        <Badge tone="danger">{t("blockedCount", { count: project.deliverables_blocked })}</Badge>
                      ) : null}
                    </span>
                    <span className="font-display text-xl leading-none font-bold text-navy tabular-nums">{value}%</span>
                  </span>
                  <ProgressBar value={value} label={t("progressOf", { name: project.name })} className="block" />
                </Link>
              </li>
            );
          })}
        </ul>
      )}
    </Card>
  );
}

/** The viewer's next session: when, where, and whether it is mandatory. */
function NextMeeting() {
  const t = useTranslations("Home");
  const when = useWhen();
  const meetings = useMeetings("upcoming");
  const next = meetings.data?.find((meeting) => meeting.status === "planned");
  return (
    <Card flush title={t("nextMeeting")} action={<MoreLink href="/meetings">{t("allMeetings")}</MoreLink>}>
      {meetings.error ? (
        <div className="p-4 sm:p-5">
          <LoadError error={meetings.error} />
        </div>
      ) : !meetings.data ? (
        <div className="p-4 sm:p-5">
          <LinesPlaceholder lines={2} />
        </div>
      ) : next ? (
        <Link
          href={`/meetings/${next.id}`}
          className="flex items-start gap-4 p-4 transition-colors hover:bg-canvas focus-visible:-outline-offset-2 sm:px-5"
        >
          <DateTile date={next.starts_at} tone="solid" />
          <span className="min-w-0 flex-1 space-y-1.5">
            <span dir="auto" className="block leading-snug font-semibold text-ink">
              {next.title}
            </span>
            <span className="flex items-center gap-1.5 text-sm text-muted">
              <Clock className="size-3.5 shrink-0" aria-hidden="true" />
              {when(next.starts_at, next.ends_at)}
            </span>
            {next.location ? (
              <span className="flex items-center gap-1.5 text-sm text-muted">
                <MapPin className="size-3.5 shrink-0" aria-hidden="true" />
                <bdi className="min-w-0 truncate">{next.location}</bdi>
              </span>
            ) : null}
            <MeetingBadges meeting={next} />
          </span>
        </Link>
      ) : (
        <p className="p-4 text-sm text-muted sm:p-5">{t("noMeeting")}</p>
      )}
    </Card>
  );
}

function Shortcut({ href, icon, title, text }: { href: string; icon: ReactNode; title: string; text: string }) {
  return (
    <li>
      <Link
        href={href}
        className="group flex h-full min-h-14 items-center gap-3 rounded-lg border border-line bg-surface px-3 py-2.5 transition-colors hover:border-racing/40 hover:bg-white hover:shadow-card"
      >
        <span className="slant grid size-9 shrink-0 place-items-center bg-navy text-white transition-colors group-hover:bg-racing [&>svg]:size-[18px]">
          {icon}
        </span>
        <span className="min-w-0 flex-1">
          <span className="block font-display text-[0.9375rem] leading-tight font-bold tracking-wide break-words text-navy uppercase">
            {title}
          </span>{" "}
          <span className="hidden text-xs leading-snug text-muted sm:block">{text}</span>
        </span>
      </Link>
    </li>
  );
}
