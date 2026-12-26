"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Crown, ExternalLink, Plus, Trash2, Users } from "lucide-react";
import { useTranslations } from "next-intl";
import { useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Avatar } from "@/components/ui/avatar";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/ui/empty-state";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { useMembers, useOrgUnits, useRoles } from "@/features/members/use-members";
import {
  PROJECT_MEMBER_SCOPES,
  addProjectMember,
  removeProjectMember,
  updateProjectMember,
  type ProjectDetail,
  type ProjectMemberScope,
} from "@/features/work/api";
import { refreshWork } from "@/features/work/queries";
import { Link } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";

export function ProjectTeamPanel({ project }: { project: ProjectDetail }) {
  const t = useTranslations("Projects");
  const tWork = useTranslations("Work");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const members = useMembers(project.can_manage_team);
  const units = useOrgUnits(project.can_manage_team);
  const roles = useRoles(project.can_manage_team);

  const [showAdd, setShowAdd] = useState(false);
  const [memberId, setMemberId] = useState("");
  const [scopeType, setScopeType] = useState<ProjectMemberScope>("project");
  const [orgUnitId, setOrgUnitId] = useState("");
  const [roleRefId, setRoleRefId] = useState("");
  const [customRole, setCustomRole] = useState("");
  const [isPm, setIsPm] = useState(false);
  const [replacePm, setReplacePm] = useState(false);

  const canDesignatePm = Boolean(project.permissions.can_designate_pm);

  const addMutation = useMutation({
    mutationFn: () =>
      addProjectMember(project.id, {
        member_id: Number(memberId),
        scope_type: scopeType,
        org_unit_id: orgUnitId ? Number(orgUnitId) : null,
        role_ref_id: roleRefId ? Number(roleRefId) : null,
        role: customRole.trim(),
        is_project_manager: canDesignatePm && isPm,
        replace_project_manager: canDesignatePm && isPm && replacePm,
        is_active: true,
      }),
    onSuccess: async () => {
      setShowAdd(false);
      setMemberId("");
      setScopeType("project");
      setOrgUnitId("");
      setRoleRefId("");
      setCustomRole("");
      setIsPm(false);
      setReplacePm(false);
      await refreshWork(queryClient);
    },
  });

  const swapPmMutation = useMutation({
    mutationFn: (pmId: number) =>
      updateProjectMember(project.id, pmId, {
        is_project_manager: true,
        replace_project_manager: true,
      }),
    onSettled: () => refreshWork(queryClient),
  });

  const removeMutation = useMutation({
    mutationFn: (pmId: number) => removeProjectMember(project.id, pmId),
    onSettled: () => refreshWork(queryClient),
  });

  function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (!memberId) return;
    addMutation.mutate();
  }

  const activeMembers = (members.data ?? [])
    .filter((m) => m.status !== "alumni")
    .sort((a, b) => `${a.first_name} ${a.last_name}`.localeCompare(`${b.first_name} ${b.last_name}`));
  const activeUnits = (units.data ?? []).filter((u) => u.is_active).sort((a, b) => a.name.localeCompare(b.name));
  const catalogRoles = (roles.data ?? []).sort((a, b) => a.name.localeCompare(b.name));

  return (
    <div className="space-y-4">
      {project.can_manage_team ? (
        <div className="space-y-3">
          {!showAdd ? (
            <div className="flex justify-end">
              <Button type="button" size="sm" onClick={() => setShowAdd(true)}>
                <Plus className="size-4" aria-hidden="true" />
                {t("teamAddTitle")}
              </Button>
            </div>
          ) : (
            <form
              onSubmit={onSubmit}
              className="space-y-4 rounded-lg border border-line bg-surface p-4 shadow-card sm:p-5"
              aria-label={t("teamAddTitle")}
            >
              <h2 className="heading flex items-center gap-2.5 text-lg leading-tight font-bold tracking-wide text-navy">
                <span className="heading-mark" aria-hidden="true" />
                {t("teamAddTitle")}
              </h2>
              <div className="grid gap-4 sm:grid-cols-2">
                <SelectField
                  label={t("teamMemberLabel")}
                  required
                  value={memberId}
                  onChange={(e) => setMemberId(e.target.value)}
                >
                  <option value="">{t("teamChooseMember")}</option>
                  {activeMembers.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.first_name} {m.last_name}
                    </option>
                  ))}
                </SelectField>
                <SelectField
                  label={t("teamScopeLabel")}
                  value={scopeType}
                  onChange={(e) => setScopeType(e.target.value as ProjectMemberScope)}
                >
                  {PROJECT_MEMBER_SCOPES.map((s) => (
                    <option key={s} value={s}>
                      {tWork(`projectMemberScope.${s}`)}
                    </option>
                  ))}
                </SelectField>
                <SelectField
                  label={t("teamUnitLabel")}
                  required={scopeType === "department"}
                  value={orgUnitId}
                  onChange={(e) => setOrgUnitId(e.target.value)}
                >
                  <option value="">{t("teamChooseUnit")}</option>
                  {activeUnits.map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.name}
                    </option>
                  ))}
                </SelectField>
                <SelectField
                  label={t("teamRoleLabel")}
                  value={roleRefId}
                  onChange={(e) => setRoleRefId(e.target.value)}
                >
                  <option value="">{t("teamChooseRole")}</option>
                  {catalogRoles.map((r) => (
                    <option key={r.id} value={r.id}>
                      {r.name}
                    </option>
                  ))}
                </SelectField>
                {!roleRefId ? (
                  <div className="sm:col-span-2">
                    <TextField
                      label={t("teamCustomRoleLabel")}
                      value={customRole}
                      onChange={(e) => setCustomRole(e.target.value)}
                    />
                  </div>
                ) : null}
              </div>
              {canDesignatePm ? (
                <div className="space-y-2 text-sm text-ink">
                  <label className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      className="size-4 accent-navy"
                      checked={isPm}
                      onChange={(e) => setIsPm(e.target.checked)}
                    />
                    <span>{t("teamIsPmLabel")}</span>
                  </label>
                  {isPm && project.project_manager ? (
                    <label className="flex items-center gap-2 ps-6 text-sm text-muted">
                      <input
                        type="checkbox"
                        className="size-4 accent-navy"
                        checked={replacePm}
                        onChange={(e) => setReplacePm(e.target.checked)}
                      />
                      <span>{t("teamReplacePmLabel")}</span>
                    </label>
                  ) : null}
                </div>
              ) : null}
              {addMutation.isError ? <Alert tone="error">{errorText(addMutation.error, tErrors)}</Alert> : null}
              <div className="flex gap-2">
                <Button type="submit" size="sm" loading={addMutation.isPending}>
                  {t("teamAddSubmit")}
                </Button>
                <Button type="button" variant="secondary" size="sm" onClick={() => setShowAdd(false)}>
                  {t("departmentsCancel")}
                </Button>
              </div>
            </form>
          )}
        </div>
      ) : null}

      {swapPmMutation.isError ? <Alert tone="error">{errorText(swapPmMutation.error, tErrors)}</Alert> : null}
      {removeMutation.isError ? <Alert tone="error">{errorText(removeMutation.error, tErrors)}</Alert> : null}

      {project.team.length === 0 ? (
        <EmptyState icon={<Users />} title={t("noTeam")} />
      ) : (
        <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {project.team.map((row) => (
            <li
              key={row.id}
              className="flex flex-col justify-between gap-3 rounded-lg border border-line bg-surface p-4 shadow-card"
            >
              <div className="flex items-start gap-3">
                <Avatar firstName={row.member.first_name} lastName={row.member.last_name} seed={row.member.id} />
                <div className="min-w-0 flex-1 space-y-1 text-sm leading-tight">
                  <span className="block font-semibold break-words text-navy">
                    {row.member.first_name} {row.member.last_name}
                  </span>
                  {row.role_ref?.name || row.role ? (
                    <bdi className="block text-xs text-muted">{row.role_ref?.name || row.role}</bdi>
                  ) : null}
                  <div className="flex flex-wrap gap-1 pt-0.5">
                    {row.is_from_part && row.source_project ? (
                      <Link href={`/projects/${row.source_project.id}`}>
                        <Badge tone="neutral">{t("fromPartBadge", { part: row.source_project.name })}</Badge>
                      </Link>
                    ) : null}
                    {row.is_project_manager ? (
                      <Badge tone="strong">
                        <Crown className="size-3" aria-hidden="true" />
                        {t("teamPmBadge")}
                      </Badge>
                    ) : null}
                    {row.scope_type && row.scope_type !== "project" ? (
                      <Badge tone="info">{tWork(`projectMemberScope.${row.scope_type}`)}</Badge>
                    ) : null}
                    {row.org_unit ? <Badge tone="neutral">{row.org_unit.name}</Badge> : null}
                    {row.subsystem ? <Badge tone="neutral">{row.subsystem.name}</Badge> : null}
                  </div>
                </div>
              </div>
              {row.is_from_part && row.source_project ? (
                <div className="flex justify-end border-t border-line/60 pt-2">
                  <Link
                    href={`/projects/${row.source_project.id}?tab=team`}
                    className="inline-flex items-center gap-1 text-xs font-semibold text-navy hover:text-racing"
                  >
                    <span>{t("manageOnPart", { part: row.source_project.name })}</span>
                    <ExternalLink className="size-3" aria-hidden="true" />
                  </Link>
                </div>
              ) : project.can_manage_team && (!row.is_project_manager || project.status === "planned") ? (
                <div className="flex flex-wrap justify-end gap-2 border-t border-line/60 pt-2">
                  {canDesignatePm && !row.is_project_manager ? (
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      disabled={swapPmMutation.isPending}
                      onClick={() => swapPmMutation.mutate(row.id)}
                    >
                      <Crown className="size-3.5" aria-hidden="true" />
                      {t("teamPromotePm")}
                    </Button>
                  ) : null}
                  {!row.is_project_manager || project.status === "planned" ? (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      disabled={removeMutation.isPending}
                      onClick={() => removeMutation.mutate(row.id)}
                    >
                      <Trash2 className="size-3.5" aria-hidden="true" />
                      {t("teamRemove")}
                    </Button>
                  ) : null}
                </div>
              ) : null}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
