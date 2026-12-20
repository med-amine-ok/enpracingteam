"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  AlertTriangle,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  FolderPlus,
  MailCheck,
  Plus,
  RefreshCw,
  Rocket,
  Sparkles,
  Trash2,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useState } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LoadError } from "@/components/ui/load-error";
import { PageHeader } from "@/components/ui/page-header";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { useMe } from "@/features/auth/use-me";
import { useMembers } from "@/features/members/use-members";
import { refreshWork } from "@/features/work/queries";
import { Link, useRouter } from "@/i18n/navigation";
import { ApiError } from "@/lib/api/errors";
import { errorText } from "@/lib/error-text";
import { cn } from "@/lib/utils";
import {
  checkWizardEmails,
  commitWizardDraft,
  createWizardDraft,
  discardWizardDraft,
  fetchWizardBootstrap,
  fetchWizardDraft,
  fetchWizardDrafts,
  saveWizardStep,
  validateWizardDraft,
  type WizardBootstrap,
  type WizardCheckEmailsResponse,
  type WizardDraft,
  type WizardStepIssue,
  type WizardValidationResponse,
  type WizardWorkflowType,
} from "./wizard-api";

type WizardStepKey =
  "basics" | "org_structure" | "child_departments" | "subsystems" | "roles" | "roster" | "assignments" | "review";

function asWizardStepKey(key: string): WizardStepKey {
  const valid: readonly WizardStepKey[] = [
    "basics",
    "org_structure",
    "child_departments",
    "subsystems",
    "roles",
    "roster",
    "assignments",
    "review",
  ];
  return (valid.includes(key as WizardStepKey) ? key : "basics") as WizardStepKey;
}

type FlatOrgNode = {
  id: number;
  code: string | null;
  name: string;
  type: string;
  parent: number | null;
};

function flattenOrgTree(nodes: Array<Record<string, unknown>>): FlatOrgNode[] {
  const out: FlatOrgNode[] = [];
  function walk(list: Array<Record<string, unknown>>) {
    for (const node of list) {
      out.push({
        id: Number(node.id),
        code: (node.code as string | null) ?? null,
        name: String(node.name ?? ""),
        type: String(node.type ?? ""),
        parent: node.parent == null ? null : Number(node.parent),
      });
      const children = node.children as Array<Record<string, unknown>> | undefined;
      if (Array.isArray(children) && children.length > 0) {
        walk(children);
      }
    }
  }
  walk(nodes);
  return out;
}

const wizardKeys = {
  bootstrap: ["project-wizard-bootstrap"] as const,
  drafts: ["project-wizard-drafts"] as const,
  draft: (id: string) => ["project-wizard-draft", id] as const,
};

