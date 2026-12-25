"use client";

import { useTranslations } from "next-intl";
import { useId, useState, type FormEvent } from "react";
import { Avatar } from "@/components/ui/avatar";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LoadError } from "@/components/ui/load-error";
import { addComment, deleteComment, type DeliverableComment, type DeliverableDetail } from "../api";
import { useDeliverableComments } from "../queries";
import { MutationError, labelClass, memberName, textareaClass, useDates, useWorkMutation } from "./shared";

const MAX_LENGTH = 5000;

/** The discussion of a Deliverable: any member writes, and deletes their own comments. */
export function Comments({ deliverable }: { deliverable: DeliverableDetail }) {
  const t = useTranslations("Deliverables");
  const comments = useDeliverableComments(deliverable.id);
  const fieldId = useId();
  const [content, setContent] = useState("");
  const post = useWorkMutation(
    () => addComment(deliverable.id, content.trim()),
    () => setContent(""),
  );

  function submit(event: FormEvent) {
    event.preventDefault();
    if (content.trim() && !post.isPending) {
      post.mutate();
    }
  }

  return (
    <Card title={t("commentsTitle")}>
      <div className="space-y-5">
        {comments.isPending ? <LinesPlaceholder lines={2} /> : null}
        {comments.isError ? <LoadError error={comments.error} /> : null}
        {comments.data && comments.data.length === 0 ? <p className="text-sm text-muted">{t("commentsNone")}</p> : null}
        {comments.data && comments.data.length > 0 ? (
          <ul className="space-y-4">
            {comments.data.map((comment) => (
              <CommentItem key={comment.id} deliverable={deliverable.id} comment={comment} />
            ))}
          </ul>
        ) : null}
        <form onSubmit={submit} className="space-y-3">
          <label htmlFor={fieldId} className={labelClass}>
            {t("commentAdd")}
          </label>
          <textarea
            id={fieldId}
            dir="auto"
            rows={3}
            maxLength={MAX_LENGTH}
            value={content}
            onChange={(event) => setContent(event.target.value)}
            className={textareaClass}
          />
          <MutationError error={post.error} />
          <Button type="submit" size="sm" loading={post.isPending} disabled={!content.trim()}>
            {t("commentPost")}
          </Button>
        </form>
      </div>
    </Card>
  );
}

function CommentItem({ deliverable, comment }: { deliverable: number; comment: DeliverableComment }) {
  const t = useTranslations("Deliverables");
  const { moment } = useDates();
  // Deleting cannot be undone: it is confirmed first.
  const [confirming, setConfirming] = useState(false);
  const remove = useWorkMutation(() => deleteComment(deliverable, comment.id));
  return (
    <li className="flex gap-3">
      <Avatar
        firstName={comment.author.first_name}
        lastName={comment.author.last_name}
        seed={comment.author.id}
        size="sm"
      />
      <div className="min-w-0 flex-1 space-y-1">
        <p className="flex flex-wrap items-baseline gap-x-2 text-sm">
          <span className="font-medium text-ink">{memberName(comment.author)}</span>
          <span className="text-xs text-muted">{moment(comment.created_at)}</span>
          {comment.can_delete && !confirming ? (
            <button
              type="button"
              onClick={() => setConfirming(true)}
              className="text-xs text-muted underline-offset-2 hover:text-racing-strong hover:underline"
            >
              {t("commentDelete")}
            </button>
          ) : null}
          {confirming ? (
            <span className="inline-flex items-baseline gap-2 text-xs">
              <button
                type="button"
                autoFocus
                disabled={remove.isPending}
                onClick={() => remove.mutate()}
                className="font-medium text-racing-strong underline-offset-2 hover:underline disabled:opacity-60"
              >
                {t("commentConfirmDelete")}
              </button>
              <button
                type="button"
                onClick={() => setConfirming(false)}
                className="text-muted underline-offset-2 hover:text-ink hover:underline"
              >
                {t("close")}
              </button>
            </span>
          ) : null}
        </p>
        <p dir="auto" className="text-sm break-words whitespace-pre-line text-ink">
          {comment.content}
        </p>
        <MutationError error={remove.error} />
      </div>
    </li>
  );
}
