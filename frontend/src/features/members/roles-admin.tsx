"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Pencil, Plus, Search, ShieldCheck, Trash2, X } from "lucide-react";
import { useTranslations } from "next-intl";
import { useEffect, useMemo, useRef, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { DataTable, type Column } from "@/components/ui/data-table";
import { EmptyState } from "@/components/ui/empty-state";
import { LoadError } from "@/components/ui/load-error";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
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

const ROLE_SCOPES: RoleScope[] = ["club", "technical"];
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
      <PageShell>
        <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("intro")} />
        <Card>
          <LinesPlaceholder lines={6} />
        </Card>
      </PageShell>
    );
  }

  if (!canManage) {
    return (
      <PageShell>
        <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("intro")} />
        <Alert tone="error">{t("notAllowed")}</Alert>
      </PageShell>
    );
  }

  const error = roles.error ?? groups.error;

  return (
    <PageShell>
      <PageHeader eyebrow={t("eyebrow")} title={t("title")} description={t("intro")}>
        {!creating && !editing ? (
          <Button onClick={() => setCreating(true)}>
            <Plus className="size-4" aria-hidden="true" />
            {t("newRole")}
          </Button>
        ) : null}
      </PageHeader>

      {error ? <LoadError error={error} /> : null}

      {creating && groups.data ? <RoleForm groups={groups.data} onDone={() => setCreating(false)} /> : null}

      {editing && groups.data ? (
        <RoleForm key={editing.id} role={editing} groups={groups.data} onDone={() => setEditing(null)} />
      ) : null}

      <section aria-label={t("groupsTitle")}>
        {!groups.data ? (
          <Card>
            <LinesPlaceholder lines={4} />
          </Card>
        ) : (
          <ul className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {groups.data.map((group) => (
              <PermissionGroupCard key={group.id} group={group} />
            ))}
          </ul>
        )}
      </section>

      <Card flush title={t("catalogTitle")}>
        <div className="grid items-end gap-3 border-b border-line px-4 py-4 sm:grid-cols-[minmax(0,1fr)_15rem] sm:px-5">
          <TextField
            label={t("searchLabel")}
            icon={<Search />}
            value={search}
            onChange={(event) => setSearch(event.target.value)}
            placeholder={t("searchPlaceholder")}
          />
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
          <div className="p-4 sm:p-5">
            <LinesPlaceholder lines={5} />
          </div>
        ) : filteredRoles.length === 0 ? (
          <EmptyState icon={<ShieldCheck />} title={t("empty")} className="border-0" />
        ) : (
          <RoleTable
            roles={filteredRoles}
            onEdit={(role) => {
              setCreating(false);
              setEditing(role);
            }}
          />
        )}
      </Card>
    </PageShell>
  );
}

/** One of the groups the roles are bound to: how many permissions it gives, and to whom. */
function PermissionGroupCard({ group }: { group: PermissionGroup }) {
  const t = useTranslations("RolesAdmin");
  return (
    <li className="relative flex flex-col gap-2.5 overflow-hidden rounded-lg border border-line bg-surface p-4 shadow-card sm:p-5">
      <span className="absolute inset-x-0 top-0 h-[3px] bg-navy" aria-hidden="true" />
      <span className="heading flex items-center gap-2.5 text-lg leading-tight font-bold tracking-wide text-navy">
        <ShieldCheck className="size-5 shrink-0" aria-hidden="true" />
        <bdi className="min-w-0 break-words">{group.name}</bdi>
      </span>
      <p className="font-display text-2xl leading-none font-bold text-navy tabular-nums">
        {t("permissionsCount", { count: group.permissions_count })}
      </p>
      <p dir="auto" className="text-sm text-muted rtl:text-right">
        {group.description}
      </p>
      <p className="mt-auto flex flex-wrap gap-1.5 pt-1">
        <Badge tone={group.category === "ranking" ? "strong" : "neutral"}>{t(`groupCategory.${group.category}`)}</Badge>
        {group.grants_django_admin_staff ? <Badge tone="warning">{t("staffAccess")}</Badge> : null}
      </p>
    </li>
  );
}

