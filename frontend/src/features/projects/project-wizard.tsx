"use client";

import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronLeft, ChevronRight, FileClock, FolderPlus, RefreshCw, Sparkles, Trash2 } from "lucide-react";
import { useTranslations } from "next-intl";
import { useParams } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Badge } from "@/components/ui/badge";
import { Button, buttonClassName } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { LoadError } from "@/components/ui/load-error";
import { PageHeader } from "@/components/ui/page-header";
import { PageShell } from "@/components/ui/page-shell";
import type { Member, OrgUnit } from "@/features/members/api";
import { useMembers, useOrgUnits } from "@/features/members/use-members";
import { refreshWork, useProjectCreating } from "@/features/work/queries";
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
import { PendingInputProvider } from "./wizard/pending-input";
import { StepBasics } from "./wizard/step-basics";
import { StepDepartmentRoles } from "./wizard/step-department-roles";
import { StepDepartmentTeam } from "./wizard/step-department-team";
import { StepDepartments } from "./wizard/step-departments";
import { StepMembersAssignments } from "./wizard/step-members-assignments";
import { StepOrgStructure } from "./wizard/step-org-structure";
import { StepReview } from "./wizard/step-review";
import { StepRoles } from "./wizard/step-roles";
import { StepSubsystems } from "./wizard/step-subsystems";
import {
  applyBasics,
  applyDepartments,
  applyRoles,
  applySubsystems,
  asWizardStepKey,
  ensureProgramTeamBoardState,
  flattenOrgTree,
  getAllStagedSubsystems,
  getParticipatingDepartments,
  hydrateWizardState,
  serializeStepPayload,
} from "./wizard/wizard-state";
import type { WizardState, WizardStepKey } from "./wizard/wizard-types";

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
  const creating = useProjectCreating();
  const mayCreate = Boolean(creating.data?.can_create);
  const [discarding, setDiscarding] = useState<string | null>(null);

  const bootstrap = useQuery({
    queryKey: wizardKeys.bootstrap,
    queryFn: fetchWizardBootstrap,
    enabled: mayCreate,
    staleTime: 30_000,
  });
  const rights = bootstrap.data?.rights;
  const drafts = useQuery({
    queryKey: wizardKeys.drafts,
    queryFn: () => fetchWizardDrafts(),
    enabled: mayCreate,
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
    onSuccess: () => {
      setDiscarding(null);
      return queryClient.invalidateQueries({ queryKey: wizardKeys.drafts });
    },
  });

  return (
    <PageShell className="max-w-5xl">
      <BackLink href="/projects">{t("backToProjects")}</BackLink>
      <PageHeader eyebrow={tW("eyebrow")} title={tW("hubTitle")} description={tW("hubIntro")} />

      {creating.isError || bootstrap.isError ? (
        <LoadError error={creating.error ?? bootstrap.error} />
      ) : creating.data && !mayCreate ? (
        <Alert tone="info">{tW("notAllowed")}</Alert>
      ) : !rights ? (
        <Card>
          <LinesPlaceholder lines={4} />
        </Card>
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-2">
            {rights.can_create_club_projects ? (
              <Card className="border-t-[3px] border-t-navy">
                <div className="flex h-full flex-col items-start gap-3">
                  <Badge tone="neutral">{tW("workflowClub")}</Badge>
                  <p className="flex-1 text-sm text-muted">{tW("hubClubCardDesc")}</p>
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
            ) : null}
            {rights.can_create_programs || rights.can_create_parts ? (
              <Card className="border-t-[3px] border-t-racing">
                <div className="flex h-full flex-col items-start gap-3">
                  <Badge tone="strong">{tW("workflowTechnical")}</Badge>
                  <p className="flex-1 text-sm text-muted">
                    {rights.can_create_programs ? tW("hubTechCardDesc") : tW("hubPartCardDesc")}
                  </p>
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
            ) : null}
          </div>

          {startDraft.isError ? <Alert tone="error">{errorText(startDraft.error, tErrors)}</Alert> : null}
          {removeDraft.isError ? <Alert tone="error">{errorText(removeDraft.error, tErrors)}</Alert> : null}

          <Card title={tW("draftsTitle")} flush>
            {drafts.isError ? (
              <div className="p-4 sm:p-5">
                <LoadError error={drafts.error} />
              </div>
            ) : !drafts.data ? (
              <div className="p-4 sm:p-5">
                <LinesPlaceholder lines={3} />
              </div>
            ) : drafts.data.length === 0 ? (
              <EmptyState icon={<FileClock />} title={tW("draftsEmpty")} className="border-0 py-10" />
            ) : (
              <ul className="divide-y divide-line">
                {drafts.data.map((draft) => {
                  const rawPayload = (draft.payload ?? {}) as Record<string, Record<string, unknown> | undefined>;
                  const basics = rawPayload.basics ?? {};
                  const title = String(basics.name || draft.committed_project_name || draft.id.slice(0, 8));
                  return (
                    <li key={draft.id} className="flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-5">
                      <div className="space-y-1">
                        <div className="flex flex-wrap items-center gap-2">
                          <bdi className="font-semibold text-navy">{title}</bdi>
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
                              onClick={() => setDiscarding(draft.id)}
                            >
                              <Trash2 className="size-4" aria-hidden="true" />
                              {tW("discard")}
                            </Button>
                          </>
                        )}
                      </div>
                      {discarding === draft.id ? (
                        <Alert tone="warning" className="w-full">
                          <p>{tW("discardConfirm", { name: title })}</p>
                          <div className="mt-2 flex flex-wrap gap-2">
                            <Button
                              type="button"
                              size="sm"
                              loading={removeDraft.isPending}
                              onClick={() => removeDraft.mutate(draft.id)}
                            >
                              {tW("discardConfirmAction")}
                            </Button>
                            <Button type="button" size="sm" variant="secondary" onClick={() => setDiscarding(null)}>
                              {tW("discardCancel")}
                            </Button>
                          </div>
                        </Alert>
                      ) : null}
                    </li>
                  );
                })}
              </ul>
            )}
          </Card>
        </>
      )}
    </PageShell>
  );
}

