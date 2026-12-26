"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Lightbulb, Pencil, Search, Trash2 } from "lucide-react";
import { useFormatter, useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useDeferredValue, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { FilterBar } from "@/components/ui/filter-bar";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { SelectField } from "@/components/ui/select-field";
import { TextArea } from "@/components/ui/text-area";
import { TextField } from "@/components/ui/text-field";
import { UnitMark } from "@/components/ui/unit-mark";
import { useOrgUnits, useUnitLivery } from "@/features/members/use-members";
import { Link, useRouter } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { CATEGORIES, createLesson, deleteLesson, updateLesson, type KnowledgeCategory, type Lesson } from "./api";
import { KnowledgeTabs } from "./document-parts";
import { documentKeys, refreshDocuments, useLesson, useLessons } from "./queries";

/** The texts of a lesson learned, in the order of Team Manager – ERP Requirements §10. */
const TEXTS = ["problem", "context", "root_cause", "solution", "result", "next_time"] as const;
type Text = (typeof TEXTS)[number];

/** The lessons learned: what a problem taught the team, so that it is not repeated. */
export function LessonsPage() {
  const t = useTranslations("Documents");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const liveryOf = useUnitLivery();
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState<KnowledgeCategory | "">("");
  const words = useDeferredValue(query.trim());
  const lessons = useLessons({ ...(words ? { q: words } : {}), ...(category ? { category } : {}) });

  return (
    <PageShell>
      <PageHeader eyebrow={tShell("groups.execution")} title={t("title")} description={t("intro")}>
        <Link href="/documents/lessons/new" className={buttonClassName()}>
          <Lightbulb className="size-4" aria-hidden="true" />
          {t("newLesson")}
        </Link>
      </PageHeader>
      <KnowledgeTabs current="lessons" />
      <FilterBar
        label={t("filtersLabel")}
        active={category ? 1 : 0}
        search={
          <TextField
            label={t("search")}
            type="search"
            icon={<Search />}
            value={query}
            onChange={(event) => setQuery(event.target.value)}
          />
        }
      >
        <div className="md:w-56">
          <SelectField
            label={t("categoryLabel")}
            value={category}
            onChange={(event) => setCategory(event.target.value as KnowledgeCategory | "")}
          >
            <option value="">{t("allCategories")}</option>
            {CATEGORIES.map((value) => (
              <option key={value} value={value}>
                {t(`category.${value}`)}
              </option>
            ))}
          </SelectField>
        </div>
      </FilterBar>
      {lessons.isError ? (
        <Alert tone="error">{errorText(lessons.error, tErrors)}</Alert>
      ) : !lessons.data ? (
        <LinesPlaceholder lines={4} />
      ) : lessons.data.length === 0 ? (
        <EmptyState icon={<Lightbulb />} title={t("noLessons")} />
      ) : (
        <ul className="grid gap-4 md:grid-cols-2">
          {lessons.data.map((lesson) => (
            <li key={lesson.id}>
              <Link
                href={`/documents/lessons/${lesson.id}`}
                className="group flex h-full flex-col gap-2 rounded-lg border border-line bg-surface p-4 shadow-card transition-colors hover:border-navy/30 sm:p-5"
              >
                <span
                  dir="auto"
                  className="block font-semibold break-words text-navy group-hover:text-racing rtl:text-right"
                >
                  {lesson.title}
                </span>
                <span dir="auto" className="line-clamp-2 block text-sm text-muted rtl:text-right">
                  {lesson.problem}
                </span>
                <span className="mt-auto flex flex-wrap items-center gap-x-3 gap-y-1.5 pt-1 text-xs text-muted">
                  {lesson.category ? <Badge tone="neutral">{t(`category.${lesson.category}`)}</Badge> : null}
                  {lesson.org_unit ? (
                    <UnitMark color={liveryOf(lesson.org_unit.code, lesson.org_unit.type).color}>
                      {lesson.org_unit.name}
                    </UnitMark>
                  ) : null}
                  <span>
                    <bdi>
                      {lesson.author.first_name} {lesson.author.last_name}
                    </bdi>{" "}
                    · {format.dateTime(new Date(lesson.created_at), { dateStyle: "medium", numberingSystem: "latn" })}
                  </span>
                </span>
              </Link>
            </li>
          ))}
        </ul>
      )}
    </PageShell>
  );
}

/** Write a lesson learned (any member), or correct one (its author, its unit's leaders, the bureau). */
export function LessonForm({
  lesson,
  onSaved,
  onCancel,
}: {
  lesson?: Lesson;
  onSaved: (lesson: Lesson) => void;
  onCancel?: () => void;
}) {
  const t = useTranslations("Documents");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const units = useOrgUnits();
  const [title, setTitle] = useState(lesson?.title ?? "");
  const [texts, setTexts] = useState<Record<Text, string>>(
    Object.fromEntries(TEXTS.map((key) => [key, lesson?.[key] ?? ""])) as Record<Text, string>,
  );
  const [unit, setUnit] = useState(lesson?.org_unit ? String(lesson.org_unit.id) : "");
  const [category, setCategory] = useState<KnowledgeCategory | "">(lesson?.category ?? "");
  const save = useMutation({
    mutationFn: () => {
      const body = { title: title.trim(), ...texts, org_unit_id: unit ? Number(unit) : null, category };
      return lesson ? updateLesson(lesson.id, body) : createLesson(body);
    },
    onSuccess: async (saved) => {
      await refreshDocuments(queryClient);
      onSaved(saved);
    },
  });

  return (
    <form
      className="space-y-4"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        if (title.trim() && texts.problem.trim()) {
          save.mutate();
        }
      }}
    >
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      <TextField label={t("titleLabel")} required value={title} onChange={(event) => setTitle(event.target.value)} />
      <div className="grid gap-4 sm:grid-cols-2">
        <SelectField label={t("responsibleUnit")} value={unit} onChange={(event) => setUnit(event.target.value)}>
          <option value="">{t("wholeTeam")}</option>
          {(units.data ?? []).map((item) => (
            <option key={item.id} value={item.id}>
              {item.name}
            </option>
          ))}
        </SelectField>
        <SelectField
          label={t("categoryLabel")}
          value={category}
          onChange={(event) => setCategory(event.target.value as KnowledgeCategory | "")}
        >
          <option value="">{t("noCategory")}</option>
          {CATEGORIES.map((value) => (
            <option key={value} value={value}>
              {t(`category.${value}`)}
            </option>
          ))}
        </SelectField>
      </div>
      {TEXTS.map((key) => (
        <TextArea
          key={key}
          label={t(`lesson.${key}`)}
          rows={key === "problem" ? 3 : 2}
          required={key === "problem"}
          value={texts[key]}
          onChange={(event) => setTexts((current) => ({ ...current, [key]: event.target.value }))}
        />
      ))}
      <div className="flex flex-wrap gap-2">
        <Button type="submit" loading={save.isPending} disabled={!title.trim() || !texts.problem.trim()}>
          {lesson ? t("save") : t("createLesson")}
        </Button>
        {onCancel ? (
          <Button variant="secondary" onClick={onCancel}>
            {t("cancel")}
          </Button>
        ) : null}
      </div>
    </form>
  );
}

