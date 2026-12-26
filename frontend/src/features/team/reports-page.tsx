"use client";

import { useMutation } from "@tanstack/react-query";
import { FileDown, FileSpreadsheet } from "lucide-react";
import { useFormatter, useLocale, useTranslations } from "next-intl";
import { useState, type ReactNode } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { Segmented } from "@/components/ui/segmented";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { clubToday } from "@/lib/dates";
import { errorText } from "@/lib/error-text";
import { downloadReport, type MonthlyReport, type ReportFile, type ReportLanguage, type WeeklyReport } from "./api";
import { useMonthlyReport, useReportingRights, useWeeklyReport } from "./queries";
import { ColourBadge, MemberHealthBadge, useWarningText } from "./team-parts";

function thisMonth() {
  return clubToday(new Date()).slice(0, 7);
}

/**
 * The weekly team report and the monthly performance report (§11): a preview, then the PDF or the
 * Excel workbook, in French or English. The weekly one also reaches the Team Manager and the bureau
 * by e-mail every Sunday.
 */
export function ReportsPage() {
  const t = useTranslations("Team");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const locale = useLocale();
  const rights = useReportingRights();
  const allowed = !!rights.data?.reports;
  const [kind, setKind] = useState<"weekly" | "monthly">("weekly");
  const [month, setMonth] = useState(thisMonth());
  const [lang, setLang] = useState<ReportLanguage>(locale === "en" ? "en" : "fr");
  const weekly = useWeeklyReport(lang, allowed && kind === "weekly");
  const monthly = useMonthlyReport(month, lang, allowed && kind === "monthly");
  const current = kind === "weekly" ? weekly : monthly;
  const download = useMutation({
    mutationFn: (file: ReportFile) => {
      const stem = kind === "weekly" ? t("fileWeekly") : t("fileMonthly");
      const suffix = kind === "weekly" ? clubToday(new Date()) : month;
      return downloadReport(kind, { lang, file, month: kind === "monthly" ? month : undefined }, `${stem}-${suffix}`);
    },
  });

  return (
    <PageShell>
      <BackLink href="/team">{t("title")}</BackLink>
      <PageHeader eyebrow={tShell("groups.team")} title={t("reportsTitle")} description={t("reportsIntro")} />
      {rights.data && !allowed ? (
        <Alert tone="info">{t("reportsForbidden")}</Alert>
      ) : (
        <>
          <Card className="flex flex-wrap items-end gap-4">
            <Segmented
              label={t("reportKind")}
              value={kind}
              onChange={setKind}
              options={[
                { value: "weekly", label: t("weekly") },
                { value: "monthly", label: t("monthly") },
              ]}
            />
            {kind === "monthly" ? (
              <div className="w-44">
                <TextField
                  label={t("month")}
                  type="month"
                  valueDir="ltr"
                  value={month}
                  onChange={(event) => setMonth(event.target.value)}
                />
              </div>
            ) : null}
            <div className="w-40">
              <SelectField
                label={t("language")}
                value={lang}
                onChange={(event) => setLang(event.target.value as ReportLanguage)}
              >
                <option value="fr">Français</option>
                <option value="en">English</option>
              </SelectField>
            </div>
            <div className="ms-auto flex flex-wrap gap-2 max-lg:ms-0">
              <Button
                onClick={() => download.mutate("pdf")}
                loading={download.isPending && download.variables === "pdf"}
              >
                <FileDown className="size-4" aria-hidden="true" />
                {t("downloadPdf")}
              </Button>
              <Button
                variant="secondary"
                onClick={() => download.mutate("xlsx")}
                loading={download.isPending && download.variables === "xlsx"}
              >
                <FileSpreadsheet className="size-4" aria-hidden="true" />
                {t("downloadXlsx")}
              </Button>
            </div>
            {kind === "weekly" ? <p className="basis-full text-sm text-muted">{t("weeklyByMail")}</p> : null}
          </Card>
          {download.isError ? <Alert tone="error">{errorText(download.error, tErrors)}</Alert> : null}
          {current.isError ? (
            <Alert tone="error">{errorText(current.error, tErrors)}</Alert>
          ) : !current.data ? (
            <Card>
              <LinesPlaceholder lines={6} />
            </Card>
          ) : kind === "weekly" ? (
            <WeeklyPreview report={current.data as WeeklyReport} />
          ) : (
            <MonthlyPreview report={current.data as MonthlyReport} />
          )}
        </>
      )}
    </PageShell>
  );
}

function Section({ title, count, children }: { title: string; count: number; children: ReactNode }) {
  const t = useTranslations("Team");
  return (
    <Card flush title={`${title} (${count})`}>
      {count === 0 ? <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("nothing")}</p> : children}
    </Card>
  );
}

function Lines({ items }: { items: ReactNode[] }) {
  return (
    <ul className="divide-y divide-line">
      {items.map((item, index) => (
        <li key={index} className="px-4 py-3 text-sm break-words text-ink sm:px-5">
          {item}
        </li>
      ))}
    </ul>
  );
}

