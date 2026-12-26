"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  Bot,
  ChevronDown,
  FileStack,
  FileText,
  LoaderCircle,
  MessageSquarePlus,
  MessagesSquare,
  Send,
  Trash2,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useId, useRef, useState, type FormEvent, type KeyboardEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { LinesPlaceholder } from "@/components/ui/card";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { PageTabs } from "@/components/ui/page-tabs";
import { TextArea } from "@/components/ui/text-area";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import { askAssistant, deleteConversation, type Citation, type Message } from "./api";
import { assistantKeys, refreshAssistant, useAssistantRights, useConversation, useConversations } from "./queries";

/** "2026-2027": a season, from the year it starts. */
export function seasonName(season: number) {
  return `${season}-${season + 1}`;
}

/** Discussion | Sources (the Executive Bureau only). */
export function AssistantTabs({ current }: { current: "chat" | "sources" }) {
  const t = useTranslations("Assistant");
  const rights = useAssistantRights();
  const tabs = [
    { key: "chat", href: "/assistant", icon: MessagesSquare, label: t("chatTab") },
    ...(rights.data?.manage_sources || current === "sources"
      ? [{ key: "sources", href: "/assistant/sources", icon: FileStack, label: t("sourcesTab") }]
      : []),
  ];
  return <PageTabs label={t("sections")} tabs={tabs} current={current} />;
}