/** Hub page (/projects/wizard): start Club or Technical drafts, resume or discard saved drafts. */
export function ProjectWizardHub() {
  const t = useTranslations("Projects");
  const tW = useTranslations("Projects.wizard");
  const tErrors = useTranslations("Errors");
  const router = useRouter();
  const queryClient = useQueryClient();
  const me = useMe();
  const isClubAdmin = Boolean(me.data?.capabilities?.is_club_admin);

  const drafts = useQuery({
    queryKey: wizardKeys.drafts,
    queryFn: () => fetchWizardDrafts(),
    enabled: isClubAdmin,
  });

  const startDraft = useMutation({
    mutationFn: (workflowType: WizardWorkflowType) => createWizardDraft(workflowType),
    onSuccess: async (draft) => {
      await queryClient.invalidateQueries({ queryKey: wizardKeys.drafts });
      router.push(`/projects/wizard/${draft.id}`);
    },
  });

  const removeDraft = useMutation({
    mutationFn: (draftId: string) => discardWizardDraft(draftId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: wizardKeys.drafts }),
  });

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <BackLink href="/projects">{t("backToProjects")}</BackLink>
      <PageHeader eyebrow={tW("eyebrow")} title={tW("hubTitle")} description={tW("hubIntro")} />

      {me.isLoading ? (
        <Card>
          <LinesPlaceholder lines={4} />
        </Card>
      ) : !isClubAdmin ? (
        <Alert tone="info">{tW("notAllowed")}</Alert>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2">
            <Card>
              <div className="space-y-3">
                <Badge tone="neutral">{tW("workflowClub")}</Badge>
                <p className="text-sm text-muted">{tW("hubIntro")}</p>
                <Button
                  type="button"
                  loading={startDraft.isPending && startDraft.variables === "club"}
                  onClick={() => startDraft.mutate("club")}
                >
                  <FolderPlus className="size-4" aria-hidden="true" />
                  {tW("startClub")}
                </Button>
              </div>
            </Card>
            <Card>
              <div className="space-y-3">
                <Badge tone="strong">{tW("workflowTechnical")}</Badge>
                <p className="text-sm text-muted">{tW("hubIntro")}</p>
                <Button
                  type="button"
                  loading={startDraft.isPending && startDraft.variables === "technical"}
                  onClick={() => startDraft.mutate("technical")}
                >
                  <Sparkles className="size-4" aria-hidden="true" />
                  {tW("startTechnical")}
                </Button>
              </div>
            </Card>
          </div>

          {startDraft.isError ? <Alert tone="error">{errorText(startDraft.error, tErrors)}</Alert> : null}
          {removeDraft.isError ? <Alert tone="error">{errorText(removeDraft.error, tErrors)}</Alert> : null}

          <Card title={tW("draftsTitle")}>
            {drafts.isError ? (
              <LoadError error={drafts.error} />
            ) : !drafts.data ? (
              <LinesPlaceholder lines={3} />
            ) : drafts.data.length === 0 ? (
              <p className="text-sm text-muted">{tW("draftsEmpty")}</p>
            ) : (
              <ul className="divide-y divide-line">
                {drafts.data.map((draft) => {
                  const rawPayload = (draft.payload ?? {}) as Record<string, Record<string, unknown> | undefined>;
                  const basics = rawPayload.basics ?? {};
                  const title = String(basics.name || draft.committed_project_name || draft.id.slice(0, 8));
                  return (
                    <li key={draft.id} className="flex flex-wrap items-center justify-between gap-3 py-3">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-medium text-ink">{title}</span>
                          <Badge tone={draft.workflow_type === "technical" ? "strong" : "neutral"}>
                            {draft.workflow_type === "technical" ? tW("workflowTechnical") : tW("workflowClub")}
                          </Badge>
                          <Badge tone={draft.status === "committed" ? "success" : "info"}>
                            {draft.status === "committed"
                              ? tW("statusCommitted")
                              : draft.status === "discarded"
                                ? tW("statusDiscarded")
                                : tW("statusInProgress")}
                          </Badge>
                          <span className="text-xs text-muted">
                            {tW("version", { version: String(draft.version) })}
                          </span>
                        </div>
                        <p className="text-xs text-muted">{draft.created_by_name}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        {draft.status === "committed" && draft.committed_project_id ? (
                          <Link
                            href={`/projects/${draft.committed_project_id}`}
                            className={buttonClassName("primary", "sm")}
                          >
                            {tW("openProject")}
                          </Link>
                        ) : (
                          <>
                            <Link href={`/projects/wizard/${draft.id}`} className={buttonClassName("primary", "sm")}>
                              {tW("resume")}
                            </Link>
                            <Button
                              type="button"
                              variant="ghost"
                              size="sm"
                              disabled={removeDraft.isPending}
                              onClick={() => removeDraft.mutate(draft.id)}
                            >
                              <Trash2 className="size-4" aria-hidden="true" />
                              {tW("discard")}
                            </Button>
                          </>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>
        </>
      )}
    </div>
  );
}

/** Resumable step-by-step wizard editor (/projects/wizard/[draftId]). */
export function ProjectWizardEditor() {
  const t = useTranslations("Projects");
  const tW = useTranslations("Projects.wizard");
  const { draftId } = useParams<{ draftId: string }>();
  const me = useMe();
  const isClubAdmin = Boolean(me.data?.capabilities?.is_club_admin);

  const bootstrap = useQuery({
    queryKey: wizardKeys.bootstrap,
    queryFn: fetchWizardBootstrap,
    enabled: isClubAdmin,
    staleTime: 5 * 60_000,
  });
  const draft = useQuery({
    queryKey: wizardKeys.draft(draftId),
    queryFn: () => fetchWizardDraft(draftId),
    enabled: isClubAdmin && Boolean(draftId),
  });
  const members = useMembers(isClubAdmin);

  if (me.isLoading) {
    return (
      <div className="mx-auto max-w-5xl">
        <Card>
          <LinesPlaceholder lines={6} />
        </Card>
      </div>
    );
  }
  if (!isClubAdmin) {
    return (
      <div className="mx-auto max-w-5xl space-y-4">
        <BackLink href="/projects">{t("backToProjects")}</BackLink>
        <Alert tone="info">{tW("notAllowed")}</Alert>
      </div>
    );
  }
  if (bootstrap.isError || draft.isError || members.isError) {
    return (
      <div className="mx-auto max-w-5xl space-y-4">
        <BackLink href="/projects/wizard">{tW("hubTitle")}</BackLink>
        <LoadError error={bootstrap.error ?? draft.error ?? members.error} />
      </div>
    );
  }
  if (!bootstrap.data || !draft.data || !members.data) {
    return (
      <div className="mx-auto max-w-5xl space-y-4">
        <BackLink href="/projects/wizard">{tW("hubTitle")}</BackLink>
        <Card>
          <LinesPlaceholder lines={6} />
        </Card>
      </div>
    );
  }

  return (
    <WizardStepRunner
      key={draft.data.id}
      initialDraft={draft.data}
      bootstrap={bootstrap.data}
      allMembers={members.data}
    />
  );
}

function WizardStepRunner({
  initialDraft,
  bootstrap,
  allMembers,
}: {
  initialDraft: WizardDraft;
  bootstrap: WizardBootstrap;
  allMembers: Array<{ id: number; first_name: string; last_name: string; status: string }>;
}) {
  const t = useTranslations("Projects");
  const tWork = useTranslations("Work");
  const tW = useTranslations("Projects.wizard");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();

  const [draft, setDraft] = useState<WizardDraft>(initialDraft);
  const steps: WizardStepKey[] = [...draft.allowed_steps.map(asWizardStepKey), "review"];
  const [stepIndex, setStepIndex] = useState(() => {
    const idx = steps.indexOf(asWizardStepKey(initialDraft.current_step));
    return idx >= 0 ? idx : 0;
  });
  const [stepErrors, setStepErrors] = useState<WizardStepIssue[]>([]);
  const [conflictVersion, setConflictVersion] = useState<number | null>(null);
  const [emailCheck, setEmailCheck] = useState<WizardCheckEmailsResponse | null>(null);
  const [validation, setValidation] = useState<WizardValidationResponse | null>(null);
  const [commitReceipt, setCommitReceipt] = useState<{ projectId: number; name: string } | null>(
    initialDraft.committed_project_id
      ? { projectId: initialDraft.committed_project_id, name: initialDraft.committed_project_name ?? "" }
      : null,
  );
  const [targetStatus, setTargetStatus] = useState<"active" | "planned">("active");
  const [sendInvites, setSendInvites] = useState(true);
  const [idempotencyKey] = useState(() => `wiz-${initialDraft.id}-${Date.now()}`);

  const flatUnits = flattenOrgTree(bootstrap.org_units);
  const payload = draft.payload as Record<string, Record<string, unknown>>;

  // Local step forms hydrated from draft.payload
  const [basics, setBasics] = useState<Record<string, unknown>>(() => ({
    name: "",
    code: "",
    key: "",
    category: draft.workflow_type === "technical" ? "complementary_competition" : "club_project",
    parent_project_id: null,
    season_id: bootstrap.seasons[0]?.id ?? null,
    start_date: "",
    end_date: "",
    description: "",
    ...(payload.basics ?? {}),
  }));

  const [orgStep, setOrgStep] = useState<Record<string, unknown>>(() => ({
    mode: "existing",
    existing_org_unit_id: null,
    new_org_unit: {
      temp_id: "tmp-org-1",
      name: "",
      short_name: "",
      type: draft.workflow_type === "technical" ? "technical_team" : "club_pole",
      parent_id: bootstrap.defaults.project_department_id,
    },
    participating_org_unit_ids: [],
    ...(payload.org_structure ?? {}),
  }));

  const [childDeptsStep, setChildDeptsStep] = useState<{
    existing_org_unit_ids: number[];
    new_departments: Array<{ temp_id: string; name: string; short_name?: string }>;
  }>(() => ({
    existing_org_unit_ids: (payload.child_departments?.existing_org_unit_ids as number[]) ?? [],
    new_departments:
      (payload.child_departments?.new_departments as Array<{
        temp_id: string;
        name: string;
        short_name?: string;
      }>) ?? [],
  }));
  const [newDeptName, setNewDeptName] = useState("");

  const [subsStep, setSubsStep] = useState<{
    clones: Array<{ source_project_id: number; code_prefix?: string }>;
    new_subsystems: Array<{
      temp_id: string;
      name: string;
      org_unit_ref: number | string;
      parent_subsystem_ref?: string;
    }>;
  }>(() => ({
    clones: (payload.subsystems?.clones as Array<{ source_project_id: number; code_prefix?: string }>) ?? [],
    new_subsystems:
      (payload.subsystems?.new_subsystems as Array<{
        temp_id: string;
        name: string;
        org_unit_ref: number | string;
        parent_subsystem_ref?: string;
      }>) ?? [],
  }));
  const [newSubName, setNewSubName] = useState("");
  const [newSubDept, setNewSubDept] = useState("");
  const [newSubParent, setNewSubParent] = useState("");

  const [rolesStep, setRolesStep] = useState<{
    selected_role_ids: number[];
    new_roles: Array<{
      temp_id: string;
      name: string;
      permission_group_id: number;
      can_be_project_manager: boolean;
      is_project_specific: boolean;
    }>;
  }>(() => ({
    selected_role_ids: (payload.roles?.selected_role_ids as number[]) ?? [],
    new_roles:
      (payload.roles?.new_roles as Array<{
        temp_id: string;
        name: string;
        permission_group_id: number;
        can_be_project_manager: boolean;
        is_project_specific: boolean;
      }>) ?? [],
  }));
  const [newRoleName, setNewRoleName] = useState("");
  const [newRoleGroup, setNewRoleGroup] = useState(
    String(
      bootstrap.permission_groups.find((g) => g.name === "Members")?.id ?? bootstrap.permission_groups[0]?.id ?? "",
    ),
  );
  const [newRoleCanPm, setNewRoleCanPm] = useState(false);

  const [rosterStep, setRosterStep] = useState<{
    existing_member_ids: number[];
    new_members: Array<{ temp_id: string; first_name: string; last_name: string; email: string }>;
  }>(() => ({
    existing_member_ids: (payload.roster?.existing_member_ids as number[]) ?? [],
    new_members:
      (payload.roster?.new_members as Array<{
        temp_id: string;
        first_name: string;
        last_name: string;
        email: string;
      }>) ?? [],
  }));
  const [invFirst, setInvFirst] = useState("");
  const [invLast, setInvLast] = useState("");
  const [invEmail, setInvEmail] = useState("");

  const [assignStep, setAssignStep] = useState<{
    project_manager_ref: number | string | null;
    org_memberships: Array<{ member_ref: number | string; org_unit_ref: number | string; role_ref: number | string }>;
    project_members: Array<{ member_ref: number | string; role_ref?: number | string; scope_type: string }>;
    subsystem_assignments: Array<{ member_ref: number | string; subsystem_ref: string; member_level: string }>;
  }>(() => ({
    project_manager_ref: (payload.assignments?.project_manager_ref as number | string | null) ?? null,
    org_memberships:
      (payload.assignments?.org_memberships as Array<{
        member_ref: number | string;
        org_unit_ref: number | string;
        role_ref: number | string;
      }>) ?? [],
    project_members:
      (payload.assignments?.project_members as Array<{
        member_ref: number | string;
        role_ref?: number | string;
        scope_type: string;
      }>) ?? [],
    subsystem_assignments:
      (payload.assignments?.subsystem_assignments as Array<{
        member_ref: number | string;
        subsystem_ref: string;
        member_level: string;
      }>) ?? [],
  }));

  const currentStepKey: WizardStepKey = steps[Math.min(stepIndex, steps.length - 1)] ?? "basics";

  function stepDataFor(key: string): Record<string, unknown> {
    switch (key) {
      case "basics":
        return {
          ...basics,
          start_date: basics.start_date || null,
          end_date: basics.end_date || null,
          parent_project_id: basics.parent_project_id ? Number(basics.parent_project_id) : null,
          season_id: basics.season_id ? Number(basics.season_id) : null,
        };
      case "org_structure":
        return orgStep;
      case "child_departments":
        return childDeptsStep;
      case "subsystems":
        return subsStep;
      case "roles":
        return rolesStep;
      case "roster":
        return rosterStep;
      case "assignments":
        return assignStep;
      default:
        return {};
    }
  }

  const saveStepMutation = useMutation({
    mutationFn: ({ stepKey, data }: { stepKey: string; data: Record<string, unknown> }) =>
      saveWizardStep(draft.id, stepKey, draft.version, data),
    onSuccess: (res) => {
      setConflictVersion(null);
      setDraft(res.draft);
      setStepErrors(res.step_errors);
      const nextSteps = [...res.draft.allowed_steps, "review"];
      if (res.step_errors.length === 0 && stepIndex + 1 < nextSteps.length) {
        setStepIndex(stepIndex + 1);
      }
    },
    onError: (err) => {
      if (err instanceof ApiError && err.status === 409 && err.body && typeof err.body === "object") {
        const current = (err.body as { current_version?: number }).current_version ?? null;
        setConflictVersion(current);
      }
    },
  });

  const reloadDraftMutation = useMutation({
    mutationFn: () => fetchWizardDraft(draft.id),
    onSuccess: (fresh) => {
      setDraft(fresh);
      setConflictVersion(null);
    },
  });

  const emailCheckMutation = useMutation({
    mutationFn: () =>
      checkWizardEmails(
        draft.id,
        rosterStep.new_members.map((m) => m.email),
      ),
    onSuccess: (res) => setEmailCheck(res),
  });

  const validateMutation = useMutation({
    mutationFn: () => validateWizardDraft(draft.id),
    onSuccess: (res) => setValidation(res),
  });

  const commitMutation = useMutation({
    mutationFn: () =>
      commitWizardDraft(draft.id, { target_status: targetStatus, send_invitation_emails: sendInvites }, idempotencyKey),
    onSuccess: async (res) => {
      setCommitReceipt({ projectId: res.project.id, name: res.project.name });
      await refreshWork(queryClient);
      await queryClient.invalidateQueries({ queryKey: wizardKeys.drafts });
    },
    onError: (err) => {
      if (
        err instanceof ApiError &&
        err.status === 400 &&
        err.body &&
        typeof err.body === "object" &&
        "errors" in err.body
      ) {
        setValidation(err.body as unknown as WizardValidationResponse);
      }
    },
  });

  const isTech = draft.workflow_type === "technical";
  const clubUnits = flatUnits.filter((u) => u.type === "club_department" || u.type === "club_pole");
  const techTeamUnits = flatUnits.filter((u) => u.type === "fs_team" || u.type === "technical_team");
  const owningExistingId = orgStep.mode === "existing" ? Number(orgStep.existing_org_unit_id || 0) : 0;
  const existingChildTechDepts = flatUnits.filter(
    (u) => (u.type === "fs_department" || u.type === "technical_department") && u.parent === owningExistingId,
  );
  const availableSubDepts: Array<{ ref: string; label: string }> = [
    ...childDeptsStep.existing_org_unit_ids.map((id) => ({
      ref: String(id),
      label: flatUnits.find((u) => u.id === id)?.name ?? `#${id}`,
    })),
    ...childDeptsStep.new_departments.map((d) => ({ ref: d.temp_id, label: d.name })),
  ];
  const candidatePmChoices: Array<{ ref: string; label: string }> = [
    ...allMembers
      .filter((m) => m.status !== "alumni")
      .map((m) => ({ ref: String(m.id), label: `${m.first_name} ${m.last_name}` })),
    ...rosterStep.new_members.map((m) => ({
      ref: m.temp_id,
      label: `${m.first_name} ${m.last_name} (${m.email})`,
    })),
  ];

  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <BackLink href="/projects/wizard">{tW("hubTitle")}</BackLink>
      <PageHeader
        eyebrow={tW("eyebrow")}
        title={String(basics.name || tW("hubTitle"))}
        description={tW("stepProgress", { current: String(stepIndex + 1), total: String(steps.length) })}
      >
        <Badge tone={isTech ? "strong" : "neutral"}>
          {isTech ? tW("workflowTechnical") : tW("workflowClub")} · {tW("version", { version: String(draft.version) })}
        </Badge>
      </PageHeader>

      <ol className="flex flex-wrap gap-2" aria-label={tW("hubTitle")}>
        {steps.map((sKey, idx) => (
          <li key={sKey}>
            <button
              type="button"
              onClick={() => {
                setStepErrors([]);
                setStepIndex(idx);
              }}
              className={cn(
                "rounded-md border px-3 py-1.5 text-xs font-semibold transition-colors",
                idx === stepIndex
                  ? "border-navy bg-navy text-white"
                  : idx < stepIndex
                    ? "border-line bg-surface text-ink hover:border-navy"
                    : "border-line bg-canvas text-muted hover:text-ink",
              )}
            >
              {idx + 1}. {tW(`steps.${sKey}`)}
            </button>
          </li>
        ))}
      </ol>

      {conflictVersion !== null ? (
        <Alert tone="error">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <span>{tW("conflictBanner", { version: String(conflictVersion) })}</span>
            <Button type="button" size="sm" variant="secondary" onClick={() => reloadDraftMutation.mutate()}>
              <RefreshCw className="size-3.5" aria-hidden="true" />
              {tW("reloadDraft")}
            </Button>
          </div>
        </Alert>
      ) : null}

      {stepErrors.length > 0 ? (
        <Alert tone="error">
          <ul className="list-disc space-y-1 ps-5 text-xs">
            {stepErrors.map((err, i) => (
              <li key={i}>
                <strong>{err.field}:</strong> {err.message}
              </li>
            ))}
          </ul>
        </Alert>
      ) : null}

      {commitReceipt ? (
        <Card>
          <div className="space-y-4">
            <Alert tone="success">
              <div className="flex items-center gap-2">
                <CheckCircle2 className="size-4" aria-hidden="true" />
                <span>{tW("commitSuccess", { name: commitReceipt.name })}</span>
              </div>
            </Alert>
            <Link href={`/projects/${commitReceipt.projectId}`} className={buttonClassName("primary", "md")}>
              {tW("openProject")}
            </Link>
          </div>
        </Card>
      ) : (
        <Card title={tW(`steps.${currentStepKey}`)}>
          {currentStepKey === "basics" ? (
            <div className="grid gap-4 sm:grid-cols-2">
              <div className="sm:col-span-2">
                <TextField
                  label={t("newName")}
                  required
                  value={String(basics.name ?? "")}
                  onChange={(e) => setBasics({ ...basics, name: e.target.value })}
                />
              </div>
              <SelectField
                label={t("newCategory")}
                value={String(basics.category ?? "club_project")}
                onChange={(e) => setBasics({ ...basics, category: e.target.value })}
              >
                <option value="club_project">{tWork("category.club_project")}</option>
                <option value="ic">{tWork("category.ic")}</option>
                <option value="ev">{tWork("category.ev")}</option>
                <option value="complementary_competition">{tWork("category.complementary_competition")}</option>
              </SelectField>
              <SelectField
                label={tW("seasonLabel")}
                value={basics.season_id ? String(basics.season_id) : ""}
                onChange={(e) => setBasics({ ...basics, season_id: e.target.value ? Number(e.target.value) : null })}
              >
                <option value="">{tW("chooseSeason")}</option>
                {bootstrap.seasons.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.label}
                  </option>
                ))}
              </SelectField>
              {basics.category !== "club_project" ? (
                <div className="sm:col-span-2">
                  <SelectField
                    label={tW("parentProgramLabel")}
                    value={basics.parent_project_id ? String(basics.parent_project_id) : ""}
                    onChange={(e) =>
                      setBasics({
                        ...basics,
                        parent_project_id: e.target.value ? Number(e.target.value) : null,
                      })
                    }
                  >
                    <option value="">{tW("noParentProgram")}</option>
                    {bootstrap.technical_programs.map((prog) => (
                      <option key={prog.id} value={prog.id}>
                        {prog.name} ({prog.org_unit__name})
                      </option>
                    ))}
                  </SelectField>
                </div>
              ) : null}
              <TextField
                label={tW("codeLabel")}
                valueDir="ltr"
                value={String(basics.code ?? "")}
                onChange={(e) => setBasics({ ...basics, code: e.target.value })}
              />
              <TextField
                label={t("keyLabel")}
                valueDir="ltr"
                maxLength={10}
                value={String(basics.key ?? "")}
                onChange={(e) => setBasics({ ...basics, key: e.target.value.toUpperCase() })}
              />
              <TextField
                label={t("newStart")}
                type="date"
                value={String(basics.start_date ?? "")}
                onChange={(e) => setBasics({ ...basics, start_date: e.target.value })}
              />
              <TextField
                label={t("newEnd")}
                type="date"
                value={String(basics.end_date ?? "")}
                onChange={(e) => setBasics({ ...basics, end_date: e.target.value })}
              />
            </div>
          ) : null}

          {currentStepKey === "org_structure" ? (
            <div className="space-y-4">
              <div className="flex flex-wrap gap-3">
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="radio"
                    name="org_mode"
                    checked={orgStep.mode === "existing"}
                    onChange={() => setOrgStep({ ...orgStep, mode: "existing" })}
                  />
                  <span>{tW("orgModeExisting")}</span>
                </label>
                <label className="flex items-center gap-2 text-sm">
                  <input
                    type="radio"
                    name="org_mode"
                    checked={orgStep.mode === "new"}
                    onChange={() => setOrgStep({ ...orgStep, mode: "new" })}
                  />
                  <span>{tW("orgModeNew")}</span>
                </label>
              </div>
              {orgStep.mode === "existing" ? (
                <SelectField
                  label={t("newUnit")}
                  value={orgStep.existing_org_unit_id ? String(orgStep.existing_org_unit_id) : ""}
                  onChange={(e) =>
                    setOrgStep({
                      ...orgStep,
                      existing_org_unit_id: e.target.value ? Number(e.target.value) : null,
                    })
                  }
                >
                  <option value="">{t("newChooseUnit")}</option>
                  {(isTech ? techTeamUnits : clubUnits).map((u) => (
                    <option key={u.id} value={u.id}>
                      {u.name}
                    </option>
                  ))}
                </SelectField>
              ) : (
                <div className="grid gap-3 sm:grid-cols-2">
                  <TextField
                    label={tW("newUnitName")}
                    value={String(((orgStep.new_org_unit as Record<string, unknown>) ?? {}).name ?? "")}
                    onChange={(e) =>
                      setOrgStep({
                        ...orgStep,
                        new_org_unit: {
                          ...((orgStep.new_org_unit as Record<string, unknown>) ?? {}),
                          temp_id: "tmp-org-1",
                          type: isTech ? "technical_team" : "club_pole",
                          parent_id: bootstrap.defaults.project_department_id,
                          name: e.target.value,
                        },
                      })
                    }
                  />
                  <TextField
                    label={tW("newUnitShortName")}
                    value={String(((orgStep.new_org_unit as Record<string, unknown>) ?? {}).short_name ?? "")}
                    onChange={(e) =>
                      setOrgStep({
                        ...orgStep,
                        new_org_unit: {
                          ...((orgStep.new_org_unit as Record<string, unknown>) ?? {}),
                          temp_id: "tmp-org-1",
                          type: isTech ? "technical_team" : "club_pole",
                          parent_id: bootstrap.defaults.project_department_id,
                          short_name: e.target.value,
                        },
                      })
                    }
                  />
                </div>
              )}
            </div>
          ) : null}

          {currentStepKey === "child_departments" ? (
            <div className="space-y-4">
              {existingChildTechDepts.length > 0 ? (
                <div className="space-y-2">
                  <p className="text-xs font-semibold text-muted uppercase">{tW("existingChildDepts")}</p>
                  <div className="flex flex-wrap gap-2">
                    {existingChildTechDepts.map((d) => {
                      const checked = childDeptsStep.existing_org_unit_ids.includes(d.id);
                      return (
                        <label
                          key={d.id}
                          className="inline-flex items-center gap-2 rounded-lg border border-line bg-canvas px-3 py-1.5 text-sm"
                        >
                          <input
                            type="checkbox"
                            checked={checked}
                            onChange={() =>
                              setChildDeptsStep({
                                ...childDeptsStep,
                                existing_org_unit_ids: checked
                                  ? childDeptsStep.existing_org_unit_ids.filter((id) => id !== d.id)
                                  : [...childDeptsStep.existing_org_unit_ids, d.id],
                              })
                            }
                          />
                          <span>{d.name}</span>
                        </label>
                      );
                    })}
                  </div>
                </div>
              ) : null}
              <div className="flex flex-wrap items-end gap-2">
                <div className="min-w-60 flex-1">
                  <TextField
                    label={tW("newDeptName")}
                    value={newDeptName}
                    onChange={(e) => setNewDeptName(e.target.value)}
                  />
                </div>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    if (!newDeptName.trim()) return;
                    const tid = `tmp-org-dept-${childDeptsStep.new_departments.length + 1}`;
                    setChildDeptsStep({
                      ...childDeptsStep,
                      new_departments: [...childDeptsStep.new_departments, { temp_id: tid, name: newDeptName.trim() }],
                    });
                    setNewDeptName("");
                  }}
                >
                  <Plus className="size-4" aria-hidden="true" />
                  {tW("addChildDept")}
                </Button>
              </div>
              {childDeptsStep.new_departments.length > 0 ? (
                <ul className="space-y-1 text-sm">
                  {childDeptsStep.new_departments.map((d) => (
                    <li key={d.temp_id} className="flex items-center justify-between rounded-md bg-canvas px-3 py-1.5">
                      <span>{d.name}</span>
                      <button
                        type="button"
                        className="text-xs text-racing hover:underline"
                        onClick={() =>
                          setChildDeptsStep({
                            ...childDeptsStep,
                            new_departments: childDeptsStep.new_departments.filter((x) => x.temp_id !== d.temp_id),
                          })
                        }
                      >
                        {tW("removeItem")}
                      </button>
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : null}

          {currentStepKey === "subsystems" ? (
            <div className="space-y-4">
              <SelectField
                label={tW("blueprintSource")}
                value={subsStep.clones[0]?.source_project_id ? String(subsStep.clones[0].source_project_id) : ""}
                onChange={(e) =>
                  setSubsStep({
                    ...subsStep,
                    clones: e.target.value ? [{ source_project_id: Number(e.target.value) }] : [],
                  })
                }
              >
                <option value="">{tW("noBlueprint")}</option>
                {bootstrap.blueprint_projects.map((bp) => (
                  <option key={bp.id} value={bp.id}>
                    {bp.name} ({bp.org_unit_name})
                  </option>
                ))}
              </SelectField>

              <div className="grid gap-3 sm:grid-cols-3">
                <TextField
                  label={tW("subsystemName")}
                  value={newSubName}
                  onChange={(e) => setNewSubName(e.target.value)}
                />
                <SelectField
                  label={tW("subsystemDept")}
                  value={newSubDept}
                  onChange={(e) => setNewSubDept(e.target.value)}
                >
                  <option value="">{t("newChooseUnit")}</option>
                  {availableSubDepts.map((d) => (
                    <option key={d.ref} value={d.ref}>
                      {d.label}
                    </option>
                  ))}
                </SelectField>
                <SelectField
                  label={tW("subsystemParent")}
                  value={newSubParent}
                  onChange={(e) => setNewSubParent(e.target.value)}
                >
                  <option value="">{tW("noParentSubsystem")}</option>
                  {subsStep.new_subsystems.map((s) => (
                    <option key={s.temp_id} value={s.temp_id}>
                      {s.name}
                    </option>
                  ))}
                </SelectField>
              </div>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => {
                  if (!newSubName.trim() || !newSubDept) return;
                  const tid = `tmp-sub-${subsStep.new_subsystems.length + 1}`;
                  const parsedRef = /^\d+$/.test(newSubDept) ? Number(newSubDept) : newSubDept;
                  setSubsStep({
                    ...subsStep,
                    new_subsystems: [
                      ...subsStep.new_subsystems,
                      {
                        temp_id: tid,
                        name: newSubName.trim(),
                        org_unit_ref: parsedRef,
                        ...(newSubParent ? { parent_subsystem_ref: newSubParent } : {}),
                      },
                    ],
                  });
                  setNewSubName("");
                }}
              >
                <Plus className="size-4" aria-hidden="true" />
                {tW("addSubsystem")}
              </Button>
              {subsStep.new_subsystems.length > 0 ? (
                <ul className="space-y-1 text-sm">
                  {subsStep.new_subsystems.map((s) => (
                    <li key={s.temp_id} className="flex items-center justify-between rounded-md bg-canvas px-3 py-1.5">
                      <span>{s.name}</span>
                      <button
                        type="button"
                        className="text-xs text-racing hover:underline"
                        onClick={() =>
                          setSubsStep({
                            ...subsStep,
                            new_subsystems: subsStep.new_subsystems.filter((x) => x.temp_id !== s.temp_id),
                          })
                        }
                      >
                        {tW("removeItem")}
                      </button>
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : null}

          {currentStepKey === "roles" ? (
            <div className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-2">
                <TextField
                  label={tW("roleName")}
                  value={newRoleName}
                  onChange={(e) => setNewRoleName(e.target.value)}
                />
                <SelectField
                  label={tW("roleGroup")}
                  value={newRoleGroup}
                  onChange={(e) => setNewRoleGroup(e.target.value)}
                >
                  {bootstrap.permission_groups
                    .filter((g) => g.category === "operational")
                    .map((g) => (
                      <option key={g.id} value={g.id}>
                        {g.name}
                      </option>
                    ))}
                </SelectField>
              </div>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={newRoleCanPm} onChange={(e) => setNewRoleCanPm(e.target.checked)} />
                <span>{tW("roleCanPm")}</span>
              </label>
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => {
                  if (!newRoleName.trim() || !newRoleGroup) return;
                  const tid = `tmp-role-${rolesStep.new_roles.length + 1}`;
                  setRolesStep({
                    ...rolesStep,
                    new_roles: [
                      ...rolesStep.new_roles,
                      {
                        temp_id: tid,
                        name: newRoleName.trim(),
                        permission_group_id: Number(newRoleGroup),
                        can_be_project_manager: newRoleCanPm,
                        is_project_specific: true,
                      },
                    ],
                  });
                  setNewRoleName("");
                  setNewRoleCanPm(false);
                }}
              >
                <Plus className="size-4" aria-hidden="true" />
                {tW("addRole")}
              </Button>
              {rolesStep.new_roles.length > 0 ? (
                <ul className="space-y-1 text-sm">
                  {rolesStep.new_roles.map((r) => (
                    <li key={r.temp_id} className="flex items-center justify-between rounded-md bg-canvas px-3 py-1.5">
                      <span>{r.name}</span>
                      <button
                        type="button"
                        className="text-xs text-racing hover:underline"
                        onClick={() =>
                          setRolesStep({
                            ...rolesStep,
                            new_roles: rolesStep.new_roles.filter((x) => x.temp_id !== r.temp_id),
                          })
                        }
                      >
                        {tW("removeItem")}
                      </button>
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>
          ) : null}

          {currentStepKey === "roster" ? (
            <div className="space-y-4">
              <div className="grid gap-3 sm:grid-cols-3">
                <TextField label={tW("firstName")} value={invFirst} onChange={(e) => setInvFirst(e.target.value)} />
                <TextField label={tW("lastName")} value={invLast} onChange={(e) => setInvLast(e.target.value)} />
                <TextField
                  label={tW("email")}
                  type="email"
                  valueDir="ltr"
                  value={invEmail}
                  onChange={(e) => setInvEmail(e.target.value)}
                />
              </div>
              <div className="flex flex-wrap gap-2">
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    if (!invFirst.trim() || !invLast.trim() || !invEmail.trim()) return;
                    const tid = `tmp-mem-${rosterStep.new_members.length + 1}`;
                    setRosterStep({
                      ...rosterStep,
                      new_members: [
                        ...rosterStep.new_members,
                        {
                          temp_id: tid,
                          first_name: invFirst.trim(),
                          last_name: invLast.trim(),
                          email: invEmail.trim().toLowerCase(),
                        },
                      ],
                    });
                    setInvFirst("");
                    setInvLast("");
                    setInvEmail("");
                  }}
                >
                  <Plus className="size-4" aria-hidden="true" />
                  {tW("inviteMember")}
                </Button>
                {rosterStep.new_members.length > 0 ? (
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    loading={emailCheckMutation.isPending}
                    onClick={() => emailCheckMutation.mutate()}
                  >
                    <MailCheck className="size-4" aria-hidden="true" />
                    {tW("checkEmails")}
                  </Button>
                ) : null}
              </div>
              {rosterStep.new_members.length > 0 ? (
                <ul className="space-y-1 text-sm">
                  {rosterStep.new_members.map((m) => {
                    const isExisting = emailCheck?.existing.some((e) => e.email === m.email);
                    const isInvalid = emailCheck?.invalid.includes(m.email);
                    const isAvail = emailCheck?.available.includes(m.email);
                    return (
                      <li
                        key={m.temp_id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-md bg-canvas px-3 py-1.5"
                      >
                        <span>
                          {m.first_name} {m.last_name} ({m.email})
                        </span>
                        <div className="flex items-center gap-2">
                          {isAvail ? <Badge tone="success">{tW("emailAvailable")}</Badge> : null}
                          {isExisting ? <Badge tone="danger">{tW("emailExisting")}</Badge> : null}
                          {isInvalid ? <Badge tone="danger">{tW("emailInvalid")}</Badge> : null}
                          <button
                            type="button"
                            className="text-xs text-racing hover:underline"
                            onClick={() =>
                              setRosterStep({
                                ...rosterStep,
                                new_members: rosterStep.new_members.filter((x) => x.temp_id !== m.temp_id),
                              })
                            }
                          >
                            {tW("removeItem")}
                          </button>
                        </div>
                      </li>
                    );
                  })}
                </ul>
              ) : null}
            </div>
          ) : null}

          {currentStepKey === "assignments" ? (
            <div className="space-y-4">
              <SelectField
                label={tW("mandatoryPm")}
                required
                value={assignStep.project_manager_ref != null ? String(assignStep.project_manager_ref) : ""}
                onChange={(e) => {
                  const val = e.target.value;
                  setAssignStep({
                    ...assignStep,
                    project_manager_ref: val ? (/^\d+$/.test(val) ? Number(val) : val) : null,
                  });
                }}
              >
                <option value="">{tW("choosePm")}</option>
                {candidatePmChoices.map((c) => (
                  <option key={c.ref} value={c.ref}>
                    {c.label}
                  </option>
                ))}
              </SelectField>
            </div>
          ) : null}

          {currentStepKey === "review" ? (
            <div className="space-y-4">
              <Button
                type="button"
                variant="secondary"
                loading={validateMutation.isPending}
                onClick={() => validateMutation.mutate()}
              >
                {tW("validateDraft")}
              </Button>

              {validation ? (
                <div className="space-y-3">
                  {validation.is_valid ? (
                    <Alert tone="success">{tW("validationPassed")}</Alert>
                  ) : (
                    <Alert tone="error">
                      <div className="space-y-2">
                        <p className="font-semibold">{tW("validationFailed")}</p>
                        <ul className="list-disc space-y-1 ps-5 text-xs">
                          {validation.errors.map((e, i) => (
                            <li key={i}>
                              <strong>
                                [{e.step_key}] {e.field}:
                              </strong>{" "}
                              {e.message}
                            </li>
                          ))}
                        </ul>
                      </div>
                    </Alert>
                  )}
                  {validation.warnings.length > 0 ? (
                    <Alert tone="info">
                      <div className="space-y-1">
                        <p className="flex items-center gap-1 font-semibold">
                          <AlertTriangle className="size-4" aria-hidden="true" />
                          {tW("warningsTitle")}
                        </p>
                        <ul className="list-disc ps-5 text-xs">
                          {validation.warnings.map((w, i) => (
                            <li key={i}>{w.message}</li>
                          ))}
                        </ul>
                      </div>
                    </Alert>
                  ) : null}
                </div>
              ) : null}

              <div className="grid gap-3 sm:grid-cols-2">
                <SelectField
                  label={tW("targetStatus")}
                  value={targetStatus}
                  onChange={(e) => setTargetStatus(e.target.value as "active" | "planned")}
                >
                  <option value="active">{tWork("projectStatus.active")}</option>
                  <option value="planned">{tWork("projectStatus.planned")}</option>
                </SelectField>
                <label className="flex items-center gap-2 self-end pb-2 text-sm">
                  <input type="checkbox" checked={sendInvites} onChange={(e) => setSendInvites(e.target.checked)} />
                  <span>{tW("sendInvites")}</span>
                </label>
              </div>

              {commitMutation.isError &&
              !(commitMutation.error instanceof ApiError && commitMutation.error.status === 400) ? (
                <Alert tone="error">{errorText(commitMutation.error, tErrors)}</Alert>
              ) : null}

              <Button type="button" loading={commitMutation.isPending} onClick={() => commitMutation.mutate()}>
                <Rocket className="size-4" aria-hidden="true" />
                {tW("commitAction")}
              </Button>
            </div>
          ) : null}

          {saveStepMutation.isError && conflictVersion === null ? (
            <div className="mt-4">
              <Alert tone="error">{errorText(saveStepMutation.error, tErrors)}</Alert>
            </div>
          ) : null}

          <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
            <Button
              type="button"
              variant="secondary"
              disabled={stepIndex === 0}
              onClick={() => {
                setStepErrors([]);
                setStepIndex(Math.max(0, stepIndex - 1));
              }}
            >
              <ChevronLeft className="size-4" aria-hidden="true" />
              {tW("previous")}
            </Button>
            {currentStepKey !== "review" ? (
              <Button
                type="button"
                loading={saveStepMutation.isPending}
                onClick={() =>
                  saveStepMutation.mutate({
                    stepKey: currentStepKey,
                    data: stepDataFor(currentStepKey),
                  })
                }
              >
                {tW("saveAndNext")}
                <ChevronRight className="size-4" aria-hidden="true" />
              </Button>
            ) : null}
          </div>
        </Card>
      )}
    </div>
  );
}
