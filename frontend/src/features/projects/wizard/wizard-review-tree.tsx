"use client";

import {
  Building2,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Crown,
  FolderKanban,
  GitBranch,
  Layers,
  Link2,
  ShieldCheck,
  Users,
  XCircle,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useState } from "react";
import { Badge } from "@/components/ui/badge";
import type { PreviewDepartmentNode, PreviewSubsystemNode, WizardPreviewTree } from "./wizard-types";

export function WizardReviewTree({ tree }: { tree: WizardPreviewTree }) {
  const tWork = useTranslations("Work");
  const tW = useTranslations("Projects.wizard");
  const [collapsedDepts, setCollapsedDepts] = useState<Set<string>>(new Set());

  function toggleDept(key: string) {
    setCollapsedDepts((prev) => {
      const next = new Set(prev);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  return (
    <div className="space-y-4 rounded-xl border border-line bg-canvas/40 p-4" aria-label={tW("treePreviewTitle")}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-ink">
          <FolderKanban className="size-4 text-racing" aria-hidden="true" />
          {tW("treePreviewTitle")}
        </h3>
      </div>

      {/* Root Project Node */}
      <div className="rounded-lg border-2 border-navy/30 bg-surface p-4 shadow-sm">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-base font-bold text-ink">{tree.project.name || tW("untitledProject")}</span>
          <Badge tone={tree.project.project_type === "technical" ? "strong" : "neutral"}>
            {tWork(`projectType.${tree.project.project_type}`)}
          </Badge>
          {tree.project.project_type === "technical" && tree.project.hierarchy_role ? (
            <Badge tone="info">{tWork(`hierarchyRole.${tree.project.hierarchy_role}`)}</Badge>
          ) : null}
          {tree.project.key ? (
            <span className="font-mono text-xs font-bold text-racing" dir="ltr">
              {tree.project.key}
            </span>
          ) : null}
        </div>

        <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted">
          {tree.project.parent_program ? (
            <span className="inline-flex items-center gap-1 text-navy">
              <GitBranch className="size-3.5" aria-hidden="true" />
              {tW("treeParentProgram", { name: tree.project.parent_program.name })}
            </span>
          ) : null}
          {tree.project.related_technical_project ? (
            <span className="inline-flex items-center gap-1 text-navy">
              <Link2 className="size-3.5" aria-hidden="true" />
              {tW("treeRelatedTo", { name: tree.project.related_technical_project.name })}
            </span>
          ) : null}
          <span className="inline-flex items-center gap-1">
            <Crown className="size-3.5 text-racing" aria-hidden="true" />
            {tree.project.project_manager
              ? `${tree.project.project_manager.name}${tree.project.project_manager.is_new ? ` (${tW("newInviteBadge")})` : ""}`
              : tW("treeMissingPm")}
          </span>
        </div>

        {/* Owning Org Unit Node */}
        {tree.owning_org_unit ? (
          <div className="ms-3 mt-4 space-y-3 border-s-2 border-line ps-4">
            <div className="flex flex-wrap items-center gap-2 rounded-lg border border-line bg-canvas/70 px-3 py-2 text-sm">
              <Building2 className="size-4 text-navy" aria-hidden="true" />
              <span className="font-semibold text-ink">{tree.owning_org_unit.name}</span>
              <Badge tone={tree.owning_org_unit.is_new ? "info" : "neutral"}>
                {tree.owning_org_unit.is_new ? tW("newBadge") : tW("existingBadge")}
              </Badge>
              {tree.owning_org_unit.parent_name ? (
                <span className="text-xs text-muted">
                  ({tW("underParent", { parent: tree.owning_org_unit.parent_name })})
                </span>
              ) : null}
            </div>

            {/* Departments Branch */}
            {tree.departments.length > 0 ? (
              <div className="ms-3 space-y-3 border-s-2 border-line ps-4">
                {tree.departments.map((dept) => (
                  <DepartmentTreeBranch
                    key={String(dept.ref)}
                    dept={dept}
                    collapsed={collapsedDepts.has(String(dept.ref))}
                    onToggle={() => toggleDept(String(dept.ref))}
                  />
                ))}
              </div>
            ) : null}
          </div>
        ) : null}
      </div>
    </div>
  );
}

function useLevelName() {
  const tMem = useTranslations("Member");
  return (level: string) => (level === "main" || level === "junior" ? tMem(`levels.${level}`) : level);
}

function DepartmentTreeBranch({
  dept,
  collapsed,
  onToggle,
}: {
  dept: PreviewDepartmentNode;
  collapsed: boolean;
  onToggle: () => void;
}) {
  const tW = useTranslations("Projects.wizard");
  const levelName = useLevelName();
  const ok = dept.has_head && dept.has_member;

  return (
    <div className="rounded-lg border border-line bg-surface p-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <button
          type="button"
          onClick={onToggle}
          className="flex items-center gap-1.5 text-start text-sm font-semibold text-ink hover:text-navy"
        >
          {collapsed ? (
            <ChevronRight className="size-4 text-muted" aria-hidden="true" />
          ) : (
            <ChevronDown className="size-4 text-muted" aria-hidden="true" />
          )}
          <span>{dept.name}</span>
          <Badge tone={dept.is_new ? "info" : "neutral"}>{dept.is_new ? tW("newBadge") : tW("existingBadge")}</Badge>
        </button>

        <div className="flex flex-wrap items-center gap-1.5 text-2xs">
          <span
            className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-medium ${
              dept.has_head ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-900"
            }`}
          >
            {dept.has_head ? <CheckCircle2 className="size-3" /> : <XCircle className="size-3" />}
            {tW("treeHeadsCount", { count: String(dept.heads.length) })}
          </span>
          <span
            className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-medium ${
              dept.has_member ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-900"
            }`}
          >
            {dept.has_member ? <CheckCircle2 className="size-3" /> : <XCircle className="size-3" />}
            {tW("treeMembersCount", { count: String(dept.members.length) })}
          </span>
          {ok ? null : <Badge tone="warning">{tW("incompleteBadge")}</Badge>}
        </div>
      </div>

      {!collapsed ? (
        <div className="mt-3 space-y-3 border-t border-line pt-2.5 text-xs">
          {/* Department Heads & Members */}
          <div className="grid gap-2 sm:grid-cols-2">
            <div>
              <p className="text-2xs font-semibold text-muted uppercase">{tW("treeHeadsHeading")}</p>
              {dept.heads.length === 0 ? (
                <p className="text-muted">{tW("treeNoneAssigned")}</p>
              ) : (
                <ul className="mt-1 space-y-0.5">
                  {dept.heads.map((h, i) => (
                    <li key={i} className="text-ink">
                      <strong>{h.name}</strong> {h.role_name ? `· ${h.role_name}` : ""}
                      {h.is_new_member ? ` (${tW("newInviteBadge")})` : ""}
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <div>
              <p className="text-2xs font-semibold text-muted uppercase">{tW("treeMembersHeading")}</p>
              {dept.members.length === 0 ? (
                <p className="text-muted">{tW("treeNoneAssigned")}</p>
              ) : (
                <ul className="mt-1 space-y-0.5">
                  {dept.members.map((m, i) => (
                    <li key={i} className="text-ink">
                      {m.name} {m.role_name ? `· ${m.role_name}` : ""}
                      {m.member_level ? ` (${levelName(m.member_level)})` : ""}
                      {m.is_new_member ? ` (${tW("newInviteBadge")})` : ""}
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* Nested Subsystems */}
          {dept.subsystems.length > 0 ? (
            <div className="ms-2 space-y-2 border-s-2 border-line ps-3">
              <p className="flex items-center gap-1 text-2xs font-semibold text-muted uppercase">
                <Layers className="size-3 text-racing" aria-hidden="true" />
                {tW("steps.subsystems")} ({dept.subsystems.length})
              </p>
              {dept.subsystems.map((sub) => (
                <SubsystemTreeBranch key={sub.ref} sub={sub} />
              ))}
            </div>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

function SubsystemTreeBranch({ sub }: { sub: PreviewSubsystemNode }) {
  const tW = useTranslations("Projects.wizard");
  const levelName = useLevelName();
  return (
    <div className="space-y-2 rounded-md border border-line bg-canvas/60 p-2.5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="font-semibold text-ink">{sub.name}</span>
          <Badge tone={sub.source === "new" ? "strong" : "info"}>
            {sub.source === "new" ? tW("newBadge") : tW("copiedFrom", { project: sub.source_project_name ?? "" })}
          </Badge>
          <span className="text-2xs text-muted">
            {tW("lifecycleStepsCount", { count: String(sub.lifecycle_steps.length) })}
          </span>
        </div>
        <span
          className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-2xs font-medium ${
            sub.has_member ? "bg-emerald-50 text-emerald-800" : "bg-amber-50 text-amber-900"
          }`}
        >
          {sub.has_member ? <CheckCircle2 className="size-3" /> : <XCircle className="size-3" />}
          <Users className="size-3" aria-hidden="true" />
          {sub.effective_member_count}
        </span>
      </div>

      {/* Lifecycle steps chips */}
      {sub.lifecycle_steps.length > 0 ? (
        <div className="flex flex-wrap gap-1">
          {sub.lifecycle_steps.map((st) => (
            <span
              key={`${sub.ref}-st-${st.step_order}`}
              className="inline-flex items-center gap-0.5 rounded border border-line bg-surface px-1.5 py-0.5 text-2xs text-muted"
            >
              <span>
                {st.step_order}. {st.name}
              </span>
              {st.is_validation_step ? <ShieldCheck className="size-2.5 text-racing" aria-hidden="true" /> : null}
            </span>
          ))}
        </div>
      ) : null}

      {/* Direct assigned members */}
      {sub.members.length > 0 ? (
        <div className="flex flex-wrap gap-1.5">
          {sub.members.map((m, idx) => (
            <span key={idx} className="rounded border border-line bg-surface px-2 py-0.5 text-2xs text-ink">
              {m.name}
              {m.member_level ? ` (${levelName(m.member_level)})` : ""}
            </span>
          ))}
        </div>
      ) : null}

      {/* Recursive child subsystems */}
      {sub.children.length > 0 ? (
        <div className="ms-3 space-y-2 border-s-2 border-line ps-3">
          {sub.children.map((child) => (
            <SubsystemTreeBranch key={child.ref} sub={child} />
          ))}
        </div>
      ) : null}
    </div>
  );
}