/** Ask the assistant about the charter, the rules book and the competition's documents (decision D-021). */
export function AssistantPage() {
  const t = useTranslations("Assistant");
  const tShell = useTranslations("Shell");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const rights = useAssistantRights();
  const conversations = useConversations();
  const [selected, setSelected] = useState<number | null>(null);
  // On a phone, the earlier conversations stay folded: the discussion comes first.
  const [listOpen, setListOpen] = useState(false);
  const listId = useId();
  const conversation = useConversation(selected);
  const remove = useMutation({
    mutationFn: (id: number) => deleteConversation(id),
    onSuccess: async (_, id) => {
      if (id === selected) {
        setSelected(null);
      }
      await refreshAssistant(queryClient);
    },
  });

  return (
    // On a large screen the page is as high as the window: the discussion scrolls inside itself, and the question's
    // field never leaves the view.
    <PageShell className="lg:flex lg:h-[max(38rem,calc(100dvh-7.75rem))] lg:flex-col">
      <PageHeader eyebrow={tShell("groups.execution")} title={t("title")} description={t("intro")} />
      <AssistantTabs current="chat" />
      {rights.data && !rights.data.ready ? <Alert tone="info">{t("noSourcesYet")}</Alert> : null}
      <div className="grid gap-4 lg:min-h-0 lg:flex-1 lg:grid-cols-[17rem_minmax(0,1fr)] lg:gap-5">
        <aside className="flex flex-col overflow-hidden rounded-lg border border-line bg-surface shadow-card lg:min-h-0">
          <div className="flex flex-wrap gap-2 p-3 lg:p-4">
            <Button
              variant="secondary"
              className="flex-1 lg:w-full"
              onClick={() => {
                setSelected(null);
                setListOpen(false);
              }}
            >
              <MessageSquarePlus className="size-4" aria-hidden="true" />
              {t("newConversation")}
            </Button>
            <Button
              variant="ghost"
              className="lg:hidden"
              aria-expanded={listOpen}
              aria-controls={listId}
              onClick={() => setListOpen((open) => !open)}
            >
              {t("history")}
              <ChevronDown className={cn("size-4 transition-transform", listOpen && "rotate-180")} aria-hidden="true" />
            </Button>
          </div>
          <div
            id={listId}
            className={cn(
              "border-t border-line max-lg:max-h-72 max-lg:overflow-y-auto lg:flex lg:min-h-0 lg:flex-1 lg:flex-col",
              !listOpen && "max-lg:hidden",
            )}
          >
            <h2 className="eyebrow px-4 pt-3.5 pb-2 max-lg:sr-only">{t("history")}</h2>
            {conversations.isError ? (
              <div className="p-4">
                <Alert tone="error">{errorText(conversations.error, tErrors)}</Alert>
              </div>
            ) : !conversations.data ? (
              <div className="p-4">
                <LinesPlaceholder lines={3} />
              </div>
            ) : conversations.data.length === 0 ? (
              <p className="px-4 py-3 text-sm text-muted">{t("noConversations")}</p>
            ) : (
              <ul className="divide-y divide-line border-line lg:min-h-0 lg:overflow-y-auto lg:border-y">
                {conversations.data.map((item) => (
                  <li
                    key={item.id}
                    className={cn(
                      "relative flex items-center gap-1 pe-2 transition-colors",
                      item.id === selected
                        ? "bg-canvas before:absolute before:inset-y-0 before:start-0 before:w-1 before:bg-racing"
                        : "hover:bg-canvas",
                    )}
                  >
                    <button
                      type="button"
                      onClick={() => {
                        setSelected(item.id);
                        setListOpen(false);
                      }}
                      aria-current={item.id === selected ? "true" : undefined}
                      className={cn(
                        "min-w-0 flex-1 py-2.5 ps-4 pe-1 text-start text-sm focus-visible:-outline-offset-2",
                        item.id === selected ? "font-semibold text-navy" : "text-ink",
                      )}
                    >
                      <bdi className="line-clamp-2 break-words">{item.title}</bdi>
                    </button>
                    <button
                      type="button"
                      onClick={() => remove.mutate(item.id)}
                      aria-label={t("deleteConversation", { title: item.title })}
                      className="grid size-8 shrink-0 place-items-center rounded-md text-muted hover:text-racing pointer-coarse:size-11"
                    >
                      <Trash2 className="size-4" aria-hidden="true" />
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </aside>
        <section
          aria-label={t("chatTab")}
          className="flex min-h-[26rem] min-w-0 flex-col rounded-lg border border-line bg-surface shadow-card lg:min-h-0"
        >
          <Chat
            key={selected ?? "new"}
            conversationId={selected}
            messages={selected !== null ? conversation.data?.messages : []}
            loading={selected !== null && !conversation.data && !conversation.error}
            error={selected !== null ? conversation.error : null}
            onStarted={async (id) => {
              setSelected(id);
              await queryClient.invalidateQueries({ queryKey: assistantKeys.conversations });
            }}
          />
        </section>
      </div>
    </PageShell>
  );
}

function Chat({
  conversationId,
  messages,
  loading,
  error,
  onStarted,
}: {
  conversationId: number | null;
  messages: Message[] | undefined;
  loading: boolean;
  error: Error | null;
  onStarted: (id: number) => Promise<void>;
}) {
  const t = useTranslations("Assistant");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const list = useRef<HTMLDivElement>(null);
  const [question, setQuestion] = useState("");
  const [asked, setAsked] = useState("");
  const ask = useMutation({
    mutationFn: (text: string) => askAssistant(text, conversationId),
    onMutate: (text) => setAsked(text),
    onSuccess: async (answer) => {
      setQuestion("");
      queryClient.setQueryData(
        assistantKeys.conversation(answer.conversation.id),
        (current?: { messages: Message[] }) =>
          current ? { ...current, messages: [...current.messages, answer.question, answer.answer] } : current,
      );
      if (conversationId === null) {
        await onStarted(answer.conversation.id);
      } else {
        await queryClient.invalidateQueries({ queryKey: assistantKeys.conversations });
      }
    },
  });

  function send(event?: FormEvent) {
    event?.preventDefault();
    const text = question.trim();
    if (text && !ask.isPending) {
      ask.mutate(text);
    }
  }

  function onKeyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      send();
    }
  }

  const shown = messages ?? [];
  // The last question and what answers it: brought into view when the conversation opens, and at each question.
  useEffect(() => {
    const box = list.current;
    const last = box ? [...box.querySelectorAll<HTMLElement>("[data-question]")].at(-1) : undefined;
    if (!box || !last) {
      return;
    }
    if (box.scrollHeight > box.clientHeight) {
      box.scrollTop = last.offsetTop - 16;
    } else {
      last.scrollIntoView?.({ block: "nearest" });
    }
  }, [shown.length, ask.isPending]);
  return (
    <>
      <div ref={list} className="relative flex-1 space-y-6 p-4 sm:p-6 lg:min-h-0 lg:overflow-y-auto" aria-live="polite">
        {error ? (
          <Alert tone="error">{errorText(error, tErrors)}</Alert>
        ) : loading ? (
          <LinesPlaceholder lines={4} />
        ) : shown.length === 0 && !ask.isPending ? (
          <div className="grid h-full place-content-center justify-items-center gap-4 py-10 text-center">
            <AssistantMark large />
            <p className="max-w-md text-muted">{t("welcome")}</p>
          </div>
        ) : (
          shown.map((message) => <MessageBubble key={message.id} message={message} />)
        )}
        {ask.isPending ? (
          <>
            <MessageBubble message={{ id: 0, role: "user", content: asked, citations: [], created_at: "" }} />
            <p className="flex items-center gap-3 text-sm text-muted">
              <AssistantMark />
              {t("thinking")}
              <LoaderCircle className="size-4 animate-spin" aria-hidden="true" />
            </p>
          </>
        ) : null}
      </div>
      {/* On a phone the page scrolls, and the field stays at the bottom of the screen. */}
      <form
        onSubmit={send}
        className="rounded-b-lg border-t border-line bg-surface p-3 max-lg:sticky max-lg:bottom-0 sm:p-4"
      >
        {ask.isError ? (
          <div className="mb-3">
            <Alert tone="error">{errorText(ask.error, tErrors)}</Alert>
          </div>
        ) : null}
        <div className="flex items-end gap-2 sm:gap-3">
          <div className="min-w-0 flex-1">
            <TextArea
              label={t("questionLabel")}
              hideLabel
              rows={2}
              dir="auto"
              value={question}
              placeholder={t("questionPlaceholder")}
              onChange={(event) => setQuestion(event.target.value)}
              onKeyDown={onKeyDown}
              className="block resize-none max-sm:text-base rtl:placeholder:text-right"
            />
          </div>
          <Button type="submit" disabled={!question.trim()} loading={ask.isPending} className="max-sm:px-3">
            <Send className="size-4 rtl:-scale-x-100" aria-hidden="true" />
            <span className="max-sm:sr-only">{t("send")}</span>
          </Button>
        </div>
        <p className="mt-2 text-xs text-muted pointer-coarse:hidden">{t("questionHint")}</p>
      </form>
    </>
  );
}

function AssistantMark({ large }: { large?: boolean }) {
  return (
    <span
      className={cn("grid shrink-0 place-items-center rounded-md bg-racing text-white", large ? "size-14" : "size-9")}
      aria-hidden="true"
    >
      <Bot className={large ? "size-8" : "size-5"} />
    </span>
  );
}

function MessageBubble({ message }: { message: Message }) {
  const t = useTranslations("Assistant");
  const sourcesId = useId();
  if (message.role === "user") {
    return (
      <div data-question className="flex scroll-mt-20 justify-end max-lg:scroll-mb-64">
        <p
          dir="auto"
          className="max-w-[85%] rounded-lg rounded-ee-none bg-navy px-4 py-2.5 text-sm break-words whitespace-pre-line text-white sm:max-w-[75%]"
        >
          {message.content}
        </p>
      </div>
    );
  }
  return (
    <div className="flex items-start gap-3">
      <AssistantMark />
      <div className="max-w-3xl min-w-0 flex-1 space-y-3 pt-1.5 text-sm">
        <p dir="auto" className="leading-relaxed break-words whitespace-pre-line text-ink">
          <WithReferences text={message.content} citations={message.citations} />
        </p>
        {message.citations.length > 0 ? (
          <div className="space-y-1.5">
            <p id={sourcesId} className="eyebrow">
              {t("sources")}
            </p>
            <ul aria-labelledby={sourcesId} className="space-y-1.5">
              {message.citations.map((citation) => (
                <li
                  key={`${citation.number}-${citation.source}-${citation.page}`}
                  className="flex items-start gap-2.5 rounded-md border border-line bg-canvas px-3 py-2"
                >
                  <FileText className="mt-0.5 size-4 shrink-0 text-muted" aria-hidden="true" />
                  <span className="min-w-0 break-words">{citationText(citation, t)}</span>
                </li>
              ))}
            </ul>
          </div>
        ) : null}
      </div>
    </div>
  );
}

/** The answer with its references ("[1]") in colour, when they are among its sources. */
function WithReferences({ text, citations }: { text: string; citations: Citation[] }) {
  const known = new Set(citations.map((citation) => `[${citation.number}]`));
  return text.split(/(\[\d+\])/).map((part, index) =>
    known.has(part) ? (
      <span key={index} className="font-bold text-progress">
        {part}
      </span>
    ) : (
      part
    ),
  );
}

function citationText(citation: Citation, t: ReturnType<typeof useTranslations<"Assistant">>) {
  const values = { number: String(citation.number), title: citation.title, season: seasonName(citation.season) };
  return citation.page ? t("citationPage", { ...values, page: String(citation.page) }) : t("citation", values);
}
