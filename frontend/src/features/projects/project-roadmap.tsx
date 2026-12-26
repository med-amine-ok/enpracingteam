"use client";

import { CalendarRange } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { EmptyState } from "@/components/ui/empty-state";
import { UnitMark } from "@/components/ui/unit-mark";
import { useUnitLivery } from "@/features/members/use-members";
import type { Project } from "@/features/work/api";
import { ProjectHealthBadge } from "@/features/work/badges";
import { Link } from "@/i18n/navigation";
import { clubToday } from "@/lib/dates";
import { cn } from "@/lib/utils";

const DAY = 86_400_000;

function time(day: string) {
  return new Date(`${day}T12:00:00Z`).getTime();
}

/** The months between two days ("2026-10", with their first day and their length), for the timeline's scale. */
function monthsBetween(first: number, last: number) {
  const months: { key: string; start: number; days: number }[] = [];
  const cursor = new Date(first);
  cursor.setUTCDate(1);
  cursor.setUTCHours(12, 0, 0, 0);
  while (cursor.getTime() <= last) {
    const start = cursor.getTime();
    cursor.setUTCMonth(cursor.getUTCMonth() + 1);
    months.push({
      key: new Date(start).toISOString().slice(0, 7),
      start,
      days: Math.round((cursor.getTime() - start) / DAY),
    });
  }
  return months;
}

/** The project's official progress in whole %, as on the Work orders pages; 0 while nothing is planned. */
export function progressOf(project: Pick<Project, "work_progress">) {
  return Math.round(project.work_progress ?? 0);
}

/** The Figma's roadmap: each project with its dates as a bar on the months' scale, its progress inside it, and
 * today. Drawn once the projects are loaded, in the browser: "today" is never frozen at build time. */
export function ProjectRoadmap({ projects }: { projects: Project[] }) {
  const t = useTranslations("Projects");
  const format = useFormatter();
  const unitLivery = useUnitLivery();
  const dated = projects.filter((project) => project.start_date && project.end_date);
  const undated = projects.filter((project) => !project.start_date || !project.end_date);
  if (dated.length === 0) {
    return <EmptyState icon={<CalendarRange />} title={t("roadmapEmpty")} />;
  }
  const first = Math.min(...dated.map((project) => time(project.start_date!)));
  const last = Math.max(...dated.map((project) => time(project.end_date!)));
  const months = monthsBetween(first, last);
  const start = months[0].start;
  const end = months[months.length - 1].start + months[months.length - 1].days * DAY;
  const span = end - start;
  const share = (value: number) => `${((value - start) / span) * 100}%`;
  const today = time(clubToday(new Date()));
  const day = (value: string) =>
    format.dateTime(new Date(`${value}T12:00:00Z`), { dateStyle: "medium", numberingSystem: "latn" });

  return (
    <div className="space-y-4">
      <div className="overflow-x-auto rounded-lg border border-line bg-surface shadow-card">
        <div className="min-w-[760px]">
          <div className="grid grid-cols-[10rem_1fr] border-b border-line bg-canvas sm:grid-cols-[17rem_1fr]">
            <span className="px-4 py-2.5 text-xs font-semibold text-muted sm:px-5">{t("roadmapProject")}</span>
            <ol className="relative flex">
              {months.map((month) => (
                <li
                  key={month.key}
                  className="min-w-0 truncate border-s border-line px-2 py-2.5 text-xs font-semibold text-muted"
                  style={{ flex: `${month.days} 1 0` }}
                >
                  {format.dateTime(new Date(`${month.key}-15T12:00:00Z`), {
                    month: "short",
                    year: "2-digit",
                    numberingSystem: "latn",
                  })}
                </li>
              ))}
            </ol>
          </div>
          <ul>
            {dated.map((project) => {
              const colours = unitLivery(project.org_unit.code, project.org_unit.type);
              const from = time(project.start_date!);
              const to = time(project.end_date!) + DAY;
              const progress = progressOf(project);
              return (
                <li
                  key={project.id}
                  className="relative grid grid-cols-[10rem_1fr] border-b border-line transition-colors last:border-0 hover:bg-canvas sm:grid-cols-[17rem_1fr]"
                >
                  <div className="min-w-0 space-y-1.5 px-4 py-3 sm:px-5">
                    <Link
                      href={`/projects/${project.id}`}
                      dir="auto"
                      className="block text-sm leading-snug font-semibold break-words text-navy after:absolute after:inset-0 hover:text-racing rtl:text-right"
                    >
                      {project.name}
                    </Link>
                    <UnitMark color={colours.color} className="max-w-full text-xs text-muted">
                      {project.org_unit.name}
                    </UnitMark>
                    <div>
                      <ProjectHealthBadge health={project.health} />
                    </div>
                  </div>
                  <div className="relative min-h-16">
                    {/* The months, as in the first line. */}
                    <span className="absolute inset-0 flex" aria-hidden="true">
                      {months.map((month) => (
                        <span
                          key={month.key}
                          className="border-s border-line/70"
                          style={{ flex: `${month.days} 1 0` }}
                        />
                      ))}
                    </span>
                    {today >= start && today <= end ? (
                      <span
                        className="absolute inset-y-0 z-[1] w-0.5 bg-racing"
                        style={{ insetInlineStart: share(today) }}
                        aria-hidden="true"
                      />
                    ) : null}
                    <div
                      role="img"
                      aria-label={t("roadmapBar", {
                        name: project.name,
                        start: day(project.start_date!),
                        end: day(project.end_date!),
                        progress: String(progress),
                      })}
                      className="absolute top-1/2 h-6 -translate-y-1/2 overflow-hidden rounded bg-surface shadow-xs"
                      style={{
                        insetInlineStart: share(from),
                        width: `${((to - from) / span) * 100}%`,
                        // The outline says whose project it is; the filling, how far it is (never red).
                        border: `1px solid ${colours.color}`,
                      }}
                    >
                      <span
                        className={cn("block h-full", progress >= 100 ? "bg-green" : "bg-progress")}
                        style={{ width: `${progress}%` }}
                      />
                    </div>
                  </div>
                </li>
              );
            })}
          </ul>
        </div>
      </div>
      <p className="flex items-center gap-2 text-xs text-muted">
        <span className="inline-block h-3.5 w-0.5 bg-racing" aria-hidden="true" />
        {t("roadmapToday", { date: day(clubToday(new Date())) })}
      </p>
      {undated.length > 0 ? (
        <p className="text-sm text-muted">
          {t("roadmapUndated", { names: undated.map((project) => project.name).join(", ") })}
        </p>
      ) : null}
    </div>
  );
}
