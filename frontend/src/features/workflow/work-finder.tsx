"use client";

import { useMutation } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId, useState, type FormEvent } from "react";
import { findTask } from "@/features/work/api";
import { Link, useRouter } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { searchWork } from "./api";

type Match = { href: string; code: string | null; title: string };

/**
 * The work orders and deliverables of these words, by code or title. When there are none, the task of this reference
 * ("EV27-007"): the Tasks page is still there, until the last stage of its replacement by the work orders.
 */
async function findWork(words: string): Promise<Match[]> {
  const found = await searchWork(words);
  const matches = [
    ...found.work_orders.map((item) => ({ ...item, href: `/work/orders/${item.id}` })),
    ...found.deliverables.map((item) => ({ ...item, href: `/work/deliverables/${item.id}` })),
  ];
  const exact = matches.filter((item) => item.code?.toLowerCase() === words.toLowerCase());
  if (exact.length === 1) {
    return exact;
  }
  if (matches.length > 0) {
    return matches;
  }
  const task = await findTask(words);
  return task ? [{ href: `/tasks/${task.id}`, code: null, title: task.title }] : [];
}

/** The top bar's search: opens the work order or deliverable found, or lists them when there are several. */
export function WorkFinder() {
  const t = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const router = useRouter();
  const inputId = useId();
  const messageId = useId();
  const [words, setWords] = useState("");
  const find = useMutation({
    mutationFn: findWork,
    onSuccess: (matches) => {
      if (matches.length === 1) {
        close();
        router.push(matches[0].href);
      }
    },
  });
  const matches = find.data ?? [];
  const notFound = find.isSuccess && matches.length === 0;

  function close() {
    setWords("");
    find.reset();
  }

  return (
    <form
      role="search"
      className="relative hidden sm:block"
      onSubmit={(event: FormEvent) => {
        event.preventDefault();
        const text = words.trim();
        if (text) {
          find.mutate(text);
        }
      }}
      onKeyDown={(event) => {
        if (event.key === "Escape") {
          find.reset();
        }
      }}
    >
      <label htmlFor={inputId} className="sr-only">
        {t("findWork")}
      </label>
      <Search
        className="pointer-events-none absolute inset-y-0 start-2.5 my-auto size-4 text-muted"
        aria-hidden="true"
      />
      <input
        id={inputId}
        type="search"
        dir="auto"
        value={words}
        placeholder={t("findPlaceholder")}
        aria-describedby={notFound || find.isError ? messageId : undefined}
        aria-invalid={notFound || undefined}
        onChange={(event) => {
          setWords(event.target.value);
          find.reset();
        }}
        className="h-9 w-40 rounded-md border border-line bg-canvas ps-8 pe-2 text-sm text-ink placeholder:text-muted focus:w-48 focus:border-navy focus:bg-surface focus:outline-none aria-invalid:border-racing"
      />
      {notFound || find.isError ? (
        <p
          id={messageId}
          role="status"
          className="absolute end-0 top-full mt-2 w-max max-w-64 rounded-md border border-line bg-surface px-3 py-2 text-xs text-ink shadow-card"
        >
          {notFound ? t("workNotFound", { words: words.trim() }) : errorText(find.error, tErrors)}
        </p>
      ) : matches.length > 1 ? (
        <ul
          aria-label={t("workFound")}
          className="absolute end-0 top-full z-20 mt-2 max-h-80 w-72 overflow-y-auto rounded-md border border-line bg-surface py-1 shadow-card"
        >
          {matches.map((item) => (
            <li key={item.href}>
              <Link href={item.href} onClick={close} dir="auto" className="block px-3 py-2 text-sm hover:bg-canvas">
                {item.code ? <span className="block text-2xs text-muted">{item.code}</span> : null}
                <span className="block truncate text-ink">{item.title}</span>
              </Link>
            </li>
          ))}
        </ul>
      ) : null}
    </form>
  );
}
