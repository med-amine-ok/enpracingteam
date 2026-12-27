"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Archive,
  ArchiveRestore,
  CalendarPlus,
  MapPin,
  Pencil,
  QrCode,
  ShieldCheck,
  ShieldOff,
  Wrench,
} from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useMemo, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { useMe } from "@/features/auth/use-me";
import { fromLocalInput } from "@/features/meetings/meeting-parts";
import { useMembers } from "@/features/members/use-members";
import { Fact } from "@/features/workflow/summary-card";
import { Link } from "@/i18n/navigation";
import { clubToday } from "@/lib/dates";
import { errorText } from "@/lib/error-text";
import {
  SETTABLE_STATUSES,
  certify,
  recordMaintenance,
  requestLoan,
  reserve,
  restoreEquipment,
  retireEquipment,
  revokeCertification,
  type EquipmentDetail,
  type SettableStatus,
} from "./api";
import { EquipmentForm } from "./equipment-form";
import { HistoryCard } from "./equipment-history";
import { LoanCard, ReservationRow } from "./loan-card";
import { refreshWorkshop, useEquipment, workshopKeys } from "./queries";
import { CategoryIcon, EquipmentRules, EquipmentStatusBadge, personName, useDay } from "./workshop-parts";

/** An item of the workshop: book it, borrow it; its managers change it, certify the members, record its care. */
export function EquipmentView() {
  const t = useTranslations("Workshop");
  const tErrors = useTranslations("Errors");
  const { id } = useParams<{ id: string }>();
  const equipment = useEquipment(Number(id));
  const queryClient = useQueryClient();
  const [open, setOpen] = useState<"edit" | "retire" | null>(null);
  const onSaved = (saved: EquipmentDetail) => {
    queryClient.setQueryData(workshopKeys.detail(saved.id), saved);
    setOpen(null);
  };

  if (equipment.isError) {
    return (
      <PageShell>
        <BackLink href="/workshop">{t("title")}</BackLink>
        <Alert tone="error">{errorText(equipment.error, tErrors)}</Alert>
      </PageShell>
    );
  }
  if (!equipment.data) {
    return (
      <PageShell>
        <BackLink href="/workshop">{t("title")}</BackLink>
        <Card>
          <LinesPlaceholder lines={5} />
        </Card>
      </PageShell>
    );
  }
  const data = equipment.data;
  // Retired: nothing to ask of it any more, only what it was and what happened to it.
  const retired = data.status === "retired";
  const certifications = data.requires_certification || data.certifications.length > 0 || data.permissions.certify;
  // Nothing to lend nor to certify: the maintenance takes the second column.
  const beside = data.loanable || data.loans.length > 0 || certifications;
  return (
    <PageShell>
      <BackLink href="/workshop">{t("title")}</BackLink>
      <PageHeader
        eyebrow={t(`category.${data.category}`)}
        title={<bdi className="block break-words rtl:text-right">{data.name}</bdi>}
      >
        {data.permissions.manage && !retired && !open ? (
          <div className="flex flex-wrap gap-2">
            <Link href={`/workshop/labels?ids=${data.id}`} className={buttonClassName("secondary", "md")}>
              <QrCode className="size-4" aria-hidden="true" />
              {t("labels.one")}
            </Link>
            <Button variant="secondary" onClick={() => setOpen("edit")}>
              <Pencil className="size-4" aria-hidden="true" />
              {t("edit")}
            </Button>
            <Button variant="ghost" onClick={() => setOpen("retire")}>
              <Archive className="size-4" aria-hidden="true" />
              {t("retire")}
            </Button>
          </div>
        ) : null}
      </PageHeader>
      {retired ? <RetiredNote equipment={data} onRestored={onSaved} /> : null}
      {open === "retire" ? <RetireCard equipment={data} onRetired={onSaved} onCancel={() => setOpen(null)} /> : null}
      {open === "edit" ? (
        <Card title={t("editTitle")}>
          <EquipmentForm equipment={data} onSaved={onSaved} onCancel={() => setOpen(null)} />
        </Card>
      ) : (
        <EquipmentSummary equipment={data} />
      )}
      {retired ? (
        <MaintenanceCard equipment={data} />
      ) : (
        <>
          <div className="grid items-start gap-5 lg:grid-cols-2">
            <div className="min-w-0 space-y-5">
              <ReserveCard equipment={data} />
              <SlotsCard equipment={data} />
            </div>
            <div className="min-w-0 space-y-5">
              {data.loanable ? <BorrowCard equipment={data} /> : null}
              {data.loans.length > 0 ? (
                <Card flush title={t("loansTitle")}>
                  <ul className="divide-y divide-line">
                    {data.loans.map((loan) => (
                      <LoanCard key={loan.id} loan={loan} />
                    ))}
                  </ul>
                </Card>
              ) : null}
              {certifications ? <CertificationsCard equipment={data} /> : null}
              {beside ? null : <MaintenanceCard equipment={data} />}
            </div>
          </div>
          {beside ? <MaintenanceCard equipment={data} /> : null}
        </>
      )}
      <HistoryCard id={data.id} />
    </PageShell>
  );
}

