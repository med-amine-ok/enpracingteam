"use client";

import { useQuery } from "@tanstack/react-query";
import { ArrowRight } from "lucide-react";
import { useTranslations } from "next-intl";
import { Badge } from "@/components/ui/badge";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LoadError } from "@/components/ui/load-error";
import { Link } from "@/i18n/navigation";
import { fetchWorkOrderDependencies, type DependencyLink, type WorkOrderDetail } from "../api";
import { useWorkOrderActivity, useWorkOrderHistory, workflowKeys } from "../queries";
import { memberName, useDay } from "./shared";

/** The dependencies of its Deliverables (spec §10.9: no Work Order dependency of its own). */
export function WorkOrderDependencies({ order }: { order: WorkOrderDetail }) {
  const t = useTranslations("WorkOrders");
  // Under the module's key: every change of the module reads it again (refreshWorkflow).
  const links = useQuery({
    queryKey: [...workflowKeys.all, "work-order-dependencies", order.id],
    queryFn: () => fetchWorkOrderDependencies(order.id),
  });
  return (
    <Card title={t("tab.dependencies")} description={t("dependenciesHint")}>
      {links.error ? (
        <LoadError error={links.error} />
      ) : !links.data ? (
        <LinesPlaceholder lines={3} />
      ) : links.data.length === 0 ? (
        <p className="text-sm text-muted">{t("noDependencies")}</p>
      ) : (
        <ul className="space-y-2">
          {links.data.map((link) => (
            <DependencyRow key={link.id} link={link} />
          ))}
        </ul>
      )}
    </Card>
  );
}

const STATE_TONES = {
  waiting: "warning",
  released: "success",
  informational: "neutral",
  cancelled: "neutral",
} as const;

function DependencyRow({ link }: { link: DependencyLink }) {
  const tFlow = useTranslations("Workflow");
  const end = (item: DependencyLink["prerequisite"]) => (
    <Link href={`/work/deliverables/${item.id}`} className="font-semibold text-navy hover:text-racing">
      {item.code ? (
        <span className="me-1.5 font-mono text-xs text-muted" dir="ltr">
          {item.code}
        </span>
      ) : null}
      <bdi dir="auto">{item.title}</bdi>
    </Link>
  );
  return (
    <li className="flex flex-wrap items-center gap-x-3 gap-y-1.5 rounded-md border border-line px-4 py-3 text-sm">
      {end(link.prerequisite)}
      <ArrowRight className="size-4 text-muted rtl:rotate-180" aria-hidden="true" />
      {end(link.dependent)}
      <span className="ms-auto flex flex-wrap gap-1.5">
        <Badge tone="info">{tFlow(`dependencyType.${link.link_type}`)}</Badge>
        {link.release_condition && link.link_type === "blocks" ? (
          <Badge>{tFlow(`releaseCondition.${link.release_condition}`)}</Badge>
        ) : null}
        <Badge tone={STATE_TONES[link.state]}>{tFlow(`linkState.${link.state}`)}</Badge>
      </span>
    </li>
  );
}

/** Who did what and when, with Work Order status history and Deliverables' events (newest first). */
export function WorkOrderActivity({ order }: { order: WorkOrderDetail }) {
  const t = useTranslations("WorkOrders");
  const tFlow = useTranslations("Workflow");
  const day = useDay();
  const activity = useWorkOrderActivity(order.id);
  const history = useWorkOrderHistory(order.id);
  return (
    <div className="grid items-start gap-5 lg:grid-cols-2">
      <Card title={t("statusHistory")}>
        {history.error ? (
          <LoadError error={history.error} />
        ) : !history.data ? (
          <LinesPlaceholder lines={2} />
        ) : history.data.length === 0 ? (
          <p className="text-sm text-muted">{t("noStatusHistory")}</p>
        ) : (
          <ol className="space-y-2.5 border-s border-line ps-4">
            {history.data.map((entry) => (
              <li key={entry.id} className="relative space-y-0.5 text-sm">
                <span className="absolute -start-[1.3rem] top-1.5 size-2 rounded-full bg-navy" aria-hidden="true" />
                <p className="font-medium text-ink">
                  {t("statusTransition", {
                    from: entry.from_status ? tFlow(`workOrderStatus.${entry.from_status}`) : "—",
                    to: tFlow(`workOrderStatus.${entry.to_status}`),
                  })}
                </p>
                <p className="text-xs text-muted">
                  <bdi>{memberName(entry.changed_by) || tFlow("system")}</bdi> ·{" "}
                  <time dateTime={entry.changed_at} className="tabular-nums">
                    {day(entry.changed_at, true)}
                  </time>
                </p>
                {entry.reason ? (
                  <p dir="auto" className="text-xs whitespace-pre-line text-muted">
                    {entry.reason}
                  </p>
                ) : null}
              </li>
            ))}
          </ol>
        )}
      </Card>
      <Card title={t("tab.activity")}>
        {activity.error ? (
          <LoadError error={activity.error} />
        ) : !activity.data ? (
          <LinesPlaceholder lines={4} />
        ) : activity.data.length === 0 ? (
          <p className="text-sm text-muted">{tFlow("noneYet")}</p>
        ) : (
          <ol className="space-y-3 border-s border-line ps-4">
            {activity.data.map((event) => (
              <li key={event.id} className="relative space-y-0.5 text-sm">
                <span
                  className="absolute -start-[1.3rem] top-1.5 size-2 rounded-full bg-steel-dim"
                  aria-hidden="true"
                />
                <p className="text-ink">
                  {t("activityLine", {
                    actor: memberName(event.actor) || tFlow("system"),
                    action: tFlow(`action.${event.action}`),
                    entity: tFlow(`entity.${event.entity_type}`),
                  })}
                </p>
                <time dateTime={event.occurred_at} className="block text-xs text-muted tabular-nums">
                  {day(event.occurred_at, true)}
                </time>
                {event.reason ? (
                  <p dir="auto" className="text-xs whitespace-pre-line text-muted">
                    {event.reason}
                  </p>
                ) : null}
              </li>
            ))}
          </ol>
        )}
      </Card>
    </div>
  );
}
