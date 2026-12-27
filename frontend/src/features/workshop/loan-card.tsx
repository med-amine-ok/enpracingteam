"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { BellRing, Check, PackageCheck, Undo2, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { DateTile } from "@/components/ui/date-tile";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import {
  approveLoan,
  askLoanReturn,
  cancelLoan,
  cancelReservation,
  refuseLoan,
  returnLoan,
  type Loan,
  type Reservation,
  type ReturnCondition,
} from "./api";
import { refreshWorkshop } from "./queries";
import { LoanStatusBadge, personName, useDay, useSlot } from "./workshop-parts";

/**
 * A loan: who, until when, why; and what the viewer may do with it: hand it out or refuse it (a manager),
 * ask for its return and record it (a manager), withdraw the request (its borrower).
 */
export function LoanCard({ loan, showEquipment = false }: { loan: Loan; showEquipment?: boolean }) {
  const t = useTranslations("Workshop");
  const tErrors = useTranslations("Errors");
  const day = useDay();
  const queryClient = useQueryClient();
  const [form, setForm] = useState<"refuse" | "ask" | "return" | null>(null);
  const [note, setNote] = useState("");
  const [condition, setCondition] = useState<ReturnCondition>("good");
  const change = useMutation({
    mutationFn: (action: "approve" | "refuse" | "ask" | "return" | "cancel") => {
      if (action === "approve") {
        return approveLoan(loan.id);
      }
      if (action === "refuse") {
        return refuseLoan(loan.id, note.trim());
      }
      if (action === "ask") {
        return askLoanReturn(loan.id, note.trim());
      }
      if (action === "return") {
        return returnLoan(loan.id, condition, note.trim());
      }
      return cancelLoan(loan.id);
    },
    onSuccess: async () => {
      setForm(null);
      setNote("");
      await refreshWorkshop(queryClient);
    },
  });
  const { permissions } = loan;
  const labels = {
    refuse: { note: t("refuseReason"), confirm: t("refuseConfirm") },
    ask: { note: t("askReturnMessage"), confirm: t("askReturnConfirm") },
    return: { note: t("returnNoteLabel"), confirm: t("receiveConfirm") },
  };

  return (
    <li className="flex items-start gap-3 px-4 py-4 sm:gap-4 sm:px-5">
      <DateTile date={loan.due_date} tone={loan.overdue ? "late" : "plain"} />
      <div className="min-w-0 flex-1 space-y-2">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
          {showEquipment ? (
            <Link
              href={`/workshop/${loan.equipment.id}`}
              className="min-w-0 text-sm font-semibold break-words text-navy hover:text-racing"
            >
              <bdi>{loan.equipment.name}</bdi>
            </Link>
          ) : null}
          <LoanStatusBadge status={loan.status} />
          {loan.overdue ? <Badge tone="danger">{t("overdue")}</Badge> : null}
        </div>
        <p className="text-sm text-ink">
          {t("loanLine", { name: personName(loan.borrower), date: day(loan.due_date) })}
        </p>
        <p dir="auto" className="text-sm whitespace-pre-line text-muted rtl:text-right">
          {loan.reason}
        </p>
        {loan.decision_note ? <Alert tone="warning">{t("decisionNote", { note: loan.decision_note })}</Alert> : null}
        {loan.status === "out" && loan.return_asked_at ? (
          <p className="flex items-center gap-1.5 text-xs text-muted">
            <BellRing className="size-3.5 shrink-0" aria-hidden="true" />
            {t("returnAsked", { date: day(loan.return_asked_at) })}
          </p>
        ) : null}
        {loan.returned_at ? (
          <p className="text-xs text-muted">
            {t("returnedOn", { date: day(loan.returned_at) })}
            {loan.return_condition ? ` · ${t(`condition.${loan.return_condition}`)}` : ""}
            {loan.return_note ? ` · ${loan.return_note}` : ""}
          </p>
        ) : null}
        {change.isError ? <Alert tone="error">{errorText(change.error, tErrors)}</Alert> : null}
        {form === null ? (
          <div className="flex flex-wrap gap-2 pt-1 empty:hidden">
            {permissions.decide ? (
              <>
                <Button size="sm" onClick={() => change.mutate("approve")} loading={change.isPending}>
                  <Check className="size-4" aria-hidden="true" />
                  {t("approve")}
                </Button>
                <Button size="sm" variant="secondary" onClick={() => setForm("refuse")}>
                  <X className="size-4" aria-hidden="true" />
                  {t("refuse")}
                </Button>
              </>
            ) : null}
            {permissions.receive ? (
              <Button size="sm" variant="secondary" onClick={() => setForm("return")}>
                <PackageCheck className="size-4" aria-hidden="true" />
                {t("receive")}
              </Button>
            ) : null}
            {permissions.ask_return ? (
              <Button size="sm" variant="secondary" onClick={() => setForm("ask")}>
                <BellRing className="size-4" aria-hidden="true" />
                {t("askReturn")}
              </Button>
            ) : null}
            {permissions.cancel ? (
              <Button size="sm" variant="secondary" onClick={() => change.mutate("cancel")} loading={change.isPending}>
                <Undo2 className="size-4" aria-hidden="true" />
                {t("withdraw")}
              </Button>
            ) : null}
          </div>
        ) : (
          <form
            className="space-y-3 rounded-md border border-line bg-canvas p-4"
            onSubmit={(event: FormEvent) => {
              event.preventDefault();
              change.mutate(form);
            }}
          >
            {form === "return" ? (
              <SelectField
                label={t("conditionLabel")}
                value={condition}
                onChange={(event) => setCondition(event.target.value as ReturnCondition)}
              >
                <option value="good">{t("condition.good")}</option>
                <option value="damaged">{t("condition.damaged")}</option>
              </SelectField>
            ) : null}
            <TextArea
              label={labels[form].note}
              hint={form === "ask" ? t("askReturnHint", { name: personName(loan.borrower) }) : undefined}
              maxLength={form === "ask" ? 300 : undefined}
              rows={2}
              dir="auto"
              value={note}
              onChange={(event) => setNote(event.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              <Button type="submit" size="sm" disabled={form === "refuse" && !note.trim()} loading={change.isPending}>
                {labels[form].confirm}
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setForm(null)}>
                {t("cancel")}
              </Button>
            </div>
          </form>
        )}
      </div>
    </li>
  );
}

/** A booked slot; its author or a manager cancels it (a manager says why: the member is told). */
export function ReservationRow({
  reservation,
  showEquipment = false,
  mine = false,
}: {
  reservation: Reservation;
  showEquipment?: boolean;
  /** The viewer's own slot: cancelled at once, without a reason. */
  mine?: boolean;
}) {
  const t = useTranslations("Workshop");
  const tErrors = useTranslations("Errors");
  const slot = useSlot();
  const queryClient = useQueryClient();
  const [asking, setAsking] = useState(false);
  const [reason, setReason] = useState("");
  const when = slot(reservation.reserved_from, reservation.reserved_to);
  const cancel = useMutation({
    mutationFn: () => cancelReservation(reservation.id, reason.trim()),
    onSuccess: async () => {
      setAsking(false);
      await refreshWorkshop(queryClient);
    },
  });

  return (
    <li className="flex items-start gap-3 px-4 py-4 sm:gap-4 sm:px-5">
      <DateTile date={reservation.reserved_from} />
      <div className="min-w-0 flex-1 space-y-2">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <div className="min-w-0 flex-1 basis-48 space-y-0.5">
            {showEquipment ? (
              <Link
                href={`/workshop/${reservation.equipment.id}`}
                className="text-sm font-semibold break-words text-navy hover:text-racing"
              >
                <bdi>{reservation.equipment.name}</bdi>
              </Link>
            ) : null}
            <p className="text-sm font-medium text-ink">{when}</p>
            <p className="text-xs text-muted">
              {t("bookedBy", { name: personName(reservation.reserved_by) })}
              {reservation.purpose ? (
                <>
                  {" · "}
                  <bdi>{reservation.purpose}</bdi>
                </>
              ) : null}
            </p>
          </div>
          {reservation.permissions.cancel && !asking ? (
            <Button
              size="sm"
              variant="ghost"
              className="max-sm:-ms-3"
              aria-label={t("cancelSlotOf", { slot: when })}
              loading={cancel.isPending}
              onClick={() => (mine ? cancel.mutate() : setAsking(true))}
            >
              <X className="size-4" aria-hidden="true" />
              {t("cancelSlot")}
            </Button>
          ) : null}
        </div>
        {cancel.isError ? <Alert tone="error">{errorText(cancel.error, tErrors)}</Alert> : null}
        {asking ? (
          <form
            className="space-y-3 rounded-md border border-line bg-canvas p-4"
            onSubmit={(event: FormEvent) => {
              event.preventDefault();
              cancel.mutate();
            }}
          >
            <TextArea
              label={t("cancelReason")}
              rows={2}
              dir="auto"
              value={reason}
              onChange={(event) => setReason(event.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              <Button type="submit" size="sm" loading={cancel.isPending}>
                {t("confirmCancel")}
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setAsking(false)}>
                {t("cancel")}
              </Button>
            </div>
          </form>
        ) : null}
      </div>
    </li>
  );
}