/** Said on top of its page, whoever scans its label; the club admins may bring it back. */
function RetiredNote({
  equipment,
  onRestored,
}: {
  equipment: EquipmentDetail;
  onRestored: (equipment: EquipmentDetail) => void;
}) {
  const t = useTranslations("Workshop");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const restore = useMutation({
    mutationFn: () => restoreEquipment(equipment.id),
    onSuccess: async (saved) => {
      onRestored(saved);
      await refreshWorkshop(queryClient);
    },
  });
  return (
    <div className="space-y-3">
      <Alert tone="info">{t("retiredNote")}</Alert>
      {restore.isError ? <Alert tone="error">{errorText(restore.error, tErrors)}</Alert> : null}
      {equipment.permissions.restore ? (
        <Button variant="secondary" loading={restore.isPending} onClick={() => restore.mutate()}>
          <ArchiveRestore className="size-4" aria-hidden="true" />
          {t("restore")}
        </Button>
      ) : null}
    </div>
  );
}

/** Instead of deleting it: it leaves the lists, its page and its history stay. */
function RetireCard({
  equipment,
  onRetired,
  onCancel,
}: {
  equipment: EquipmentDetail;
  onRetired: (equipment: EquipmentDetail) => void;
  onCancel: () => void;
}) {
  const t = useTranslations("Workshop");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [reason, setReason] = useState("");
  const retire = useMutation({
    mutationFn: () => retireEquipment(equipment.id, reason.trim()),
    onSuccess: async (saved) => {
      onRetired(saved);
      await refreshWorkshop(queryClient);
    },
  });
  return (
    <Card title={t("retireTitle")} description={t("retireIntro")}>
      <form
        className="space-y-4"
        onSubmit={(event: FormEvent) => {
          event.preventDefault();
          if (reason.trim()) {
            retire.mutate();
          }
        }}
      >
        {retire.isError ? <Alert tone="error">{errorText(retire.error, tErrors)}</Alert> : null}
        <TextArea
          label={t("retireReason")}
          hint={t("retireReasonHint")}
          rows={2}
          dir="auto"
          required
          maxLength={500}
          value={reason}
          onChange={(event) => setReason(event.target.value)}
        />
        <div className="flex flex-wrap gap-2">
          <Button type="submit" loading={retire.isPending} disabled={!reason.trim()}>
            {t("retireConfirm")}
          </Button>
          <Button variant="secondary" onClick={onCancel}>
            {t("cancel")}
          </Button>
        </div>
      </form>
    </Card>
  );
}

