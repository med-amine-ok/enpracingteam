"use client";

import { useFormatter, useTranslations } from "next-intl";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LoadError } from "@/components/ui/load-error";
import { ProgressBar } from "@/components/ui/progress-bar";
import { Link } from "@/i18n/navigation";
import { AttendanceBadge } from "./meeting-parts";
import { usePresence } from "./queries";

/** The member's presence score over the last 90 days (Ranking System §4) and their recent sessions. */
export function PresenceCard() {
  const t = useTranslations("Meetings");
  const format = useFormatter();
  const presence = usePresence();
  const data = presence.data;

  return (
    <Card title={t("presenceTitle")} description={t("presenceIntro")}>
      {presence.error ? (
        <LoadError error={presence.error} />
      ) : !data ? (
        <LinesPlaceholder lines={3} />
      ) : (
        <div className="space-y-4">
          <div className="flex items-center gap-4">
            <span className="heading text-5xl leading-none font-extrabold text-navy tabular-nums">
              {data.score === null
                ? "—"
                : format.number(data.score, { maximumFractionDigits: 1, numberingSystem: "latn" })}
            </span>
            <span className="min-w-0 flex-1 space-y-1.5 text-sm text-muted">
              <span className="block">{data.score === null ? t("notCalculable") : t("outOf100")}</span>
              {data.score === null ? null : (
                <ProgressBar value={data.score} label={t("presenceTitle")} className="block" />
              )}
            </span>
          </div>
          {data.history.length === 0 ? (
            <p className="text-sm text-muted">{t("noSessions")}</p>
          ) : (
            <ul className="divide-y divide-line">
              {data.history.slice(0, 8).map((row) => (
                <li
                  key={row.meeting.id}
                  className="flex flex-wrap items-center gap-x-3 gap-y-1 py-2.5 first:pt-0 last:pb-0"
                >
                  <Link
                    href={`/meetings/${row.meeting.id}`}
                    dir="auto"
                    className="min-w-0 flex-1 basis-40 text-sm font-semibold break-words text-navy hover:text-racing rtl:text-right"
                  >
                    {row.meeting.title}
                  </Link>
                  <span className="text-xs text-muted">
                    {format.dateTime(new Date(row.meeting.starts_at), {
                      day: "numeric",
                      month: "short",
                      numberingSystem: "latn",
                    })}
                  </span>
                  <AttendanceBadge status={row.status} excuse={row.excuse_status} />
                  {row.counted ? null : <span className="text-xs text-muted">{t("notCounted")}</span>}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </Card>
  );
}