function usePeriod() {
  const format = useFormatter();
  const t = useTranslations("Team");
  return (start: string, end: string) =>
    t("period", {
      start: format.dateTime(new Date(start), { dateStyle: "medium", numberingSystem: "latn" }),
      end: format.dateTime(new Date(end), { dateStyle: "medium", numberingSystem: "latn" }),
    });
}

function WeeklyPreview({ report }: { report: WeeklyReport }) {
  const t = useTranslations("Team");
  const format = useFormatter();
  const period = usePeriod();
  const text = useWarningText();
  const day = (value: string | null | undefined) =>
    value ? format.dateTime(new Date(value), { day: "numeric", month: "short", numberingSystem: "latn" }) : "—";
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <h2 className="heading text-2xl leading-tight font-bold text-navy">{report.title}</h2>
        <ColourBadge colour={report.overall} />
        <span className="text-sm text-muted">{period(report.start, report.end)}</span>
      </div>
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Section title={t("section.achievements")} count={report.achievements.length}>
          <Lines items={report.achievements.map((row) => [row.title, row.project].filter(Boolean).join(" · "))} />
        </Section>
        <Section title={t("section.delayed")} count={report.delayed.length}>
          <Lines
            items={report.delayed.map((row) =>
              t("delayedLine", { title: row.title, date: day(row.deadline), days: String(row.days_late ?? 0) }),
            )}
          />
        </Section>
        <Section title={t("section.criticalBlockers")} count={report.critical_blockers.length}>
          <Lines items={report.critical_blockers.map((row) => `${row.target.title} : ${row.description}`)} />
        </Section>
        <Section title={t("section.attention")} count={report.attention.length}>
          <Lines
            items={report.attention.map((row) => (
              <span key={row.member.id} className="flex flex-wrap items-center gap-2">
                {row.member.first_name} {row.member.last_name}
                <MemberHealthBadge status={row.status} />
              </span>
            ))}
          />
        </Section>
        <Section title={t("section.priorities")} count={report.priorities.length}>
          <Lines items={report.priorities.map((row) => `${row.title} · ${day(row.deadline)}`)} />
        </Section>
        <Section title={t("section.risks")} count={report.risks.length + report.workload.length}>
          <Lines items={[...report.risks, ...report.workload].map((row) => text(row))} />
        </Section>
      </div>
    </div>
  );
}

function MonthlyPreview({ report }: { report: MonthlyReport }) {
  const t = useTranslations("Team");
  const format = useFormatter();
  const period = usePeriod();
  const number = (value: number | null) =>
    value === null ? "—" : format.number(value, { maximumFractionDigits: 1, numberingSystem: "latn" });
  const columns: Column<MonthlyReport["members"][number]>[] = [
    {
      key: "member",
      header: t("member"),
      className: "font-semibold text-ink",
      cell: (row) => (
        <bdi>
          {row.member.first_name} {row.member.last_name}
        </bdi>
      ),
    },
    { key: "validated", header: t("column.validated"), numeric: true, cell: (row) => row.validated },
    {
      key: "presence",
      header: t("column.presence"),
      numeric: true,
      cell: (row) => (row.presence === null ? "—" : <span dir="ltr">{`${number(row.presence)} %`}</span>),
    },
    { key: "open", header: t("column.in_progress"), numeric: true, cell: (row) => row.open_deliverables },
    { key: "status", header: t("column.status"), cell: (row) => <MemberHealthBadge status={row.status} /> },
  ];
  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-x-4 gap-y-2">
        <h2 className="heading text-2xl leading-tight font-bold text-navy">{report.title}</h2>
        <span className="text-sm text-muted">{period(report.start, report.end)}</span>
      </div>
      <Card flush title={t("section.members")}>
        <DataTable
          label={t("section.members")}
          columns={columns}
          rows={report.members}
          rowKey={(row) => row.member.id}
          className="rounded-none border-0 shadow-none"
        />
      </Card>
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Section title={t("section.departments")} count={report.departments.length}>
          <Lines
            items={report.departments.map((row) =>
              t("departmentLine", {
                name: row.unit.name,
                validated: String(row.validated),
                overdue: String(row.overdue),
              }),
            )}
          />
        </Section>
        <Section title={t("section.trends")} count={report.trends.length}>
          <Lines
            items={report.trends.map((row) =>
              t("trendLine", {
                week: format.dateTime(new Date(row.start), { day: "numeric", month: "short", numberingSystem: "latn" }),
                attendance: row.attendance_rate === null ? "—" : `${number(row.attendance_rate)} %`,
                validated: String(row.validated),
                created: String(row.created),
              }),
            )}
          />
        </Section>
        <Section title={t("section.majorBlockers")} count={report.major_blockers.length}>
          <Lines items={report.major_blockers.map((row) => `${row.target.title} : ${row.description}`)} />
        </Section>
        <Section title={t("section.projects")} count={report.projects.length}>
          <Lines
            items={report.projects.map(
              (row) => `${row.project.name} · ${row.validated}/${row.deliverables} (${number(row.progress)} %)`,
            )}
          />
        </Section>
      </div>
    </div>
  );
}