/** Its state, what it asks for, where it is and who has it. */
function EquipmentSummary({ equipment }: { equipment: EquipmentDetail }) {
  const t = useTranslations("Workshop");
  const day = useDay();
  return (
    <section className="divide-y divide-line rounded-lg border border-line bg-surface shadow-card">
      <div className="flex items-center gap-3 px-4 py-4 sm:px-5">
        <CategoryIcon category={equipment.category} />
        <span className="flex min-w-0 flex-wrap items-center gap-1.5">
          <EquipmentStatusBadge status={equipment.status} />
          <EquipmentRules item={equipment} />
        </span>
      </div>
      {equipment.lent_to && equipment.lent_until ? (
        <div className="px-4 py-4 sm:px-5">
          <Alert tone="info">
            {t("lentTo", { name: personName(equipment.lent_to), date: day(equipment.lent_until) })}
          </Alert>
        </div>
      ) : null}
      <dl className="grid grid-cols-2 gap-x-6 gap-y-4 px-4 py-4 sm:grid-cols-3 sm:px-5">
        <Fact label={t("codeLabel")}>
          <bdi dir="ltr" className="font-semibold">
            {equipment.code}
          </bdi>
        </Fact>
        {equipment.location ? (
          <Fact label={t("locationLabel")}>
            <span className="flex items-start gap-1.5">
              <MapPin className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden="true" />
              <bdi className="min-w-0 break-words rtl:text-right">{equipment.location}</bdi>
            </span>
          </Fact>
        ) : null}
        {equipment.reference ? (
          <Fact label={t("referenceLabel")}>
            <bdi dir="ltr">{equipment.reference}</bdi>
          </Fact>
        ) : null}
        {equipment.serial_number ? (
          <Fact label={t("serialLabel")}>
            <bdi dir="ltr" className="break-all">
              {equipment.serial_number}
            </bdi>
          </Fact>
        ) : null}
        {equipment.condition ? (
          <Fact label={t("itemConditionLabel")}>{t(`itemCondition.${equipment.condition}`)}</Fact>
        ) : null}
        {equipment.last_maintenance_at ? (
          <Fact label={t("lastMaintenanceLabel")}>{day(equipment.last_maintenance_at)}</Fact>
        ) : null}
        {equipment.sponsor ? (
          <Fact label={t("givenByLabel")}>
            <Link
              href={`/finance/sponsors/${equipment.sponsor.id}`}
              className="underline-offset-2 hover:text-racing hover:underline"
            >
              <bdi>{equipment.sponsor.name}</bdi>
            </Link>
          </Fact>
        ) : null}
      </dl>
      {equipment.description ? (
        <p dir="auto" className="px-4 py-4 text-sm whitespace-pre-line text-ink sm:px-5 rtl:text-right">
          {equipment.description}
        </p>
      ) : null}
    </section>
  );
}

function ReserveCard({ equipment }: { equipment: EquipmentDetail }) {
  const t = useTranslations("Workshop");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [from, setFrom] = useState("");
  const [to, setTo] = useState("");
  const [purpose, setPurpose] = useState("");
  const book = useMutation({
    mutationFn: () => reserve(equipment.id, fromLocalInput(from), fromLocalInput(to), purpose.trim()),
    onSuccess: async () => {
      setFrom("");
      setTo("");
      setPurpose("");
      await refreshWorkshop(queryClient);
    },
  });
  const unusable = equipment.status === "maintenance" || equipment.status === "out_of_service";

  return (
    <Card title={t("reserveTitle")} description={t("reserveIntro")}>
      {!equipment.permissions.reserve ? (
        <Alert tone="info">{unusable ? t("unavailable") : t("needsCertification")}</Alert>
      ) : (
        <form
          className="space-y-4"
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            if (from && to) {
              book.mutate();
            }
          }}
        >
          {book.isError ? <Alert tone="error">{errorText(book.error, tErrors)}</Alert> : null}
          <div className="grid gap-4 sm:grid-cols-2">
            <TextField
              label={t("fromLabel")}
              type="datetime-local"
              required
              value={from}
              onChange={(event) => setFrom(event.target.value)}
            />
            <TextField
              label={t("toLabel")}
              type="datetime-local"
              required
              value={to}
              onChange={(event) => setTo(event.target.value)}
            />
          </div>
          <TextField
            label={t("purposeLabel")}
            maxLength={255}
            value={purpose}
            onChange={(event) => setPurpose(event.target.value)}
          />
          <Button type="submit" loading={book.isPending} disabled={!from || !to}>
            <CalendarPlus className="size-4" aria-hidden="true" />
            {t("reserve")}
          </Button>
        </form>
      )}
    </Card>
  );
}

function SlotsCard({ equipment }: { equipment: EquipmentDetail }) {
  const t = useTranslations("Workshop");
  const me = useMe();
  return (
    <Card flush title={t("slotsTitle")}>
      {equipment.reservations.length === 0 ? (
        <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("noUpcoming")}</p>
      ) : (
        <ul className="divide-y divide-line">
          {equipment.reservations.map((reservation) => (
            <ReservationRow
              key={reservation.id}
              reservation={reservation}
              mine={reservation.reserved_by.id === me.data?.id}
            />
          ))}
        </ul>
      )}
    </Card>
  );
}