/** Resumable step-by-step wizard editor (/projects/wizard/[draftId]). */
export function ProjectWizardEditor() {
  const t = useTranslations("Projects");
  const tW = useTranslations("Projects.wizard");
  const { draftId } = useParams<{ draftId: string }>();
  const creating = useProjectCreating();
  const mayCreate = Boolean(creating.data?.can_create);

  const bootstrap = useQuery({
    queryKey: wizardKeys.bootstrap,
    queryFn: fetchWizardBootstrap,
    enabled: mayCreate,
    staleTime: 30_000,
  });
  const draft = useQuery({
    queryKey: wizardKeys.draft(draftId),
    queryFn: () => fetchWizardDraft(draftId),
    enabled: mayCreate && Boolean(draftId),
    // The editor starts from the draft as the server has it now, never from an older copy.
    gcTime: 0,
  });
  const members = useMembers(mayCreate);
  const orgUnits = useOrgUnits(mayCreate);

  if (creating.isLoading) {
    return (
      <PageShell className="max-w-5xl">
        <Card>
          <LinesPlaceholder lines={6} />
        </Card>
      </PageShell>
    );
  }
  if (creating.data && !mayCreate) {
    return (
      <PageShell className="max-w-5xl">
        <BackLink href="/projects">{t("backToProjects")}</BackLink>
        <Alert tone="info">{tW("notAllowed")}</Alert>
      </PageShell>
    );
  }
  if (creating.isError || bootstrap.isError || draft.isError || members.isError || orgUnits.isError) {
    return (
      <PageShell className="max-w-5xl">
        <BackLink href="/projects/wizard">{tW("hubTitle")}</BackLink>
        <LoadError error={creating.error ?? bootstrap.error ?? draft.error ?? members.error ?? orgUnits.error} />
      </PageShell>
    );
  }
  if (!bootstrap.data || !draft.data || !members.data) {
    return (
      <PageShell className="max-w-5xl">
        <BackLink href="/projects/wizard">{tW("hubTitle")}</BackLink>
        <Card>
          <LinesPlaceholder lines={6} />
        </Card>
      </PageShell>
    );
  }

  return (
    <WizardStepRunner
      key={draft.data.id}
      initialDraft={draft.data}
      bootstrap={bootstrap.data}
      allMembers={members.data}
      allOrgUnits={orgUnits.data ?? []}
    />
  );
}

type SaveAndGo = { stepKeys: WizardStepKey[]; target: WizardStepKey; onlyIfValid: boolean };
type UnsentInput = { text: string; target: WizardStepKey; onlyIfValid: boolean };

