"use client";

import {
  ArrowDown,
  ArrowUp,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  Layers,
  Plus,
  Settings2,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { useTranslations } from "next-intl";
import { useMemo, useState } from "react";
import { Alert } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import { subsystemLabel } from "@/features/subsystems/subsystem-label";
import type { WizardBootstrap, WizardExistingSubsystem } from "../wizard-api";
import { usePendingInput } from "./pending-input";
import {
  defaultLifecycleSpec,
  subsystemNameTaken,
  type ParticipatingDeptOption,
  type UnifiedSubsystemOption,
} from "./wizard-state";
import {
  nextTempId,
  type BasicsState,
  type NewSubsystemSpec,
  type OrgRef,
  type OrgStructureState,
  type StagedLifecycleSpec,
  type SubsystemsState,
} from "./wizard-types";

type StepSubsystemsProps = {
  basics: BasicsState;
  orgStep: OrgStructureState;
  subsStep: SubsystemsState;
  bootstrap: WizardBootstrap;
  participatingDepts: ParticipatingDeptOption[];
  allSubsystems: UnifiedSubsystemOption[];
  onChange: (next: SubsystemsState) => void;
};

export function StepSubsystems({
  basics,
  orgStep,
  subsStep,
  bootstrap,
  participatingDepts,
  allSubsystems,
  onChange,
}: StepSubsystemsProps) {
  const t = useTranslations("Projects");
  const tW = useTranslations("Projects.wizard");

  const [newSubName, setNewSubName] = useState("");
  const [newSubDept, setNewSubDept] = useState("");
  usePendingInput(newSubName);
  const newNameTaken =
    Boolean(newSubName.trim() && newSubDept) && subsystemNameTaken(allSubsystems, newSubDept, newSubName);
  const [newSubParent, setNewSubParent] = useState("");
  const [expandedLifecycleId, setExpandedLifecycleId] = useState<string | null>(null);
  const [showCrossProjectCopy, setShowCrossProjectCopy] = useState(false);
  const [crossProjectId, setCrossProjectId] = useState("");
  const [crossTargetDept, setCrossTargetDept] = useState("");

  const existingSubById = useMemo(
    () => new Map((bootstrap.existing_subsystems ?? []).map((s) => [s.id, s])),
    [bootstrap.existing_subsystems],
  );
  const deptNameByRef = useMemo(
    () => new Map(participatingDepts.map((d) => [String(d.ref), d.name])),
    [participatingDepts],
  );

  const chosenExistingDeptIds = new Set<number>(
    participatingDepts.filter((d) => !d.is_new && typeof d.ref === "number").map((d) => d.ref as number),
  );

  // Identify projects belonging to the parent Program (the Program itself + its sibling Parts)
  // so blueprints from the same Program family sort first when creating a Part.
  const parentFamilyProjectIds = new Set<number>();
  if (basics.hierarchy_role === "part" && basics.parent_project_id != null) {
    parentFamilyProjectIds.add(basics.parent_project_id);
    for (const tp of bootstrap.technical_projects ?? []) {
      if (tp.parent_project_id === basics.parent_project_id) {
        parentFamilyProjectIds.add(tp.id);
      }
    }
  }

  // Group existing subsystems belonging to the chosen existing child departments
  const existingByDept = new Map<number, WizardExistingSubsystem[]>();
  for (const sub of bootstrap.existing_subsystems ?? []) {
    if (!chosenExistingDeptIds.has(sub.org_unit_id)) continue;
    const list = existingByDept.get(sub.org_unit_id) ?? [];
    list.push(sub);
    existingByDept.set(sub.org_unit_id, list);
  }
  if (parentFamilyProjectIds.size > 0) {
    for (const [deptId, list] of existingByDept.entries()) {
      list.sort((a, b) => {
        const aIn = parentFamilyProjectIds.has(a.project_id) ? 0 : 1;
        const bIn = parentFamilyProjectIds.has(b.project_id) ? 0 : 1;
        return aIn - bIn;
      });
      existingByDept.set(deptId, list);
    }
  }

  const selectedSourceIds = new Set(subsStep.selected_existing_subsystems.map((s) => s.source_subsystem_id));

  function toggleExistingSubsystem(sub: WizardExistingSubsystem, targetOrgRef: OrgRef) {
    if (selectedSourceIds.has(sub.id)) {
      const removedRef = `tmp-clone-sub-${sub.id}`;
      onChange({
        selected_existing_subsystems: subsStep.selected_existing_subsystems.filter(
          (item) => item.source_subsystem_id !== sub.id,
        ),
        new_subsystems: subsStep.new_subsystems.map((ns) =>
          ns.parent_subsystem_ref === removedRef ? { ...ns, parent_subsystem_ref: null } : ns,
        ),
      });
    } else {
      onChange({
        ...subsStep,
        selected_existing_subsystems: [
          ...subsStep.selected_existing_subsystems,
          {
            clone_ref: `tmp-clone-sub-${sub.id}`,
            source_subsystem_id: sub.id,
            org_unit_ref: targetOrgRef,
          },
        ],
      });
    }
  }

  function addNewSubsystem() {
    const cleaned = newSubName.trim();
    if (!cleaned || !newSubDept || newNameTaken) return;
    const parsedDept: OrgRef = /^\d+$/.test(newSubDept) ? Number(newSubDept) : newSubDept;
    const tid = nextTempId(
      "tmp-sub-",
      subsStep.new_subsystems.map((s) => s.temp_id),
    );
    const created: NewSubsystemSpec = {
      temp_id: tid,
      name: cleaned,
      org_unit_ref: parsedDept,
      parent_subsystem_ref: newSubParent || null,
      lifecycle_steps: defaultLifecycleSpec(bootstrap),
    };
    onChange({
      ...subsStep,
      new_subsystems: [...subsStep.new_subsystems, created],
    });
    setNewSubName("");
    setNewSubParent("");
    setExpandedLifecycleId(tid);
  }

  function updateNewSubsystemLifecycle(tempId: string, nextSpec: StagedLifecycleSpec) {
    onChange({
      ...subsStep,
      new_subsystems: subsStep.new_subsystems.map((s) =>
        s.temp_id === tempId ? { ...s, lifecycle_steps: nextSpec } : s,
      ),
    });
  }

  function removeNewSubsystem(tempId: string) {
    onChange({
      ...subsStep,
      new_subsystems: subsStep.new_subsystems
        .filter((s) => s.temp_id !== tempId)
        .map((s) => (s.parent_subsystem_ref === tempId ? { ...s, parent_subsystem_ref: null } : s)),
    });
    if (expandedLifecycleId === tempId) {
      setExpandedLifecycleId(null);
    }
  }

  // Candidate parent subsystems filtered strictly to the same selected department
  const candidateParentsForNewDept: Array<{ ref: string; name: string }> = newSubDept
    ? [
        ...subsStep.selected_existing_subsystems
          .filter((sel) => String(sel.org_unit_ref) === newSubDept)
          .map((sel) => ({
            ref: sel.clone_ref,
            name: existingSubById.get(sel.source_subsystem_id)?.name ?? sel.clone_ref,
          })),
        ...subsStep.new_subsystems
          .filter((ns) => String(ns.org_unit_ref) === newSubDept)
          .map((ns) => ({ ref: ns.temp_id, name: ns.name })),
      ]
    : [];

  // Optional cross-project subsystems list for mode='new'
  const crossProjectSubs = crossProjectId
    ? (bootstrap.existing_subsystems ?? []).filter((s) => String(s.project_id) === crossProjectId)
    : [];

  const totalCount = subsStep.selected_existing_subsystems.length + subsStep.new_subsystems.length;

  return (
    <div className="space-y-6">
      {basics.hierarchy_role === "program" ? <Alert tone="info">{tW("programSubsystemsOptionalHint")}</Alert> : null}

      {/* 1. Pick Existing Subsystems from Chosen Existing Child Departments */}
      {orgStep.mode === "existing" && existingByDept.size > 0 ? (
        <div className="space-y-3">
          <div>
            <h3 className="text-sm font-semibold text-ink">{tW("existingSubsystemsPickerTitle")}</h3>
            <p className="mt-0.5 text-xs text-muted">{tW("existingSubsystemsPickerHint")}</p>
          </div>
          <div className="space-y-3">
            {Array.from(existingByDept.entries()).map(([deptId, subs]) => {
              const deptName = deptNameByRef.get(String(deptId)) ?? `#${deptId}`;
              return (
                <div key={deptId} className="space-y-2 rounded-lg border border-line bg-canvas/40 p-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-semibold text-navy">{deptName}</span>
                    <span className="text-2xs text-muted">
                      {tW("deptSubsystemsCount", { count: String(subs.length) })}
                    </span>
                  </div>
                  <div className="grid gap-2 sm:grid-cols-2">
                    {subs.map((sub) => {
                      const picked = selectedSourceIds.has(sub.id);
                      const taken = !picked && subsystemNameTaken(allSubsystems, deptId, sub.name);
                      return (
                        <button
                          key={sub.id}
                          type="button"
                          aria-pressed={picked}
                          disabled={taken}
                          title={taken ? tW("subsystemNameTaken", { name: sub.name }) : undefined}
                          onClick={() => toggleExistingSubsystem(sub, deptId)}
                          className={`flex items-start justify-between gap-2 rounded-lg border px-3 py-2 text-start text-xs transition-colors disabled:opacity-50 ${
                            picked
                              ? "border-navy bg-navy/10 text-ink"
                              : "border-line bg-surface text-ink hover:border-navy/50"
                          }`}
                        >
                          <div className="min-w-0 space-y-0.5">
                            <p className="font-medium">
                              {sub.parent_subsystem_id ? "↳ " : ""}
                              {subsystemLabel(sub.name, sub.project_name)}
                            </p>
                            <p className="text-2xs text-muted">
                              {tW("lifecycleStepsCount", { count: String(sub.lifecycle_steps.length) })}
                            </p>
                          </div>
                          <span
                            className={`mt-0.5 inline-flex shrink-0 items-center gap-1 rounded px-1.5 py-0.5 text-2xs font-semibold ${
                              picked ? "bg-navy text-white" : "bg-canvas text-muted"
                            }`}
                          >
                            {picked ? (
                              <>
                                <Check className="size-3" aria-hidden="true" />
                                {tW("addedBadge")}
                              </>
                            ) : (
                              <>
                                <Plus className="size-3" aria-hidden="true" />
                                {tW("addButton")}
                              </>
                            )}
                          </span>
                        </button>
                      );
                    })}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ) : null}

      {/* 1b. For mode='new': optional cross-project blueprint copy mapped onto new departments */}
      {orgStep.mode === "new" && bootstrap.blueprint_projects.length > 0 && participatingDepts.length > 0 ? (
        <div className="rounded-lg border border-line bg-canvas/40 p-3">
          <button
            type="button"
            className="flex w-full items-center justify-between text-xs font-semibold text-navy"
            onClick={() => setShowCrossProjectCopy((v) => !v)}
          >
            <span className="inline-flex items-center gap-1.5">
              <Copy className="size-3.5" aria-hidden="true" />
              {tW("optionalBlueprintCopyTitle")}
            </span>
            {showCrossProjectCopy ? (
              <ChevronUp className="size-4" aria-hidden="true" />
            ) : (
              <ChevronDown className="size-4" aria-hidden="true" />
            )}
          </button>
          {showCrossProjectCopy ? (
            <div className="mt-3 space-y-3 border-t border-line pt-3">
              <p className="text-xs text-muted">{tW("optionalBlueprintCopyHint")}</p>
              <div className="grid gap-3 sm:grid-cols-2">
                <SelectField
                  label={tW("blueprintSource")}
                  value={crossProjectId}
                  onChange={(e) => setCrossProjectId(e.target.value)}
                >
                  <option value="">{tW("noBlueprint")}</option>
                  {bootstrap.blueprint_projects.map((bp) => (
                    <option key={bp.id} value={bp.id}>
                      {bp.name} ({bp.org_unit_name})
                    </option>
                  ))}
                </SelectField>
                <SelectField
                  label={tW("mapToTargetDept")}
                  value={crossTargetDept}
                  onChange={(e) => setCrossTargetDept(e.target.value)}
                >
                  <option value="">{t("newChooseUnit")}</option>
                  {participatingDepts.map((d) => (
                    <option key={String(d.ref)} value={String(d.ref)}>
                      {d.name}
                    </option>
                  ))}
                </SelectField>
              </div>
              {crossProjectSubs.length > 0 && crossTargetDept ? (
                <div className="grid gap-2 sm:grid-cols-2">
                  {crossProjectSubs.map((sub) => {
                    const picked = selectedSourceIds.has(sub.id);
                    const targetRef: OrgRef = /^\d+$/.test(crossTargetDept) ? Number(crossTargetDept) : crossTargetDept;
                    const taken = !picked && subsystemNameTaken(allSubsystems, targetRef, sub.name);
                    return (
                      <button
                        key={sub.id}
                        type="button"
                        aria-pressed={picked}
                        disabled={taken}
                        title={taken ? tW("subsystemNameTaken", { name: sub.name }) : undefined}
                        onClick={() => toggleExistingSubsystem(sub, targetRef)}
                        className={`flex items-center justify-between gap-2 rounded-lg border px-3 py-2 text-start text-xs disabled:opacity-50 ${
                          picked
                            ? "border-navy bg-navy/10 text-ink"
                            : "border-line bg-surface text-ink hover:border-navy/50"
                        }`}
                      >
                        <div className="min-w-0">
                          <p className="truncate font-medium">{sub.name}</p>
                          <p className="text-2xs text-muted">
                            {sub.org_unit_name} ·{" "}
                            {tW("lifecycleStepsCount", { count: String(sub.lifecycle_steps.length) })}
                          </p>
                        </div>
                        <Badge tone={picked ? "strong" : "neutral"}>
                          {picked ? tW("addedBadge") : tW("addButton")}
                        </Badge>
                      </button>
                    );
                  })}
                </div>
              ) : null}
            </div>
          ) : null}
        </div>
      ) : null}

      {/* 2. Add New Subsystem Form */}
      <div className="space-y-3 border-t border-line pt-4">
        <h3 className="text-sm font-semibold text-ink">{tW("addSubsystem")}</h3>
        {participatingDepts.length === 0 ? (
          <Alert tone="info">{tW("selectDeptBeforeSubsystems")}</Alert>
        ) : (
          <>
            <div className="grid gap-3 sm:grid-cols-3">
              <TextField
                label={tW("subsystemName")}
                value={newSubName}
                onChange={(e) => setNewSubName(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    addNewSubsystem();
                  }
                }}
              />
              <SelectField
                label={tW("subsystemDept")}
                value={newSubDept}
                onChange={(e) => {
                  setNewSubDept(e.target.value);
                  setNewSubParent("");
                }}
              >
                <option value="">{t("newChooseUnit")}</option>
                {participatingDepts.map((d) => (
                  <option key={String(d.ref)} value={String(d.ref)}>
                    {d.name}
                  </option>
                ))}
              </SelectField>
              <SelectField
                label={tW("subsystemParent")}
                value={newSubParent}
                disabled={!newSubDept || candidateParentsForNewDept.length === 0}
                onChange={(e) => setNewSubParent(e.target.value)}
              >
                <option value="">{tW("noParentSubsystem")}</option>
                {candidateParentsForNewDept.map((p) => (
                  <option key={p.ref} value={p.ref}>
                    {p.name}
                  </option>
                ))}
              </SelectField>
            </div>
            {newNameTaken ? (
              <p className="text-xs font-semibold text-racing-strong">
                {tW("subsystemNameTaken", { name: newSubName.trim() })}
              </p>
            ) : null}
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={!newSubName.trim() || !newSubDept || newNameTaken}
              onClick={addNewSubsystem}
            >
              <Plus className="size-4" aria-hidden="true" />
              {tW("addSubsystem")}
            </Button>
          </>
        )}
      </div>

      {/* 3. Unified Project Subsystems List (with Department + Lifecycle Display/Config) */}
      <div className="space-y-3 border-t border-line pt-4">
        <div className="flex items-center justify-between">
          <h3 className="flex items-center gap-2 text-sm font-semibold text-ink">
            <Layers className="size-3.5 text-subtle" aria-hidden="true" />
            {tW("allProjectSubsystemsTitle", { count: String(totalCount) })}
          </h3>
        </div>

        {totalCount === 0 ? (
          <p className="text-sm text-muted">{tW("noSubsystemsAddedYet")}</p>
        ) : (
          <ul className="space-y-3">
            {/* Existing chosen subsystems: read-only inherited lifecycle steps */}
            {subsStep.selected_existing_subsystems.map((sel) => {
              const src = existingSubById.get(sel.source_subsystem_id);
              const deptName = deptNameByRef.get(String(sel.org_unit_ref)) ?? String(sel.org_unit_ref);
              const steps = src?.lifecycle_steps ?? [];
              return (
                <li key={sel.clone_ref} className="space-y-2 rounded-lg border border-line bg-canvas/50 p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-ink">{src?.name ?? sel.clone_ref}</span>
                      <Badge tone="neutral">{deptName}</Badge>
                      <Badge tone="info">{tW("existingBlueprintFrom", { project: src?.project_name ?? "" })}</Badge>
                    </div>
                    <button
                      type="button"
                      className="inline-flex items-center gap-1 text-xs font-semibold text-muted hover:text-racing-strong hover:underline"
                      onClick={() => src && toggleExistingSubsystem(src, sel.org_unit_ref)}
                    >
                      <Trash2 className="size-3.5" aria-hidden="true" />
                      {tW("removeItem")}
                    </button>
                  </div>
                  <div className="space-y-1">
                    <p className="text-2xs font-medium text-muted">
                      {tW("inheritedLifecycleLabel", { count: String(steps.length) })}
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {steps.map((st) => (
                        <span
                          key={st.id}
                          className="inline-flex items-center gap-1 rounded-md border border-line bg-surface px-2 py-0.5 text-2xs text-ink"
                        >
                          <span>
                            {st.step_order}. {st.name}
                          </span>
                          {st.is_validation_step ? (
                            <ShieldCheck className="size-3 text-subtle" aria-label={tW("validationGateBadge")} />
                          ) : null}
                        </span>
                      ))}
                    </div>
                  </div>
                </li>
              );
            })}

            {/* New subsystems: configurable lifecycle per subsystem */}
            {subsStep.new_subsystems.map((ns) => {
              const deptName = deptNameByRef.get(String(ns.org_unit_ref)) ?? String(ns.org_unit_ref);
              const isOpen = expandedLifecycleId === ns.temp_id;
              const stepCount =
                ns.lifecycle_steps.mode === "default"
                  ? bootstrap.lifecycle_steps.length
                  : ns.lifecycle_steps.selected_steps.length;
              return (
                <li key={ns.temp_id} className="space-y-3 rounded-lg border border-navy/30 bg-surface p-3.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-medium text-ink">{ns.name}</span>
                      <Badge tone="neutral">{deptName}</Badge>
                      <Badge tone="strong">{tW("newBadge")}</Badge>
                      <Badge tone={ns.lifecycle_steps.mode === "custom" ? "warning" : "info"}>
                        {ns.lifecycle_steps.mode === "custom"
                          ? tW("lifecycleCustomCount", { count: String(stepCount) })
                          : tW("lifecycleDefaultCount", { count: String(stepCount) })}
                      </Badge>
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        type="button"
                        variant="secondary"
                        size="sm"
                        onClick={() => setExpandedLifecycleId(isOpen ? null : ns.temp_id)}
                      >
                        <Settings2 className="size-3.5" aria-hidden="true" />
                        {isOpen ? tW("hideLifecycle") : tW("configureLifecycle")}
                      </Button>
                      <button
                        type="button"
                        className="inline-flex items-center gap-1 text-xs font-semibold text-muted hover:text-racing-strong hover:underline"
                        onClick={() => removeNewSubsystem(ns.temp_id)}
                      >
                        <Trash2 className="size-3.5" aria-hidden="true" />
                        {tW("removeItem")}
                      </button>
                    </div>
                  </div>

                  {isOpen ? (
                    <NewSubsystemLifecycleEditor
                      spec={ns.lifecycle_steps}
                      bootstrap={bootstrap}
                      onChange={(nextSpec) => updateNewSubsystemLifecycle(ns.temp_id, nextSpec)}
                    />
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
      </div>
    </div>
  );
}

function NewSubsystemLifecycleEditor({
  spec,
  bootstrap,
  onChange,
}: {
  spec: StagedLifecycleSpec;
  bootstrap: WizardBootstrap;
  onChange: (next: StagedLifecycleSpec) => void;
}) {
  const tW = useTranslations("Projects.wizard");
  const [customName, setCustomName] = useState("");
  const [customValidation, setCustomValidation] = useState(false);
  usePendingInput(customName);

  const templateById = new Map(bootstrap.lifecycle_steps.map((s) => [s.id, s]));
  const customByTid = new Map(spec.custom_steps.map((c) => [c.temp_id, c]));

  function setMode(mode: "default" | "custom") {
    if (mode === "default") {
      onChange(defaultLifecycleSpec(bootstrap));
    } else {
      const seedSteps =
        spec.selected_steps.length > 0 ? spec.selected_steps : defaultLifecycleSpec(bootstrap).selected_steps;
      onChange({
        mode: "custom",
        selected_steps: seedSteps.map((s, i) => ({ ...s, step_order: i + 1 })),
        custom_steps: spec.custom_steps,
      });
    }
  }

  function toggleTemplateStep(stepId: number) {
    const exists = spec.selected_steps.some((s) => s.lifecycle_step_id === stepId);
    const nextList = exists
      ? spec.selected_steps.filter((s) => s.lifecycle_step_id !== stepId)
      : [
          ...spec.selected_steps,
          { lifecycle_step_id: stepId, step_order: spec.selected_steps.length + 1, is_validation_step_override: null },
        ];
    onChange({
      ...spec,
      mode: "custom",
      selected_steps: nextList.map((s, idx) => ({ ...s, step_order: idx + 1 })),
    });
  }

  function moveStep(index: number, delta: -1 | 1) {
    const target = index + delta;
    if (target < 0 || target >= spec.selected_steps.length) return;
    const copy = [...spec.selected_steps];
    const [item] = copy.splice(index, 1);
    copy.splice(target, 0, item);
    onChange({
      ...spec,
      mode: "custom",
      selected_steps: copy.map((s, idx) => ({ ...s, step_order: idx + 1 })),
    });
  }

  function toggleValidationOverride(index: number) {
    const copy = spec.selected_steps.map((s, idx) => {
      if (idx !== index) return s;
      const baseIsVal = s.lifecycle_step_id
        ? Boolean(templateById.get(s.lifecycle_step_id)?.is_validation_step)
        : Boolean(s.temp_id ? customByTid.get(s.temp_id)?.is_validation_step : false);
      const currentEff = s.is_validation_step_override ?? baseIsVal;
      return { ...s, is_validation_step_override: !currentEff };
    });
    onChange({ ...spec, mode: "custom", selected_steps: copy });
  }

  function removeStepAt(index: number) {
    const removed = spec.selected_steps[index];
    const nextSelected = spec.selected_steps
      .filter((_, idx) => idx !== index)
      .map((s, idx) => ({ ...s, step_order: idx + 1 }));
    const nextCustom = removed?.temp_id
      ? spec.custom_steps.filter((c) => c.temp_id !== removed.temp_id)
      : spec.custom_steps;
    onChange({ mode: "custom", selected_steps: nextSelected, custom_steps: nextCustom });
  }

  function addCustomStep() {
    const cleaned = customName.trim();
    if (!cleaned) return;
    const tid = nextTempId(
      "tmp-lc-",
      spec.custom_steps.map((c) => c.temp_id),
    );
    onChange({
      mode: "custom",
      custom_steps: [...spec.custom_steps, { temp_id: tid, name: cleaned, is_validation_step: customValidation }],
      selected_steps: [
        ...spec.selected_steps,
        {
          temp_id: tid,
          step_order: spec.selected_steps.length + 1,
          is_validation_step_override: customValidation,
        },
      ],
    });
    setCustomName("");
    setCustomValidation(false);
  }

  return (
    <div className="space-y-3 rounded-lg border border-line bg-canvas/50 p-3">
      <div className="flex flex-wrap gap-3">
        <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-ink">
          <input
            type="radio"
            className="size-4 shrink-0 accent-navy"
            checked={spec.mode === "default"}
            onChange={() => setMode("default")}
          />
          <span>{tW("lifecycleModeDefault")}</span>
        </label>
        <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-ink">
          <input
            type="radio"
            className="size-4 shrink-0 accent-navy"
            checked={spec.mode === "custom"}
            onChange={() => setMode("custom")}
          />
          <span>{tW("lifecycleModeCustom")}</span>
        </label>
      </div>

      {spec.mode === "default" ? (
        <div className="flex flex-wrap gap-1.5">
          {bootstrap.lifecycle_steps.map((s, idx) => (
            <span
              key={s.id}
              className="inline-flex items-center gap-1 rounded-md border border-line bg-surface px-2 py-0.5 text-2xs text-ink"
            >
              <span>
                {idx + 1}. {s.name}
              </span>
              {s.is_validation_step ? <ShieldCheck className="size-3 text-subtle" aria-hidden="true" /> : null}
            </span>
          ))}
        </div>
      ) : (
        <div className="space-y-3">
          {/* Toggle standard template steps */}
          <div className="space-y-1.5">
            <p className="text-xs font-semibold text-muted">{tW("lifecycleStandardTemplates")}</p>
            <div className="flex flex-wrap gap-1.5">
              {bootstrap.lifecycle_steps.map((tmpl) => {
                const active = spec.selected_steps.some((s) => s.lifecycle_step_id === tmpl.id);
                return (
                  <button
                    key={tmpl.id}
                    type="button"
                    onClick={() => toggleTemplateStep(tmpl.id)}
                    className={`rounded-md border px-2 py-1 text-2xs font-medium transition-colors ${
                      active
                        ? "border-navy bg-navy text-white"
                        : "border-line bg-surface text-muted hover:border-navy hover:text-ink"
                    }`}
                  >
                    {tmpl.name}
                  </button>
                );
              })}
            </div>
          </div>

          {/* Ordered selected steps with reorder + validation gate toggle */}
          <div className="space-y-1.5">
            <p className="text-xs font-semibold text-muted">{tW("lifecycleOrderedSteps")}</p>
            {spec.selected_steps.length === 0 ? (
              <p className="text-xs font-semibold text-racing-strong">{tW("lifecycleAtLeastOneStep")}</p>
            ) : (
              <ol className="space-y-1.5">
                {spec.selected_steps.map((entry, idx) => {
                  const tmpl = entry.lifecycle_step_id ? templateById.get(entry.lifecycle_step_id) : undefined;
                  const cust = entry.temp_id ? customByTid.get(entry.temp_id) : undefined;
                  const label = tmpl?.name ?? cust?.name ?? `#${idx + 1}`;
                  const effVal =
                    entry.is_validation_step_override ?? Boolean(tmpl?.is_validation_step ?? cust?.is_validation_step);
                  return (
                    <li
                      key={`${entry.lifecycle_step_id ?? entry.temp_id}-${idx}`}
                      className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-line bg-surface px-2.5 py-1.5 text-xs"
                    >
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-navy">{idx + 1}.</span>
                        <span className="text-ink">{label}</span>
                        {cust ? <Badge tone="info">{tW("customStepBadge")}</Badge> : null}
                      </div>
                      <div className="flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() => toggleValidationOverride(idx)}
                          className={`inline-flex items-center gap-1 rounded border px-1.5 py-0.5 text-2xs ${
                            effVal
                              ? "border-navy bg-navy/5 font-semibold text-navy"
                              : "border-line text-muted hover:text-ink"
                          }`}
                        >
                          <ShieldCheck className="size-3" aria-hidden="true" />
                          {tW("validationGateBadge")}
                        </button>
                        <button
                          type="button"
                          disabled={idx === 0}
                          onClick={() => moveStep(idx, -1)}
                          aria-label={tW("moveStepUp")}
                          className="rounded border border-line p-1 text-muted hover:text-ink disabled:opacity-40"
                        >
                          <ArrowUp className="size-3" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          disabled={idx === spec.selected_steps.length - 1}
                          onClick={() => moveStep(idx, 1)}
                          aria-label={tW("moveStepDown")}
                          className="rounded border border-line p-1 text-muted hover:text-ink disabled:opacity-40"
                        >
                          <ArrowDown className="size-3" aria-hidden="true" />
                        </button>
                        <button
                          type="button"
                          onClick={() => removeStepAt(idx)}
                          aria-label={tW("removeItem")}
                          className="rounded border border-line p-1 text-muted hover:border-racing/40 hover:text-racing-strong"
                        >
                          <Trash2 className="size-3" aria-hidden="true" />
                        </button>
                      </div>
                    </li>
                  );
                })}
              </ol>
            )}
          </div>

          {/* Add project-scoped custom step */}
          <div className="flex flex-wrap items-end gap-2 border-t border-line pt-2.5">
            <div className="min-w-48 flex-1">
              <TextField
                label={tW("customStepName")}
                value={customName}
                onChange={(e) => setCustomName(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") {
                    e.preventDefault();
                    addCustomStep();
                  }
                }}
              />
            </div>
            <label className="flex items-center gap-1.5 pb-2 text-xs text-ink">
              <input
                type="checkbox"
                className="size-4 shrink-0 accent-navy"
                checked={customValidation}
                onChange={(e) => setCustomValidation(e.target.checked)}
              />
              <span>{tW("validationGateBadge")}</span>
            </label>
            <Button type="button" variant="secondary" size="sm" onClick={addCustomStep}>
              <Plus className="size-3.5" aria-hidden="true" />
              {tW("addCustomStep")}
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