function BorrowCard({ equipment }: { equipment: EquipmentDetail }) {
  const t = useTranslations("Workshop");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [reason, setReason] = useState("");
  const [due, setDue] = useState("");
  const ask = useMutation({
    mutationFn: () => requestLoan(equipment.id, reason.trim(), due),
    onSuccess: async () => {
      setReason("");
      setDue("");
      await refreshWorkshop(queryClient);
    },
  });
  const usable =
    equipment.status !== "maintenance" &&
    equipment.status !== "out_of_service" &&
    (!equipment.requires_certification || equipment.certified);

  return (
    <Card title={t("borrowTitle")} description={t("borrowIntro")}>
      {!equipment.permissions.borrow ? (
        <Alert tone="info">
          {!usable
            ? equipment.status === "maintenance" || equipment.status === "out_of_service"
              ? t("unavailable")
              : t("needsCertification")
            : t("alreadyAsked")}
        </Alert>
      ) : (
        <form
          className="space-y-4"
          onSubmit={(event: FormEvent) => {
            event.preventDefault();
            if (reason.trim() && due) {
              ask.mutate();
            }
          }}
        >
          {ask.isError ? <Alert tone="error">{errorText(ask.error, tErrors)}</Alert> : null}
          <TextArea
            label={t("reasonLabel")}
            rows={2}
            dir="auto"
            required
            value={reason}
            onChange={(event) => setReason(event.target.value)}
          />
          <TextField
            label={t("dueLabel")}
            type="date"
            required
            min={clubToday(new Date())}
            value={due}
            onChange={(event) => setDue(event.target.value)}
          />
          <Button type="submit" loading={ask.isPending} disabled={!reason.trim() || !due}>
            {t("askLoan")}
          </Button>
        </form>
      )}
    </Card>
  );
}

function CertificationsCard({ equipment }: { equipment: EquipmentDetail }) {
  const t = useTranslations("Workshop");
  const tErrors = useTranslations("Errors");
  const day = useDay();
  const queryClient = useQueryClient();
  const members = useMembers();
  const [member, setMember] = useState("");
  const [note, setNote] = useState("");
  const certified = useMemo(
    () => new Set(equipment.certifications.map((row) => row.member.id)),
    [equipment.certifications],
  );
  const people = useMemo(
    () =>
      (members.data ?? [])
        .filter((person) => person.status !== "alumni" && !certified.has(person.id))
        .sort((a, b) => personName(a).localeCompare(personName(b))),
    [members.data, certified],
  );
  const onDone = async () => {
    setMember("");
    setNote("");
    await refreshWorkshop(queryClient);
  };
  const grant = useMutation({
    mutationFn: () => certify(equipment.id, Number(member), note.trim()),
    onSuccess: onDone,
  });
  const revoke = useMutation({
    mutationFn: (certification: number) => revokeCertification(equipment.id, certification),
    onSuccess: onDone,
  });
  const error = grant.error ?? revoke.error;

  return (
    <Card flush title={t("certificationsTitle")}>
      <div className="divide-y divide-line">
        {error ? (
          <div className="p-4 sm:p-5">
            <Alert tone="error">{errorText(error, tErrors)}</Alert>
          </div>
        ) : null}
        {equipment.certifications.length === 0 ? (
          <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("noCertifications")}</p>
        ) : (
          <ul className="divide-y divide-line">
            {equipment.certifications.map((row) => (
              <li key={row.id} className="flex flex-wrap items-center justify-between gap-2 px-4 py-3 sm:px-5">
                <span className="min-w-0">
                  <span className="block text-sm font-medium text-ink">{personName(row.member)}</span>
                  <span className="block text-xs text-muted">
                    {t("certifiedBy", {
                      name: row.granted_by ? personName(row.granted_by) : "—",
                      date: day(row.granted_at),
                    })}
                    {row.note ? ` · ${row.note}` : ""}
                  </span>
                </span>
                {equipment.permissions.certify ? (
                  <Button
                    size="sm"
                    variant="ghost"
                    aria-label={t("revokeOf", { name: personName(row.member) })}
                    onClick={() => revoke.mutate(row.id)}
                    loading={revoke.isPending && revoke.variables === row.id}
                  >
                    <ShieldOff className="size-4" aria-hidden="true" />
                    {t("revoke")}
                  </Button>
                ) : null}
              </li>
            ))}
          </ul>
        )}
        {equipment.permissions.certify ? (
          <form
            className="space-y-4 bg-canvas p-4 sm:p-5"
            onSubmit={(event: FormEvent) => {
              event.preventDefault();
              if (member) {
                grant.mutate();
              }
            }}
          >
            <SelectField label={t("certifyMember")} value={member} onChange={(event) => setMember(event.target.value)}>
              <option value="">{t("chooseMember")}</option>
              {people.map((person) => (
                <option key={person.id} value={person.id}>
                  {personName(person)}
                </option>
              ))}
            </SelectField>
            <TextField label={t("certifyNote")} value={note} onChange={(event) => setNote(event.target.value)} />
            <Button type="submit" size="sm" disabled={!member} loading={grant.isPending}>
              <ShieldCheck className="size-4" aria-hidden="true" />
              {t("certify")}
            </Button>
          </form>
        ) : null}
      </div>
    </Card>
  );
}