export function NewLesson() {
  const t = useTranslations("Documents");
  const tShell = useTranslations("Shell");
  const router = useRouter();
  return (
    <PageShell className="max-w-3xl">
      <BackLink href="/documents/lessons">{t("lessonsTab")}</BackLink>
      <PageHeader eyebrow={tShell("groups.execution")} title={t("newLessonTitle")} description={t("newLessonIntro")} />
      <Card>
        <LessonForm onSaved={(lesson) => router.replace(`/documents/lessons/${lesson.id}`)} />
      </Card>
    </PageShell>
  );
}

export function LessonView() {
  const t = useTranslations("Documents");
  const tErrors = useTranslations("Errors");
  const format = useFormatter();
  const router = useRouter();
  const liveryOf = useUnitLivery();
  const queryClient = useQueryClient();
  const { id } = useParams<{ id: string }>();
  const lesson = useLesson(Number(id));
  const [editing, setEditing] = useState(false);
  const [confirmDelete, setConfirmDelete] = useState(false);
  const remove = useMutation({
    mutationFn: () => deleteLesson(Number(id)),
    onSuccess: async () => {
      router.replace("/documents/lessons");
      await refreshDocuments(queryClient);
    },
  });

  if (lesson.isError) {
    return (
      <PageShell>
        <BackLink href="/documents/lessons">{t("lessonsTab")}</BackLink>
        <Alert tone="error">{errorText(lesson.error, tErrors)}</Alert>
      </PageShell>
    );
  }
  if (!lesson.data) {
    return (
      <PageShell>
        <BackLink href="/documents/lessons">{t("lessonsTab")}</BackLink>
        <Card>
          <LinesPlaceholder lines={5} />
        </Card>
      </PageShell>
    );
  }
  const data = lesson.data;
  return (
    <PageShell>
      <BackLink href="/documents/lessons">{t("lessonsTab")}</BackLink>
      {editing ? (
        <Card title={t("editLesson")}>
          <LessonForm
            lesson={data}
            onSaved={(saved) => {
              queryClient.setQueryData(documentKeys.lesson(data.id), saved);
              setEditing(false);
            }}
            onCancel={() => setEditing(false)}
          />
        </Card>
      ) : (
        <>
          <PageHeader
            eyebrow={t("lessonsTab")}
            title={
              <span dir="auto" className="block break-words rtl:text-right">
                {data.title}
              </span>
            }
          >
            <div className="flex flex-wrap items-center gap-2">
              {data.permissions.edit ? (
                <Button variant="secondary" onClick={() => setEditing(true)}>
                  <Pencil className="size-4" aria-hidden="true" />
                  {t("edit")}
                </Button>
              ) : null}
              {data.permissions.delete ? (
                confirmDelete ? (
                  <>
                    <Button onClick={() => remove.mutate()} loading={remove.isPending} autoFocus>
                      {t("confirmDelete")}
                    </Button>
                    <Button variant="ghost" onClick={() => setConfirmDelete(false)}>
                      {t("cancel")}
                    </Button>
                  </>
                ) : (
                  <Button variant="ghost" onClick={() => setConfirmDelete(true)}>
                    <Trash2 className="size-4" aria-hidden="true" />
                    {t("delete")}
                  </Button>
                )
              ) : null}
            </div>
          </PageHeader>
          <div className="flex flex-wrap items-center gap-x-4 gap-y-2 text-sm text-muted">
            {data.category ? <Badge tone="neutral">{t(`category.${data.category}`)}</Badge> : null}
            {data.org_unit ? (
              <UnitMark color={liveryOf(data.org_unit.code, data.org_unit.type).color} className="text-ink">
                {data.org_unit.name}
              </UnitMark>
            ) : null}
            <span>
              <bdi>
                {data.author.first_name} {data.author.last_name}
              </bdi>{" "}
              · {format.dateTime(new Date(data.created_at), { dateStyle: "medium", numberingSystem: "latn" })}
            </span>
          </div>
          {remove.isError ? <Alert tone="error">{errorText(remove.error, tErrors)}</Alert> : null}
          <dl className="divide-y divide-line rounded-lg border border-line bg-surface shadow-card">
            {TEXTS.filter((key) => data[key]).map((key) => (
              <div key={key} className="grid gap-x-6 gap-y-1 px-4 py-4 sm:px-5 lg:grid-cols-[14rem_minmax(0,1fr)]">
                <dt className="text-sm font-semibold text-navy">{t(`lesson.${key}`)}</dt>
                <dd dir="auto" className="max-w-3xl text-sm break-words whitespace-pre-line text-ink rtl:text-right">
                  {data[key]}
                </dd>
              </div>
            ))}
          </dl>
        </>
      )}
    </PageShell>
  );
}
