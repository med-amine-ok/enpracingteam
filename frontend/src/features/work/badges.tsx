"use client";

import { useTranslations } from "next-intl";
import { Badge, type BadgeTone } from "@/components/ui/badge";
import type { ProjectHealth, ProjectHierarchyRole, ProjectStatus, ProjectType, SubsystemStatus } from "./api";

const PROJECT_STATUS_TONES: Record<ProjectStatus, BadgeTone> = {
  planned: "neutral",
  active: "info",
  on_hold: "neutral",
  completed: "success",
};

const SUBSYSTEM_STATUS_TONES: Record<SubsystemStatus, BadgeTone> = {
  planned: "neutral",
  active: "info",
  blocked: "danger",
  complete: "success",
};

const PROJECT_HEALTH_TONES: Record<ProjectHealth, BadgeTone> = {
  planning: "neutral",
  on_track: "success",
  at_risk: "warning",
  on_hold: "neutral",
  completed: "success",
};

/** The Figma's state of a project: on track or at risk while active (apps/projects/health.py). */
export function ProjectHealthBadge({ health }: { health: ProjectHealth }) {
  const t = useTranslations("Work");
  return <Badge tone={PROJECT_HEALTH_TONES[health]}>{t(`projectHealth.${health}`)}</Badge>;
}

export function ProjectStatusBadge({ status }: { status: ProjectStatus }) {
  const t = useTranslations("Work");
  return <Badge tone={PROJECT_STATUS_TONES[status]}>{t(`projectStatus.${status}`)}</Badge>;
}

export function SubsystemStatusBadge({ status }: { status: SubsystemStatus }) {
  const t = useTranslations("Work");
  return <Badge tone={SUBSYSTEM_STATUS_TONES[status]}>{t(`subsystemStatus.${status}`)}</Badge>;
}

const PROJECT_TYPE_TONES: Record<ProjectType, BadgeTone> = {
  club: "neutral",
  technical: "neutral",
};

export function ProjectTypeBadge({ type }: { type: ProjectType | undefined }) {
  const t = useTranslations("Work");
  if (!type) {
    return null;
  }
  return <Badge tone={PROJECT_TYPE_TONES[type]}>{t(`projectType.${type}`)}</Badge>;
}

const HIERARCHY_ROLE_TONES: Record<ProjectHierarchyRole, BadgeTone> = {
  program: "neutral",
  part: "neutral",
};

export function HierarchyRoleBadge({ role }: { role: ProjectHierarchyRole | null | undefined }) {
  const t = useTranslations("Work");
  if (!role) {
    return null;
  }
  return <Badge tone={HIERARCHY_ROLE_TONES[role]}>{t(`hierarchyRole.${role}`)}</Badge>;
}