function MaintenanceCard({ equipment }: { equipment: EquipmentDetail }) {
  const t = useTranslations("Workshop");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const day = useDay();
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const [date, setDate] = useState("");
  const [work, setWork] = useState("");
  const [cost, setCost] = useState("");
  const [status, setStatus] = useState<SettableStatus | "">("");
  const save = useMutation({
    mutationFn: () =>
      recordMaintenance(equipment.id, {
        ...(date ? { performed_at: fromLocalInput(`${date}T12:00`) } : {}),
        description: work.trim(),
        cost: cost ? cost : null,
        ...(status ? { status } : {}),
      }),
    onSuccess: async (saved) => {
      queryClient.setQueryData(workshopKeys.detail(equipment.id), saved);
      setOpen(false);
      setDate("");
      setWork("");
      setCost("");
      setStatus("");
      await refreshWorkshop(queryClient);
    },
  });

  return (
    <Card
      flush
      title={t("maintenanceTitle")}
      action={
        equipment.permissions.manage && equipment.status !== "retired" && !open ? (
          <Button size="sm" variant="secondary" onClick={() => setOpen(true)}>
            <Wrench className="size-4" aria-hidden="true" />
            {t("recordMaintenance")}
          </Button>
        ) : null
      }
    >
      <div className="divide-y divide-line">
        {open ? (
          <form
            className="space-y-4 bg-canvas p-4 sm:p-5"
            onSubmit={(event: FormEvent) => {
              event.preventDefault();
              if (work.trim()) {
                save.mutate();
              }
            }}
          >
            {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
            <div className="grid gap-3 sm:grid-cols-3">
              <TextField
                label={t("maintenanceDate")}
                type="date"
                max={clubToday(new Date())}
                value={date}
                onChange={(event) => setDate(event.target.value)}
              />
              <TextField
                label={t("maintenanceCost")}
                type="number"
                min={0}
                step="0.01"
                value={cost}
                onChange={(event) => setCost(event.target.value)}
              />
              {equipment.status !== "borrowed" ? (
                <SelectField
                  label={t("statusAfter")}
                  value={status}
                  onChange={(event) => setStatus(event.target.value as SettableStatus | "")}
                >
                  <option value="">{t("keepStatus")}</option>
                  {SETTABLE_STATUSES.map((value) => (
                    <option key={value} value={value}>
                      {t(`status.${value}`)}
                    </option>
                  ))}
                </SelectField>
              ) : null}
            </div>
            <TextArea
              label={t("maintenanceWork")}
              rows={2}
              dir="auto"
              required
              value={work}
              onChange={(event) => setWork(event.target.value)}
            />
            <div className="flex flex-wrap gap-2">
              <Button type="submit" size="sm" disabled={!work.trim()} loading={save.isPending}>
                {t("saveMaintenance")}
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setOpen(false)}>
                {t("cancel")}
              </Button>
            </div>
          </form>
        ) : null}
        {equipment.maintenance.length === 0 ? (
          <p className="px-4 py-4 text-sm text-muted sm:px-5">{t("noMaintenance")}</p>
        ) : (
          <ul className="divide-y divide-line">
            {equipment.maintenance.map((row) => (
              <li key={row.id} className="space-y-1 px-4 py-3 sm:px-5">
                <p dir="auto" className="text-sm whitespace-pre-line text-ink rtl:text-right">
                  {row.description}
                </p>
                <p className="text-xs text-muted">
                  {t("maintenanceBy", { name: personName(row.performed_by), date: day(row.performed_at) })}
                  {row.cost != null
                    ? ` · ${t("cost", {
                        amount: format.number(Number(row.cost), { maximumFractionDigits: 2, numberingSystem: "latn" }),
                      })}`
                    : ""}
                </p>
              </li>
            ))}
          </ul>
        )}
      </div>
    </Card>
  );
}
