"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { FolderPlus } from "lucide-react";
import { useTranslations } from "next-intl";
import { useId, useState, type FormEvent } from "react";
import { Alert } from "@/components/ui/alert";
import { BackLink } from "@/components/ui/back-link";
import { Button } from "@/components/ui/button";
import { Card, LinesPlaceholder } from "@/components/ui/card";
import { LoadError } from "@/components/ui/load-error";
import { PageHeader } from "@/components/ui/page-header";
import { SelectField } from "@/components/ui/select-field";
import { TextField } from "@/components/ui/text-field";
import type { Member, OrgUnit } from "@/features/members/api";
import { useMembers, useOrgUnits } from "@/features/members/use-members";
import {
  PROJECT_HIERARCHY_ROLES,
  PROJECT_TYPES,
  createProject,
  inferProjectType,
  type Project,
  type ProjectCreate,
  type ProjectHierarchyRole,
  type ProjectStatus,
  type ProjectType,
} from "@/features/work/api";
import { useProjectCreating, useProjects } from "@/features/work/queries";
import { useRouter } from "@/i18n/navigation";
import { errorText } from "@/lib/error-text";
import { DepartmentsField, departmentChoices } from "./departments-field";

const STARTING_STATUSES: ProjectStatus[] = ["planned", "active"];

const textareaClass =
  "w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink shadow-xs focus:border-navy focus:ring-3 focus:ring-navy/10 focus:outline-none";

/** The members who may be named project manager: anyone still in the team. The Board names them (charter art. 2
 * and 6); one without a role that allows it gets the Project Manager role on saving (decision D-025). */
function possibleManagers(members: Member[]) {
  return members
    .filter((member) => member.status !== "alumni")
    .sort((a, b) => `${a.first_name} ${a.last_name}`.localeCompare(`${b.first_name} ${b.last_name}`));
}

/** A new project, with its manager (decision D-025: the Board and the Team Manager; charter art. 2 and 6, the Board
 * names the project managers). */
export function NewProject() {
  const t = useTranslations("Projects");
  const tShell = useTranslations("Shell");
  const creating = useProjectCreating();
  const members = useMembers();
  const units = useOrgUnits();
  const programs = useProjects({ hierarchy_role: "program" });
  const technicalProjects = useProjects({ project_type: "technical" });
  const error = creating.error ?? members.error ?? units.error;

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <BackLink href="/projects">{tShell("projects")}</BackLink>
      <PageHeader eyebrow={t("eyebrow")} title={t("newTitle")} description={t("newIntro")} />
      {error ? (
        <LoadError error={error} />
      ) : !creating.data || !members.data || !units.data ? (
        <Card>
          <LinesPlaceholder lines={6} />
        </Card>
      ) : !creating.data.can_create ? (
        <Alert tone="info">{t("newNotAllowed")}</Alert>
      ) : (
        <NewProjectForm
          managers={creating.data.can_name_manager ? possibleManagers(members.data) : []}
          canNameManager={creating.data.can_name_manager}
          units={units.data.filter((unit) => unit.is_active && creating.data!.unit_ids.includes(unit.id))}
          allUnits={units.data}
          programs={programs.data ?? []}
          technicalProjects={technicalProjects.data ?? []}
        />
      )}
    </div>
  );
}

