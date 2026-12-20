"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, ShieldCheck, Trash2, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LoadError } from "@/components/ui/load-error";
import { PageHeader } from "@/components/ui/page-header";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { useMe } from "@/features/auth/use-me";
import {
  createRole,
  deleteRole,
  updateRole,
  type PermissionGroup,
  type Role,
  type RoleScope,
  type RoleScopeLevel,
  type RoleType,
} from "@/features/members/api";
import { rolesQueryKey, usePermissionGroups, useRoles } from "@/features/members/use-members";
import { errorText } from "@/lib/error-text";

const ROLE_SCOPES: RoleScope[] = ["club", "fs_team", "technical_project"];
const ROLE_TYPES: RoleType[] = ["member", "head_of_department", "admin"];
const SCOPE_LEVELS: RoleScopeLevel[] = ["global", "branch", "project", "department", "subsystem"];

export function RolesAdmin() {
  const t = useTranslations("RolesAdmin");
  const me = useMe();
  const canManage = Boolean(me.data?.capabilities?.can_manage_roles);
  const roles = useRoles(canManage);
  const groups = usePermissionGroups(canManage);
  const [scopeFilter, setScopeFilter] = useState<string>("all");
  const [search, setSearch] = useState("");
  const [creating, setCreating] = useState(false);
  const [editing, setEditing] = useState<Role | null>(null);

  const filteredRoles = useMemo(() => {
    const list = roles.data ?? [];
    const needle = search.trim().toLowerCase();
    return list.filter((item) => {
      if (scopeFilter !== "all" && item.scope !== scopeFilter) {
        return false;
      }
      if (!needle) {
        return true;
      }
      return (
        item.name.toLowerCase().includes(needle) ||
        (item.code ?? "").toLowerCase().includes(needle) ||
        (item.permission_group?.name ?? "").toLowerCase().includes(needle)
      );
    });
  }, [roles.data, scopeFilter, search]);

  if (me.isPending) {
    return (
      <div className="mx-auto max-w-6xl space-y-6">
        <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("intro")} />
        <Card>
          <LinesPlaceholder lines={6} />
        </Card>
      </div>
    );
  }

  if (!canManage) {
    return (
      <div className="mx-auto max-w-4xl space-y-6">
        <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("intro")} />
        <Alert tone="error">{t("notAllowed")}</Alert>
      </div>
    );
  }

  const error = roles.error ?? groups.error;

  return (
    <div className="mx-auto max-w-6xl space-y-6">
      <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("intro")}>
        {!creating && !editing ? (
          <Button onClick={() => setCreating(true)}>
            <Plus className="size-4" aria-hidden="true" />
            {t("newRole")}
          </Button>
        ) : null}
      </PageHeader>

      {error ? <LoadError error={error} /> : null}

      {creating && groups.data ? (
        <RoleForm groups={groups.data} onDone={() => setCreating(false)} />
      ) : null}

      {editing && groups.data ? (
        <RoleForm key={editing.id} role={editing} groups={groups.data} onDone={() => setEditing(null)} />
      ) : null}

      <Card title={t("groupsTitle")}>
        {!groups.data ? (
          <LinesPlaceholder lines={4} />
        ) : (
          <ul className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {groups.data.map((group) => (
              <li key={group.id} className="space-y-2 rounded-lg border border-line bg-canvas p-4">
                <div className="flex items-start justify-between gap-2">
                  <span className="flex items-center gap-2 font-semibold text-navy">
                    <ShieldCheck className="size-4 shrink-0 text-racing" aria-hidden="true" />
                    <bdi>{group.name}</bdi>
                  </span>
                  <Badge tone={group.category === "ranking" ? "warning" : "info"}>
                    {t(`groupCategory.${group.category}`)}
                  </Badge>
                </div>
                <p className="text-xs text-muted">{group.description}</p>
                <div className="flex flex-wrap items-center gap-2 text-xs text-muted">
                  <span>{t("permissionsCount", { count: group.permissions_count })}</span>
                  {group.grants_django_admin_staff ? (
                    <Badge tone="neutral">{t("staffAccess")}</Badge>
                  ) : null}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>

      <Card title={t("catalogTitle")}>
        <div className="space-y-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <TextField
                label={t("searchLabel")}
                value={search}
                onChange={(event) => setSearch(event.target.value)}
                placeholder={t("searchPlaceholder")}
              />
            </div>
            <SelectField
              label={t("scopeFilterLabel")}
              value={scopeFilter}
              onChange={(event) => setScopeFilter(event.target.value)}
            >
              <option value="all">{t("scopeAll")}</option>
              {ROLE_SCOPES.map((scope) => (
                <option key={scope} value={scope}>
                  {t(`scopes.${scope}`)}
                </option>
              ))}
            </SelectField>
          </div>

          {!roles.data ? (
            <LinesPlaceholder lines={5} />
          ) : filteredRoles.length === 0 ? (
            <p className="text-sm text-muted">{t("empty")}</p>
          ) : (
            <RoleList roles={filteredRoles} onEdit={(role) => { setCreating(false); setEditing(role); }} />
          )}
        </div>
      </Card>
    </div>
  );
}

function RoleList({ roles, onEdit }: { roles: Role[]; onEdit: (role: Role) => void }) {
  const t = useTranslations("RolesAdmin");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const [confirmDeleteId, setConfirmDeleteId] = useState<number | null>(null);

  const remove = useMutation({
    mutationFn: (id: number) => deleteRole(id),
    onSuccess: async () => {
      setConfirmDeleteId(null);
      await queryClient.invalidateQueries({ queryKey: rolesQueryKey });
    },
  });

  return (
    <div className="space-y-3">
      {remove.isError ? <Alert tone="error">{errorText(remove.error, tErrors)}</Alert> : null}
      <ul className="divide-y divide-line rounded-lg border border-line">
        {roles.map((role) => (
          <li key={role.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3">
            <div className="min-w-0 flex-1 space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <bdi className="font-semibold text-navy">{role.name}</bdi>
                {role.code ? (
                  <code className="rounded bg-canvas px-1.5 py-0.5 text-xs text-muted">{role.code}</code>
                ) : null}
                {role.is_system_seeded ? <Badge tone="neutral">{t("seededBadge")}</Badge> : null}
              </div>
              <div className="flex flex-wrap items-center gap-1.5 text-xs text-muted">
                <span>{t(`scopes.${role.scope}`)}</span>
                <span>·</span>
                <span>{t(`roleTypes.${role.role_type}`)}</span>
                {role.permission_group ? (
                  <>
                    <span>·</span>
                    <Badge tone={role.permission_group.category === "ranking" ? "warning" : "info"}>
                      {role.permission_group.name}
                    </Badge>
                  </>
                ) : null}
                {role.is_leadership ? <Badge tone="success">{t("leadershipBadge")}</Badge> : null}
                {role.grants_executive_bureau ? <Badge tone="neutral">{t("bureauBadge")}</Badge> : null}
                {role.can_be_project_manager ? <Badge tone="info">{t("pmBadge")}</Badge> : null}
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="secondary" size="sm" onClick={() => onEdit(role)}>
                <Pencil className="size-3.5" aria-hidden="true" />
                {t("edit")}
              </Button>
              {!role.is_system_seeded ? (
                confirmDeleteId === role.id ? (
                  <>
                    <Button
                      variant="primary"
                      size="sm"
                      loading={remove.isPending}
                      onClick={() => remove.mutate(role.id)}
                    >
                      {t("confirmDelete")}
                    </Button>
                    <Button variant="ghost" size="sm" onClick={() => setConfirmDeleteId(null)}>
                      {t("cancel")}
                    </Button>
                  </>
                ) : (
                  <Button variant="ghost" size="sm" onClick={() => setConfirmDeleteId(role.id)}>
                    <Trash2 className="size-3.5" aria-hidden="true" />
                    {t("delete")}
                  </Button>
                )
              ) : null}
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}

function RoleForm({ role, groups, onDone }: { role?: Role; groups: PermissionGroup[]; onDone: () => void }) {
  const t = useTranslations("RolesAdmin");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const isEdit = Boolean(role);

  const [name, setName] = useState(role?.name ?? "");
  const [code, setCode] = useState(role?.code ?? "");
  const [scope, setScope] = useState<RoleScope>(role?.scope ?? "technical_project");
  const [roleType, setRoleType] = useState<RoleType>(role?.role_type ?? "member");
  const [groupId, setGroupId] = useState(role?.permission_group ? String(role.permission_group.id) : "");
  const [scopeLevel, setScopeLevel] = useState<RoleScopeLevel>(role?.default_scope_level ?? "department");
  const [isLeadership, setIsLeadership] = useState(Boolean(role?.is_leadership));
  const [grantsBureau, setGrantsBureau] = useState(Boolean(role?.grants_executive_bureau));
  const [canBePm, setCanBePm] = useState(Boolean(role?.can_be_project_manager));

  const save = useMutation({
    mutationFn: () => {
      const body = {
        name: name.trim(),
        ...(code.trim() ? { code: code.trim() } : {}),
        scope,
        role_type: roleType,
        permission_group_id: groupId ? Number(groupId) : null,
        default_scope_level: scopeLevel,
        is_leadership: isLeadership,
        grants_executive_bureau: grantsBureau,
        can_be_project_manager: canBePm,
      };
      return role ? updateRole(role.id, body) : createRole(body);
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: rolesQueryKey });
      onDone();
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    save.mutate();
  }

  return (
    <Card title={isEdit ? t("editRoleTitle") : t("createRoleTitle")}>
      <form onSubmit={submit} className="space-y-4">
        <div className="grid gap-4 sm:grid-cols-2">
          <TextField
            label={t("nameLabel")}
            required
            autoComplete="off"
            value={name}
            onChange={(event) => setName(event.target.value)}
          />
          <TextField
            label={t("codeLabel")}
            valueDir="ltr"
            autoComplete="off"
            value={code}
            onChange={(event) => setCode(event.target.value)}
            placeholder={t("codePlaceholder")}
          />
          <SelectField
            label={t("scopeLabel")}
            required
            value={scope}
            onChange={(event) => setScope(event.target.value as RoleScope)}
          >
            {ROLE_SCOPES.map((value) => (
              <option key={value} value={value}>
                {t(`scopes.${value}`)}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("roleTypeLabel")}
            required
            value={roleType}
            onChange={(event) => setRoleType(event.target.value as RoleType)}
          >
            {ROLE_TYPES.map((value) => (
              <option key={value} value={value}>
                {t(`roleTypes.${value}`)}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("groupLabel")}
            value={groupId}
            onChange={(event) => setGroupId(event.target.value)}
          >
            <option value="">{t("groupAuto")}</option>
            {groups.map((group) => (
              <option key={group.id} value={group.id}>
                {group.name}
              </option>
            ))}
          </SelectField>
          <SelectField
            label={t("scopeLevelLabel")}
            value={scopeLevel}
            onChange={(event) => setScopeLevel(event.target.value as RoleScopeLevel)}
          >
            {SCOPE_LEVELS.map((value) => (
              <option key={value} value={value}>
                {t(`scopeLevels.${value}`)}
              </option>
            ))}
          </SelectField>
        </div>

        <div className="grid gap-2 sm:grid-cols-3">
          <label className="flex items-center gap-2 rounded-lg border border-line px-3 py-2.5 text-sm text-ink">
            <input
              type="checkbox"
              checked={isLeadership}
              onChange={(event) => setIsLeadership(event.target.checked)}
            />
            <span>{t("leadershipLabel")}</span>
          </label>
          <label className="flex items-center gap-2 rounded-lg border border-line px-3 py-2.5 text-sm text-ink">
            <input
              type="checkbox"
              checked={grantsBureau}
              onChange={(event) => setGrantsBureau(event.target.checked)}
            />
            <span>{t("bureauLabel")}</span>
          </label>
          <label className="flex items-center gap-2 rounded-lg border border-line px-3 py-2.5 text-sm text-ink">
            <input
              type="checkbox"
              checked={canBePm}
              onChange={(event) => setCanBePm(event.target.checked)}
            />
            <span>{t("pmLabel")}</span>
          </label>
        </div>

        {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
        <div className="flex flex-wrap gap-2">
          <Button type="submit" loading={save.isPending}>
            {isEdit ? t("save") : t("create")}
          </Button>
          <Button type="button" variant="secondary" onClick={onDone}>
            <X className="size-4" aria-hidden="true" />
            {t("cancel")}
          </Button>
        </div>
      </form>
    </Card>
  );
}
