export type WizardStepKey =
  "basics" | "org_structure" | "child_departments" | "subsystems" | "roles" | "members_assignments" | "review";

export type OrgRef = number | string;
export type MemberRef = number | string;
export type RoleRef = number | string;

export type FlatOrgNode = {
  id: number;
  code: string | null;
  name: string;
  short_name: string;
  type: string;
  parent: number | null;
  head_member: { id: number; first_name: string; last_name: string } | null;
  member_count: number;
  is_team_board: boolean;
};

export type BasicsState = {
  name: string;
  code: string;
  key: string;
  project_type: "club" | "technical";
  hierarchy_role: "program" | "part" | null;
  parent_project_id: number | null;
  related_technical_project_id: number | null;
  season_id: number | null;
  start_date: string;
  end_date: string;
  description: string;
};

export type NewOrgUnitSpec = {
  temp_id: string;
  name: string;
  short_name: string;
  description: string;
  type: string;
  parent_id: number | null;
};

export type OrgStructureState = {
  mode: "existing" | "new";
  existing_org_unit_id: number | null;
  new_org_unit: NewOrgUnitSpec;
  participating_org_unit_ids: number[];
};

export type NewDepartmentSpec = {
  temp_id: string;
  name: string;
  short_name?: string;
  description?: string;
  is_team_board?: boolean;
};

export type ChildDepartmentsState = {
  existing_org_unit_ids: number[];
  new_departments: NewDepartmentSpec[];
};

export type SelectedExistingSubsystem = {
  clone_ref: string;
  source_subsystem_id: number;
  org_unit_ref: OrgRef;
};

export type CustomLifecycleStepSpec = {
  temp_id: string;
  name: string;
  is_validation_step: boolean;
};

export type SelectedLifecycleStepEntry = {
  lifecycle_step_id?: number;
  temp_id?: string;
  step_order: number;
  is_validation_step_override?: boolean | null;
};

export type StagedLifecycleSpec = {
  mode: "default" | "custom";
  selected_steps: SelectedLifecycleStepEntry[];
  custom_steps: CustomLifecycleStepSpec[];
};

export type NewSubsystemSpec = {
  temp_id: string;
  name: string;
  description?: string;
  org_unit_ref: OrgRef;
  parent_subsystem_ref?: string | null;
  lifecycle_steps: StagedLifecycleSpec;
};

export type SubsystemsState = {
  selected_existing_subsystems: SelectedExistingSubsystem[];
  new_subsystems: NewSubsystemSpec[];
};

export type SelectedRoleSpec = {
  role_id: number;
  org_unit_ref: OrgRef | null;
  subsystem_ref: string | null;
};

export type NewRoleSpec = {
  temp_id: string;
  name: string;
  role_type: "admin" | "head_of_department" | "member";
  permission_group_id: number;
  org_unit_ref: OrgRef | null;
  subsystem_ref: string | null;
  can_be_project_manager: boolean;
  is_leadership: boolean;
  is_project_specific: boolean;
  is_team_board_lead?: boolean;
  is_team_board_manager?: boolean;
};

export type RolesState = {
  selected_roles: SelectedRoleSpec[];
  new_roles: NewRoleSpec[];
};

export type NewMemberSpec = {
  temp_id: string;
  first_name: string;
  last_name: string;
  email: string;
  study_level?: string;
};

export type OrgMembershipAssign = {
  member_ref: MemberRef;
  org_unit_ref: OrgRef;
  role_ref: RoleRef;
  member_level?: "main" | "junior" | null;
  charter_exception?: string;
};

export type ProjectMemberAssign = {
  member_ref: MemberRef;
  role_ref?: RoleRef | null;
  scope_type: "project" | "department" | "subsystem";
  org_unit_ref?: OrgRef | null;
  subsystem_ref?: string | null;
  is_project_manager?: boolean;
};

export type SubsystemAssign = {
  member_ref: MemberRef;
  subsystem_ref: string;
  member_level: "main" | "junior";
};

export type MembersAssignmentsState = {
  existing_member_ids: number[];
  new_members: NewMemberSpec[];
  project_manager_ref: MemberRef | null;
  project_manager_role_ref: RoleRef | null;
  org_memberships: OrgMembershipAssign[];
  project_members: ProjectMemberAssign[];
  subsystem_assignments: SubsystemAssign[];
};

export type WizardState = {
  basics: BasicsState;
  org_structure: OrgStructureState;
  child_departments: ChildDepartmentsState;
  subsystems: SubsystemsState;
  roles: RolesState;
  members_assignments: MembersAssignmentsState;
};

export type PreviewLifecycleStep = {
  step_order: number;
  name: string;
  is_validation_step: boolean;
  is_custom: boolean;
};

export type PreviewPersonRole = {
  member_ref: MemberRef;
  name: string;
  role_name?: string;
  role_type?: string;
  member_level?: string | null;
  is_new_member: boolean;
};

export type PreviewRoleItem = {
  ref: RoleRef;
  name: string;
  role_type: string;
  is_new: boolean;
};

export type PreviewSubsystemNode = {
  ref: string;
  name: string;
  source: "existing_clone" | "new";
  source_project_name: string | null;
  lifecycle_steps: PreviewLifecycleStep[];
  roles: PreviewRoleItem[];
  members: PreviewPersonRole[];
  direct_member_count: number;
  effective_member_count: number;
  has_member: boolean;
  children: PreviewSubsystemNode[];
};

export type PreviewDepartmentNode = {
  ref: OrgRef;
  name: string;
  type: string;
  is_new: boolean;
  heads: PreviewPersonRole[];
  members: PreviewPersonRole[];
  roles: PreviewRoleItem[];
  has_head: boolean;
  has_member: boolean;
  subsystems: PreviewSubsystemNode[];
};

export type WizardPreviewTree = {
  project: {
    name: string;
    code: string | null;
    key: string;
    project_type: "club" | "technical";
    hierarchy_role: "program" | "part" | null;
    parent_program: { id: number; name: string } | null;
    related_technical_project: { id: number; name: string; hierarchy_role: string | null } | null;
    project_manager: { ref: MemberRef; name: string; role_name: string | null; is_new: boolean } | null;
  };
  owning_org_unit: {
    ref: OrgRef;
    name: string;
    type: string;
    is_new: boolean;
    parent_name: string | null;
  } | null;
  departments: PreviewDepartmentNode[];
};

/** Generate a collision-free temp_id even after removing and re-adding items. */
export function nextTempId(prefix: string, existingIds: Iterable<string>): string {
  const taken = new Set(existingIds);
  let counter = 1;
  while (taken.has(`${prefix}${counter}`)) {
    counter += 1;
  }
  return `${prefix}${counter}`;
}