function NewProjectForm({
  managers,
  canNameManager,
  units,
  allUnits,
  programs,
  technicalProjects,
}: {
  managers: Member[];
  canNameManager: boolean;
  units: OrgUnit[];
  allUnits: OrgUnit[];
  programs: Project[];
  technicalProjects: Project[];
}) {
  const t = useTranslations("Projects");
  const tWork = useTranslations("Work");
  const tErrors = useTranslations("Errors");
  const router = useRouter();
  const queryClient = useQueryClient();
  const descriptionId = useId();
  const initialUnit = units.length === 1 ? units[0] : null;
  const [name, setName] = useState("");
  const [projectType, setProjectType] = useState<ProjectType | "">(
    initialUnit ? inferProjectType(initialUnit.type) : "",
  );
  const [hierarchyRole, setHierarchyRole] = useState<ProjectHierarchyRole>("program");
  const [parentProjectId, setParentProjectId] = useState("");
  const [relatedTechProjectId, setRelatedTechProjectId] = useState("");
  const [unitId, setUnitId] = useState(initialUnit ? String(initialUnit.id) : "");
  const [departmentIds, setDepartmentIds] = useState<number[]>([]);
  const [managerId, setManagerId] = useState("");
  const [status, setStatus] = useState<ProjectStatus>("planned");
  const [key, setKey] = useState("");
  const [start, setStart] = useState("");
  const [end, setEnd] = useState("");
  const [description, setDescription] = useState("");

  const availableUnits = [...units]
    .filter((unit) => !projectType || inferProjectType(unit.type) === projectType)
    .sort((a, b) => a.name.localeCompare(b.name));

  const availablePrograms = programs
    .filter((prog) => prog.hierarchy_role === "program" && (!projectType || prog.project_type === projectType))
    .filter((prog) => units.some((unit) => unit.id === prog.org_unit.id))
    .sort((a, b) => a.name.localeCompare(b.name));

  const save = useMutation({
    mutationFn: (body: ProjectCreate) => createProject(body),
    onSuccess: async (project) => {
      await queryClient.invalidateQueries({ queryKey: ["projects"] });
      router.push(`/projects/${project.id}`);
    },
  });

  function chooseType(nextType: ProjectType | "") {
    setProjectType(nextType);
    if (nextType) {
      const currentUnit = units.find((u) => String(u.id) === unitId);
      if (currentUnit && inferProjectType(currentUnit.type) !== nextType) {
        setUnitId("");
      }
      const matchingUnits = units.filter((u) => inferProjectType(u.type) === nextType);
      if (matchingUnits.length === 1) {
        setUnitId(String(matchingUnits[0].id));
      }
      const currentParent = programs.find((p) => String(p.id) === parentProjectId);
      if (currentParent && currentParent.project_type !== nextType) {
        setParentProjectId("");
      }
      if (nextType === "club") {
        setHierarchyRole("program");
        setParentProjectId("");
      } else {
        setRelatedTechProjectId("");
      }
    }
  }

  function chooseUnit(nextUnitId: string) {
    setUnitId(nextUnitId);
    const chosenUnit = units.find((u) => String(u.id) === nextUnitId);
    if (chosenUnit) {
      const derived = inferProjectType(chosenUnit.type);
      setProjectType(derived);
      const currentParent = programs.find((p) => String(p.id) === parentProjectId);
      if (currentParent && currentParent.org_unit.id !== chosenUnit.id) {
        setParentProjectId("");
      }
    }
  }

  function chooseHierarchy(nextRole: ProjectHierarchyRole) {
    setHierarchyRole(nextRole);
    if (nextRole !== "part") {
      setParentProjectId("");
    }
  }

  function chooseParentProgram(nextParentId: string) {
    setParentProjectId(nextParentId);
    const parent = programs.find((p) => String(p.id) === nextParentId);
    if (parent) {
      setProjectType(parent.project_type ?? inferProjectType(parent.org_unit.type));
      setUnitId(String(parent.org_unit.id));
    }
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const chosenUnit = units.find((u) => String(u.id) === unitId);
    const resolvedType = projectType || (chosenUnit ? inferProjectType(chosenUnit.type) : "");
    if (!resolvedType || !unitId) return;
    if (resolvedType === "technical" && hierarchyRole === "part" && !parentProjectId) return;
    save.mutate({
      name: name.trim(),
      project_type: resolvedType,
      hierarchy_role: resolvedType === "club" ? null : hierarchyRole,
      ...(resolvedType === "technical" && hierarchyRole === "part"
        ? { parent_project_id: Number(parentProjectId) }
        : { parent_project_id: null }),
      ...(resolvedType === "club"
        ? { related_technical_project_id: relatedTechProjectId ? Number(relatedTechProjectId) : null }
        : { related_technical_project_id: null }),
      org_unit_id: Number(unitId),
      department_ids: departmentIds.filter((id) => id !== Number(unitId)),
      ...(canNameManager ? { project_manager_id: managerId ? Number(managerId) : null } : {}),
      status,
      key: key.trim(),
      start_date: start || null,
      end_date: end || null,
      description: description.trim(),
    });
  }

  return (
    <form onSubmit={submit} className="space-y-6" aria-label={t("newTitle")}>
      <Card title={t("newWhat")}>
        <div className="grid gap-4 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <TextField
              label={t("newName")}
              required
              autoComplete="off"
              value={name}
              onChange={(event) => setName(event.target.value)}
            />
          </div>
          <SelectField
            label={t("newType")}
            required
            value={projectType}
            onChange={(event) => chooseType(event.target.value as ProjectType | "")}
          >
            <option value="">{t("newChooseType")}</option>
            {PROJECT_TYPES.map((value) => (
              <option key={value} value={value}>
                {tWork(`projectType.${value}`)}
              </option>
            ))}
          </SelectField>
          {projectType === "technical" ? (
            <SelectField
              label={t("newHierarchy")}
              required
              value={hierarchyRole}
              onChange={(event) => chooseHierarchy(event.target.value as ProjectHierarchyRole)}
            >
              {PROJECT_HIERARCHY_ROLES.map((value) => (
                <option key={value} value={value}>
                  {tWork(`hierarchyRole.${value}`)}
                </option>
              ))}
            </SelectField>
          ) : null}
          {projectType === "technical" && hierarchyRole === "part" ? (
            <div className="sm:col-span-2">
              <SelectField
                label={t("newParentProgram")}
                required
                value={parentProjectId}
                onChange={(event) => chooseParentProgram(event.target.value)}
              >
                <option value="">{t("newChooseParentProgram")}</option>
                {availablePrograms.map((prog) => (
                  <option key={prog.id} value={prog.id}>
                    {prog.name} ({prog.org_unit.name})
                  </option>
                ))}
              </SelectField>
            </div>
          ) : null}
          {projectType === "club" && technicalProjects.length > 0 ? (
            <div className="sm:col-span-2">
              <SelectField
                label={t("wizard.relatedToLabel")}
                value={relatedTechProjectId}
                onChange={(event) => setRelatedTechProjectId(event.target.value)}
              >
                <option value="">{t("wizard.relatedToNone")}</option>
                {technicalProjects.map((tp) => (
                  <option key={tp.id} value={tp.id}>
                    {tp.hierarchy_role === "part" ? "↳ " : ""}
                    {tp.name} (
                    {tp.hierarchy_role ? tWork(`hierarchyRole.${tp.hierarchy_role}`) : tWork("projectType.technical")})
                  </option>
                ))}
              </SelectField>
            </div>
          ) : null}
          <div className="sm:col-span-2">
            <SelectField
              label={t("newUnit")}
              required
              value={unitId}
              disabled={projectType === "technical" && hierarchyRole === "part" && Boolean(parentProjectId)}
              onChange={(event) => chooseUnit(event.target.value)}
            >
              <option value="">{t("newChooseUnit")}</option>
              {availableUnits.map((unit) => (
                <option key={unit.id} value={unit.id}>
                  {unit.name}
                </option>
              ))}
            </SelectField>
          </div>
          <div className="sm:col-span-2">
            <DepartmentsField
              units={departmentChoices(allUnits, Number(unitId) || null)}
              value={departmentIds}
              onChange={setDepartmentIds}
            />
          </div>
          {canNameManager ? (
            <div className="sm:col-span-2">
              <SelectField
                label={t("newManager")}
                required={projectType === "technical" && hierarchyRole === "program"}
                value={managerId}
                onChange={(event) => setManagerId(event.target.value)}
              >
                <option value="">{t("newNoManager")}</option>
                {managers.map((member) => (
                  <option key={member.id} value={member.id}>
                    {member.first_name} {member.last_name}
                  </option>
                ))}
              </SelectField>
              <p className="mt-1.5 text-xs text-muted">{t("newManagerHint")}</p>
            </div>
          ) : null}
        </div>
      </Card>
      <Card title={t("newWhen")}>
        <div className="grid gap-4 sm:grid-cols-2">
          <SelectField
            label={t("statusLabel")}
            value={status}
            onChange={(event) => setStatus(event.target.value as ProjectStatus)}
          >
            {STARTING_STATUSES.map((value) => (
              <option key={value} value={value}>
                {tWork(`projectStatus.${value}`)}
              </option>
            ))}
          </SelectField>
          <div>
            <TextField
              label={t("keyLabel")}
              valueDir="ltr"
              autoComplete="off"
              maxLength={10}
              value={key}
              onChange={(event) => setKey(event.target.value.toUpperCase())}
            />
            <p className="mt-1.5 text-xs text-muted">{t("keyHint", { example: `${key.trim() || "EV27"}-001` })}</p>
          </div>
          <TextField
            label={t("newStart")}
            type="date"
            value={start}
            onChange={(event) => setStart(event.target.value)}
          />
          <TextField label={t("newEnd")} type="date" value={end} onChange={(event) => setEnd(event.target.value)} />
          <div className="space-y-1.5 sm:col-span-2">
            <label htmlFor={descriptionId} className="block text-xs font-semibold tracking-widest text-muted uppercase">
              {t("newDescription")}
            </label>
            <textarea
              id={descriptionId}
              rows={4}
              value={description}
              onChange={(event) => setDescription(event.target.value)}
              className={textareaClass}
            />
          </div>
        </div>
      </Card>
      {save.isError ? <Alert tone="error">{errorText(save.error, tErrors)}</Alert> : null}
      <Button type="submit" loading={save.isPending}>
        <FolderPlus className="size-4" aria-hidden="true" />
        {t("newConfirm")}
      </Button>
    </form>
  );
}
