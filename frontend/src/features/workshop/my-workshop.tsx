"use client";

import { useTranslations } from "next-intl";
import { Alert } from "@/components/ui/alert";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { errorText } from "@/lib/error-text";
import { LoanCard, ReservationRow } from "./loan-card";
import { useLoans, useMyReservations, useWorkshopRights } from "./queries";
import { WorkshopTabs } from "./workshop-parts";

/** The viewer's coming slots and loans. */
export function MyWorkshop() {
  const t = useTranslations("Workshop");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const reservations = useMyReservations("upcoming");
  const loans = useLoans({ mine: true });

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("mineTitle")} description={t("mineIntro")} />
      <WorkshopTabs current="mine" />
      <div className="grid items-start gap-5 lg:grid-cols-2">
        <Card flush title={t("upcomingTitle")}>
          {reservations.isError ? (
            <div className="p-4 sm:p-5">
              <Alert tone="error">{errorText(reservations.error, tErrors)}</Alert>
            </div>
          ) : !reservations.data ? (
            <div className="p-4 sm:p-5">
              <LinesPlaceholder lines={3} />
            </div>
          ) : reservations.data.length === 0 ? (
            <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("noUpcoming")}</p>
          ) : (
            <ul className="divide-y divide-line">
              {reservations.data.map((reservation) => (
                <ReservationRow key={reservation.id} reservation={reservation} showEquipment mine />
              ))}
            </ul>
          )}
        </Card>
        <Card flush title={t("myLoansTitle")}>
          {loans.isError ? (
            <div className="p-4 sm:p-5">
              <Alert tone="error">{errorText(loans.error, tErrors)}</Alert>
            </div>
          ) : !loans.data ? (
            <div className="p-4 sm:p-5">
              <LinesPlaceholder lines={3} />
            </div>
          ) : loans.data.length === 0 ? (
            <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("noLoans")}</p>
          ) : (
            <ul className="divide-y divide-line">
              {loans.data.map((loan) => (
                <LoanCard key={loan.id} loan={loan} showEquipment />
              ))}
            </ul>
          )}
        </Card>
      </div>
    </PageShell>
  );
}

/** The managers' desk: the requests to decide, then what is out (the late ones first). */
export function LoansToHandle() {
  const t = useTranslations("Workshop");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const rights = useWorkshopRights();
  const manage = rights.data?.manage ?? false;
  const requested = useLoans({ status: "requested" }, manage);
  const out = useLoans({ status: "out" }, manage);
  const outSorted = out.data ? [...out.data].sort((a, b) => Number(b.overdue) - Number(a.overdue)) : undefined;

  const list = (query: { isError: boolean; error: unknown }, rows: typeof outSorted, empty: string) =>
    query.isError ? (
      <div className="p-4 sm:p-5">
        <Alert tone="error">{errorText(query.error, tErrors)}</Alert>
      </div>
    ) : !rows ? (
      <div className="p-4 sm:p-5">
        <LinesPlaceholder lines={3} />
      </div>
    ) : rows.length === 0 ? (
      <p className="px-4 py-4 text-sm text-muted sm:px-5">{empty}</p>
    ) : (
      <ul className="divide-y divide-line">
        {rows.map((loan) => (
          <LoanCard key={loan.id} loan={loan} showEquipment />
        ))}
      </ul>
    );

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.logistics")} title={t("loansTab")} description={t("loansIntro")} />
      <WorkshopTabs current="loans" />
      {rights.data && !manage ? (
        <Alert tone="info">{t("managersOnly")}</Alert>
      ) : (
        <div className="grid items-start gap-5 lg:grid-cols-2">
          <Card flush title={t("requestedTitle")}>
            {list(requested, requested.data, t("noRequested"))}
          </Card>
          <Card flush title={t("outTitle")}>
            {list(out, outSorted, t("noOut"))}
          </Card>
        </div>
      )}
    </PageShell>
  );
}
