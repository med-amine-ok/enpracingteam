"use client";

import { BellOff, CheckCheck } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { LinesPlaceholder } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import { Segmented } from "@/components/ui/segmented";
import { errorText } from "@/lib/error-text";
import { NotificationItem } from "./notification-item";
import { useMarkAllRead, useNotifications, useUnreadCount } from "./queries";

/** All my notifications (the 50 newest), or only the unread ones. */
export function NotificationsPage() {
  const t = useTranslations("Notifications");
  const tErrors = useTranslations("Errors");
  const [scope, setScope] = useState<"all" | "unread">("all");
  const list = useNotifications(scope === "unread");
  const count = useUnreadCount();
  const readAll = useMarkAllRead();

  return (
    <PageShell>
      <PageHeader title={t("title")} description={t("intro")}>
        {count.data ? (
          <Button variant="secondary" onClick={() => readAll.mutate()} loading={readAll.isPending}>
            <CheckCheck className="size-4" aria-hidden="true" />
            {t("markAllRead")}
          </Button>
        ) : null}
      </PageHeader>
      <Segmented
        label={t("scopeLabel")}
        value={scope}
        onChange={setScope}
        options={[
          { value: "all", label: t("all") },
          { value: "unread", label: t("unread") },
        ]}
      />
      {list.isError ? (
        <div className="space-y-3">
          <Alert tone="error">{errorText(list.error, tErrors)}</Alert>
          <Button variant="secondary" onClick={() => list.refetch()}>
            {t("retry")}
          </Button>
        </div>
      ) : !list.data ? (
        <div className="rounded-lg border border-line bg-surface p-5 shadow-card">
          <LinesPlaceholder lines={4} />
        </div>
      ) : list.data.length === 0 ? (
        <EmptyState icon={<BellOff />} title={scope === "unread" ? t("emptyUnread") : t("empty")} />
      ) : (
        <ul className="divide-y divide-line overflow-hidden rounded-lg border border-line bg-surface shadow-card">
          {list.data.map((notification) => (
            <li key={notification.id}>
              <NotificationItem notification={notification} />
            </li>
          ))}
        </ul>
      )}
    </PageShell>
  );
}