function RoleTable({ roles, onEdit }: { roles: Role[]; onEdit: (role: Role) => void }) {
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

  const columns: Column<Role>[] = [
    {
      key: "name",
      header: t("roleColumn"),
      cell: (role) => (
        <span className="min-w-0">
          <bdi className="block font-semibold break-words text-navy">{role.name}</bdi>
          {role.code ? (
            <bdi dir="ltr" className="block text-xs break-all text-muted">
              {role.code}
            </bdi>
          ) : null}
        </span>
      ),
    },
    { key: "scope", header: t("scopeLabel"), cell: (role) => t(`scopes.${role.scope}`) },
    { key: "type", header: t("roleTypeLabel"), cell: (role) => t(`roleTypes.${role.role_type}`) },
    {
      key: "group",
      header: t("groupLabel"),
      cell: (role) =>
        role.permission_group ? (
          <Badge tone={role.permission_group.category === "ranking" ? "strong" : "info"}>
            {role.permission_group.name}
          </Badge>
        ) : (
          "—"
        ),
    },
    {
      key: "marks",
      header: t("marksColumn"),
      cell: (role) => (
        <span className="flex flex-wrap gap-1.5 @max-3xl:justify-end">
          {role.is_leadership ? <Badge tone="success">{t("leadershipBadge")}</Badge> : null}
          {role.grants_executive_bureau ? <Badge tone="strong">{t("bureauBadge")}</Badge> : null}
          {role.can_be_project_manager ? <Badge tone="info">{t("pmBadge")}</Badge> : null}
          {role.is_system_seeded ? <Badge>{t("seededBadge")}</Badge> : null}
          {!role.is_leadership &&
          !role.grants_executive_bureau &&
          !role.can_be_project_manager &&
          !role.is_system_seeded
            ? "—"
            : null}
        </span>
      ),
    },
    {
      key: "actions",
      header: t("actionsColumn"),
      hiddenHeader: true,
      cell: (role) => (
        <span className="flex flex-wrap items-center gap-2 @3xl:flex-nowrap @3xl:justify-end">
          {confirmDeleteId === role.id && !role.is_system_seeded ? (
            <>
              <Button variant="primary" size="sm" loading={remove.isPending} onClick={() => remove.mutate(role.id)}>
                {t("confirmDelete")}
              </Button>
              <Button variant="ghost" size="sm" onClick={() => setConfirmDeleteId(null)}>
                {t("cancel")}
              </Button>
            </>
          ) : (
            <>
              {!role.is_system_seeded ? (
                <Button variant="ghost" size="sm" onClick={() => setConfirmDeleteId(role.id)}>
                  <Trash2 className="size-3.5" aria-hidden="true" />
                  {t("delete")}
                </Button>
              ) : null}
              <Button variant="secondary" size="sm" onClick={() => onEdit(role)}>
                <Pencil className="size-3.5" aria-hidden="true" />
                {t("edit")}
              </Button>
            </>
          )}
        </span>
      ),
    },
  ];

  return (
    <>
      {remove.isError ? (
        <div className="px-4 py-3 sm:px-5">
          <Alert tone="error">{errorText(remove.error, tErrors)}</Alert>
        </div>
      ) : null}
      <DataTable
        label={t("catalogTitle")}
        columns={columns}
        rows={roles}
        rowKey={(role) => role.id}
        className="rounded-none border-0 shadow-none"
      />
    </>
  );
}

function RoleForm({ role, groups, onDone }: { role?: Role; groups: PermissionGroup[]; onDone: () => void }) {
  const t = useTranslations("RolesAdmin");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();
  const isEdit = Boolean(role);
  // The form opens above the list: whoever pressed "edit" far down the table is brought to it.
  const place = useRef<HTMLDivElement>(null);
  // (In braces: a recent browser returns a promise here, which an effect must not give back.)
  useEffect(() => {
    place.current?.scrollIntoView?.({ block: "nearest" });
  }, []);

  const [name, setName] = useState(role?.name ?? "");
  const [code, setCode] = useState(role?.code ?? "");
  const [scope, setScope] = useState<RoleScope>(role?.scope ?? "technical");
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
    <div ref={place} className="scroll-mt-20">
      <Card title={isEdit ? t("editRoleTitle") : t("createRoleTitle")}>
        <form onSubmit={submit} className="space-y-5">
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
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
            <SelectField label={t("groupLabel")} value={groupId} onChange={(event) => setGroupId(event.target.value)}>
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
            <label className="flex items-center gap-2.5 rounded-md border border-line bg-canvas px-3 py-2.5 text-sm text-ink has-checked:border-navy">
              <input
                type="checkbox"
                className="size-4 shrink-0 accent-navy"
                checked={isLeadership}
                onChange={(event) => setIsLeadership(event.target.checked)}
              />
              <span>{t("leadershipLabel")}</span>
            </label>
            <label className="flex items-center gap-2.5 rounded-md border border-line bg-canvas px-3 py-2.5 text-sm text-ink has-checked:border-navy">
              <input
                type="checkbox"
                className="size-4 shrink-0 accent-navy"
                checked={grantsBureau}
                onChange={(event) => setGrantsBureau(event.target.checked)}
              />
              <span>{t("bureauLabel")}</span>
            </label>
            <label className="flex items-center gap-2.5 rounded-md border border-line bg-canvas px-3 py-2.5 text-sm text-ink has-checked:border-navy">
              <input
                type="checkbox"
                className="size-4 shrink-0 accent-navy"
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
    </div>
  );
}