/** The steps whose content differs from the saved draft, and the visited step if it was never saved. */
function unsavedSteps(
  steps: WizardStepKey[],
  draft: WizardDraft,
  state: WizardState,
  bootstrap: WizardBootstrap,
  visited?: WizardStepKey,
): WizardStepKey[] {
  const isTech = draft.workflow_type === "technical";
  const saved = hydrateWizardState(draft, bootstrap);
  const payload = (draft.payload ?? {}) as Record<string, unknown>;
  const text = (key: WizardStepKey, from: WizardState) => JSON.stringify(serializeStepPayload(key, from, isTech));
  return steps.filter(
    (key) => key !== "review" && ((key === visited && payload[key] == null) || text(key, state) !== text(key, saved)),
  );
}

function WizardStepRunner({
  initialDraft,
  bootstrap,
  allMembers,
  allOrgUnits,
}: {
  initialDraft: WizardDraft;
  bootstrap: WizardBootstrap;
  allMembers: Member[];
  allOrgUnits: OrgUnit[];
}) {
  const tW = useTranslations("Projects.wizard");
  const tErrors = useTranslations("Errors");
  const queryClient = useQueryClient();

  const [draft, setDraft] = useState<WizardDraft>(initialDraft);
  const [state, setState] = useState<WizardState>(() => hydrateWizardState(initialDraft, bootstrap));

  const isTech = draft.workflow_type === "technical";
  const isPart = isTech && state.basics.hierarchy_role === "part";
  const flatUnits = useMemo(() => flattenOrgTree(bootstrap.org_units), [bootstrap.org_units]);

  // Normalize allowed steps (handle legacy drafts cleanly)
  const steps: WizardStepKey[] = useMemo(() => {
    const normalized: WizardStepKey[] = [];
    for (const rawKey of draft.allowed_steps) {
      const k = asWizardStepKey(rawKey);
      if (!normalized.includes(k)) {
        normalized.push(k);
      }
    }
    normalized.push("review");
    return normalized;
  }, [draft.allowed_steps]);

  const [stepIndex, setStepIndex] = useState(() => {
    const idx = steps.indexOf(asWizardStepKey(initialDraft.current_step));
    return idx >= 0 ? idx : 0;
  });
  const [stepErrors, setStepErrors] = useState<WizardStepIssue[]>([]);
  const [unsentInput, setUnsentInput] = useState<UnsentInput | null>(null);
  const pendingInputs = useRef(new Map<string, string>());
  const [pendingInputApi] = useState(() => ({
    set: (key: string, text: string) => {
      if (text) pendingInputs.current.set(key, text);
      else pendingInputs.current.delete(key);
    },
  }));
  const [conflictVersion, setConflictVersion] = useState<number | null>(null);
  const [emailCheck, setEmailCheck] = useState<WizardCheckEmailsResponse | null>(null);
  const [validation, setValidation] = useState<WizardValidationResponse | null>(null);
  const [commitReceipt, setCommitReceipt] = useState<{ projectId: number; name: string } | null>(
    initialDraft.committed_project_id
      ? { projectId: initialDraft.committed_project_id, name: initialDraft.committed_project_name ?? "" }
      : null,
  );
  const { rights } = bootstrap;
  // The Board names the manager of a club project; a team's leader names the manager of its Parts.
  const canNameManager =
    rights.can_create_units || (initialDraft.workflow_type === "technical" && rights.can_name_manager);
  const [targetStatus, setTargetStatus] = useState<"active" | "planned">(canNameManager ? "active" : "planned");
  const [sendInvites, setSendInvites] = useState(true);
  const [idempotencyKey] = useState(() => `wiz-${initialDraft.id}-${Date.now()}`);

  const currentStepKey: WizardStepKey = steps[Math.min(stepIndex, steps.length - 1)] ?? "basics";
  const participatingDepts = useMemo(
    () => getParticipatingDepartments(state, flatUnits, isTech),
    [flatUnits, isTech, state],
  );
  const allSubsystems = useMemo(() => getAllStagedSubsystems(state, bootstrap), [bootstrap, state]);

  const validateMutation = useMutation({
    mutationFn: (status: "active" | "planned") => validateWizardDraft(draft.id, status),
    onSuccess: (res) => setValidation(res),
  });

  const saveMutation = useMutation({
    mutationFn: async ({ stepKeys }: SaveAndGo) => {
      let latest = draft;
      let errors: WizardStepIssue[] = [];
      for (const stepKey of stepKeys) {
        const res = await saveWizardStep(
          latest.id,
          stepKey,
          latest.version,
          serializeStepPayload(stepKey, state, isTech),
        );
        latest = res.draft;
        setDraft(latest);
        errors = res.step_errors;
      }
      return { draft: latest, errors };
    },
    onSuccess: (res, { target, onlyIfValid }) => {
      setConflictVersion(null);
      // Take the draft as the server keeps it: it drops what no longer fits (a removed department's roles, …).
      setState(hydrateWizardState(res.draft, bootstrap));
      if (onlyIfValid && res.errors.length > 0) {
        setStepErrors(res.errors);
      } else {
        showStep(target);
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
      setState(hydrateWizardState(fresh, bootstrap));
      setConflictVersion(null);
    },
  });

  const emailCheckMutation = useMutation({
    mutationFn: (emails: string[]) => checkWizardEmails(draft.id, emails),
    onSuccess: (res) => setEmailCheck(res),
  });

  const commitMutation = useMutation({
    mutationFn: () =>
      commitWizardDraft(draft.id, { target_status: targetStatus, send_invitation_emails: sendInvites }, idempotencyKey),
    onSuccess: async (res) => {
      setCommitReceipt({ projectId: res.project.id, name: res.project.name });
      await refreshWork(queryClient);
      // The new project, unit and people are choices for the next one.
      await Promise.all(
        [wizardKeys.drafts, wizardKeys.bootstrap, ["members"], ["org-units"]].map((queryKey) =>
          queryClient.invalidateQueries({ queryKey }),
        ),
      );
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

  function showStep(target: WizardStepKey) {
    const idx = steps.indexOf(target);
    if (idx < 0) return;
    setStepErrors([]);
    setUnsentInput(null);
    setStepIndex(idx);
    if (target === "review") {
      validateMutation.mutate(targetStatus);
    }
  }

  /** Leave the current step: what changed is saved first, and "Next" also needs the step to be right. */
  function leaveStep(target: WizardStepKey, { onlyIfValid = false, dropInput = false } = {}) {
    if (saveMutation.isPending) return;
    const typed = [...pendingInputs.current.values()].filter(Boolean);
    if (typed.length > 0 && !dropInput) {
      setUnsentInput({ text: typed.join(", "), target, onlyIfValid });
      return;
    }
    const stepKeys = unsavedSteps(steps, draft, state, bootstrap, currentStepKey);
    // The answer to the last save carries the errors to show, so "Next" ends with the step on screen.
    if (onlyIfValid && stepKeys.at(-1) !== currentStepKey) {
      stepKeys.push(currentStepKey);
    }
    if (stepKeys.length === 0) {
      showStep(target);
    } else {
      saveMutation.mutate({ stepKeys, target, onlyIfValid });
    }
  }

  // Leaving the page through the menu saves too; closing the tab asks first.
  const latest = useRef({ draft, state, currentStepKey, settled: false });
  useEffect(() => {
    latest.current = {
      draft,
      state,
      currentStepKey,
      settled: commitReceipt !== null || conflictVersion !== null || saveMutation.isPending,
    };
  });
  useEffect(() => {
    const inputs = pendingInputs.current;
    const unsaved = () => {
      const now = latest.current;
      if (now.settled) return [];
      return unsavedSteps(steps, now.draft, now.state, bootstrap);
    };
    const warn = (event: BeforeUnloadEvent) => {
      if (unsaved().length > 0 || [...inputs.values()].some(Boolean)) {
        event.preventDefault();
      }
    };
    window.addEventListener("beforeunload", warn);
    return () => {
      window.removeEventListener("beforeunload", warn);
      const stepKeys = unsaved();
      const { draft: last, state: lastState } = latest.current;
      void (async () => {
        let version = last.version;
        for (const stepKey of stepKeys) {
          const data = serializeStepPayload(stepKey, lastState, last.workflow_type === "technical");
          version = (await saveWizardStep(last.id, stepKey, version, data)).draft.version;
        }
      })().catch(() => undefined);
    };
    // Only on leaving the page: the ref holds the latest draft.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const saving = saveMutation.isPending;

  // A new step, or what is wrong with this one, starts at the top: the button that leads there is at the bottom.
  const top = useRef<HTMLDivElement>(null);
  const shown = useRef({ stepIndex, stepErrors, unsentInput });
  useEffect(() => {
    const before = shown.current;
    shown.current = { stepIndex, stepErrors, unsentInput };
    if (
      before.stepIndex !== stepIndex ||
      (stepErrors !== before.stepErrors && stepErrors.length > 0) ||
      (unsentInput && !before.unsentInput)
    ) {
      top.current?.scrollIntoView?.({ block: "start" });
    }
  }, [stepIndex, stepErrors, unsentInput]);

  return (
    <div ref={top} className="mx-auto w-full max-w-5xl scroll-mt-24 space-y-5">
      <BackLink href="/projects/wizard">{tW("hubTitle")}</BackLink>
      <PageHeader
        eyebrow={tW("eyebrow")}
        title={state.basics.name.trim() || tW("hubTitle")}
        description={tW("stepProgress", { current: String(stepIndex + 1), total: String(steps.length) })}
      >
        <Badge tone={isTech ? "strong" : "neutral"}>
          {isTech ? tW("workflowTechnical") : tW("workflowClub")} · {tW("version", { version: String(draft.version) })}
        </Badge>
      </PageHeader>

      {/* One slanted light per step: red for the one shown, night blue for those before it. */}
      <ol className="flex gap-1 sm:flex-wrap sm:gap-x-1.5 sm:gap-y-2" aria-label={tW("hubTitle")}>
        {steps.map((sKey, idx) => (
          <li key={sKey} className="min-w-0 flex-1 sm:basis-28">
            <button
              type="button"
              disabled={saving}
              aria-current={idx === stepIndex ? "step" : undefined}
              onClick={() => (idx === stepIndex ? undefined : leaveStep(sKey))}
              className={cn(
                "group flex h-full w-full flex-col gap-2 rounded px-1 py-1.5 text-start text-xs leading-snug font-semibold transition-colors max-sm:min-h-11 max-sm:justify-center",
                idx === stepIndex ? "text-navy" : idx < stepIndex ? "text-ink" : "text-muted hover:text-ink",
              )}
            >
              <span
                className={cn(
                  "h-2 w-full -skew-x-[18deg] transition-colors rtl:skew-x-[18deg]",
                  idx === stepIndex
                    ? "bg-racing"
                    : idx < stepIndex
                      ? "bg-navy group-hover:bg-navy-700"
                      : "bg-line group-hover:bg-subtle",
                )}
                aria-hidden="true"
              />
              {/* On a phone, the lights only: the title of the card says which step this is. */}
              <span className="max-sm:sr-only">
                {idx + 1}. {tW(`steps.${sKey}`)}
              </span>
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
              <li key={i}>{err.message}</li>
            ))}
          </ul>
        </Alert>
      ) : null}

      {unsentInput ? (
        <Alert tone="warning">
          <p>{tW("unsentInput", { text: unsentInput.text })}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            <Button type="button" size="sm" variant="secondary" onClick={() => setUnsentInput(null)}>
              {tW("unsentInputStay")}
            </Button>
            <Button
              type="button"
              size="sm"
              variant="ghost"
              onClick={() => {
                setUnsentInput(null);
                leaveStep(unsentInput.target, { onlyIfValid: unsentInput.onlyIfValid, dropInput: true });
              }}
            >
              {tW("unsentInputLeave")}
            </Button>
          </div>
        </Alert>
      ) : null}

      {commitReceipt ? (
        <Card>
          <div className="space-y-4">
            <Alert tone="success">{tW("commitSuccess", { name: commitReceipt.name })}</Alert>
            <Link href={`/projects/${commitReceipt.projectId}`} className={buttonClassName("primary", "md")}>
              {tW("openProject")}
            </Link>
          </div>
        </Card>
      ) : (
        <Card title={tW(`steps.${currentStepKey}`)}>
          <PendingInputProvider value={pendingInputApi}>
            <fieldset disabled={saving} className="min-w-0">
              {currentStepKey === "basics" ? (
                <StepBasics
                  isTech={isTech}
                  basics={state.basics}
                  bootstrap={bootstrap}
                  onChange={(nextBasics) => setState(applyBasics(state, nextBasics, bootstrap))}
                />
              ) : null}

              {currentStepKey === "org_structure" ? (
                <StepOrgStructure
                  isTech={isTech}
                  basics={state.basics}
                  orgStep={state.org_structure}
                  bootstrap={bootstrap}
                  flatUnits={flatUnits}
                  onChange={(nextOrg) =>
                    setState(
                      ensureProgramTeamBoardState(
                        {
                          ...state,
                          org_structure: nextOrg,
                          // Immediately clear existing child departments in local state when switching to mode='new'
                          child_departments:
                            nextOrg.mode === "new"
                              ? { ...state.child_departments, existing_org_unit_ids: [] }
                              : state.child_departments,
                        },
                        bootstrap,
                        isTech,
                        false,
                      ),
                    )
                  }
                />
              ) : null}

              {currentStepKey === "child_departments" ? (
                <StepDepartments
                  basics={state.basics}
                  orgStep={state.org_structure}
                  childDeptsStep={state.child_departments}
                  bootstrap={bootstrap}
                  flatUnits={flatUnits}
                  onChange={(nextDepts) => setState(applyDepartments(state, nextDepts, bootstrap))}
                />
              ) : null}

              {currentStepKey === "subsystems" ? (
                <StepSubsystems
                  basics={state.basics}
                  orgStep={state.org_structure}
                  subsStep={state.subsystems}
                  bootstrap={bootstrap}
                  participatingDepts={participatingDepts}
                  allSubsystems={allSubsystems}
                  onChange={(nextSubs) => setState(applySubsystems(state, nextSubs))}
                />
              ) : null}

              {currentStepKey === "roles" && isTech ? (
                <StepDepartmentRoles
                  rolesStep={state.roles}
                  bootstrap={bootstrap}
                  isPart={isPart}
                  participatingDepts={participatingDepts}
                  onChange={(nextRoles) => setState(applyRoles(state, nextRoles))}
                  onAddTeamManager={() => setState(ensureProgramTeamBoardState(state, bootstrap, true, true))}
                />
              ) : null}

              {currentStepKey === "roles" && !isTech ? (
                <StepRoles
                  orgStep={state.org_structure}
                  rolesStep={state.roles}
                  bootstrap={bootstrap}
                  participatingDepts={participatingDepts}
                  onChange={(nextRoles) => setState(applyRoles(state, nextRoles))}
                />
              ) : null}

              {currentStepKey === "members_assignments" && isTech ? (
                <StepDepartmentTeam
                  state={state}
                  bootstrap={bootstrap}
                  allMembers={allMembers}
                  canNameManager={canNameManager}
                  participatingDepts={participatingDepts}
                  allSubsystems={allSubsystems}
                  emailCheck={emailCheck}
                  checkingEmails={emailCheckMutation.isPending}
                  onCheckEmails={(emails) => emailCheckMutation.mutate(emails)}
                  onChange={(nextMa) => setState({ ...state, members_assignments: nextMa })}
                />
              ) : null}

              {currentStepKey === "members_assignments" && !isTech ? (
                <StepMembersAssignments
                  state={state}
                  bootstrap={bootstrap}
                  allMembers={allMembers}
                  allOrgUnits={allOrgUnits}
                  canNameManager={canNameManager}
                  participatingDepts={participatingDepts}
                  emailCheck={emailCheck}
                  checkingEmails={emailCheckMutation.isPending}
                  onCheckEmails={(emails) => emailCheckMutation.mutate(emails)}
                  onChange={(nextMa) => setState({ ...state, members_assignments: nextMa })}
                />
              ) : null}

              {currentStepKey === "review" ? (
                <StepReview
                  validation={validation}
                  validating={validateMutation.isPending}
                  targetStatus={targetStatus}
                  sendInvites={sendInvites}
                  committing={commitMutation.isPending}
                  commitError={commitMutation.error}
                  canLaunch={canNameManager}
                  onValidate={() => validateMutation.mutate(targetStatus)}
                  onChangeTargetStatus={(next) => {
                    setTargetStatus(next);
                    validateMutation.mutate(next);
                  }}
                  onChangeSendInvites={setSendInvites}
                  onCommit={() => commitMutation.mutate()}
                  onJumpToStep={(target) => leaveStep(target)}
                />
              ) : null}

              {saveMutation.isError && conflictVersion === null ? (
                <div className="mt-4">
                  <Alert tone="error">{errorText(saveMutation.error, tErrors)}</Alert>
                </div>
              ) : null}

              <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t border-line pt-4">
                <Button
                  type="button"
                  variant="secondary"
                  disabled={stepIndex === 0}
                  onClick={() => leaveStep(steps[Math.max(0, stepIndex - 1)])}
                >
                  <ChevronLeft className="size-4 rtl:rotate-180" aria-hidden="true" />
                  {tW("previous")}
                </Button>
                {currentStepKey !== "review" ? (
                  <Button
                    type="button"
                    loading={saveMutation.isPending}
                    onClick={() => leaveStep(steps[stepIndex + 1], { onlyIfValid: true })}
                  >
                    {tW("saveAndNext")}
                    <ChevronRight className="size-4 rtl:rotate-180" aria-hidden="true" />
                  </Button>
                ) : null}
              </div>
            </fieldset>
          </PendingInputProvider>
        </Card>
      )}
    </div>
  );
}
