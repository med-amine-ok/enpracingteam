# 04 — Database Field-Level Comparison (Master Index & Summary)

Because Project A declares **98 concrete models (941 fields)** and Project B declares **87 concrete models (834 fields)**, the exhaustive field-by-field comparison is split across four clean domain volumes so that **not a single model, field, choice, validator, default, index, or relationship option is omitted or truncated**.

## Field-Level Comparison Volumes

| Volume | Modules Covered | Model Entries | Field Comparisons | Non-Identical Fields |
|---|---|---:|---:|---:|
| [`04a_FIELDS_MEMBERS_PROJECTS_SUBSYSTEMS_COMMUNICATION.md`](./04a_FIELDS_MEMBERS_PROJECTS_SUBSYSTEMS_COMMUNICATION.md) | `members`, `projects`, `subsystems`, `communication` | 18 | 189 | 103 |
| [`04b_FIELDS_TASK_MANAGEMENT_TASKS_RANKING.md`](./04b_FIELDS_TASK_MANAGEMENT_TASKS_RANKING.md) | `task_management`, `tasks`, `ranking` | 45 | 475 | 330 |
| [`04c_FIELDS_BOM_FINANCE_PURCHASING_INVENTORY.md`](./04c_FIELDS_BOM_FINANCE_PURCHASING_INVENTORY.md) | `bom`, `finance`, `purchasing`, `inventory` | 24 | 278 | 207 |
| [`04d_FIELDS_EQUIPMENT_DOCUMENTS_REPORTING_TELEMETRY_AND_A_ONLY.md`](./04d_FIELDS_EQUIPMENT_DOCUMENTS_REPORTING_TELEMETRY_AND_A_ONLY.md) | `equipment`, `documents`, `reporting`, `telemetry`, `meetings`, `discipline`, `engagement`, `assistant` | 26 | 260 | 229 |

**Total accounted for:** **113 model entries** covering **all 98 Project A models** and **all 87 Project B models**, with **1202 field-level comparisons**.

## Quick Summary of Highest-Impact Field Divergences (Shared Models)

| App | Model | Fields Only in A | Fields Only in B | Key Modified Fields (Type / Choices / Null / FK) |
|---|---|---|---|---|
| `communication` | `Notification` | `kind`, `actor`, `data` | — | `message` |
| `documents` | `Document` | `description`, `category`, `project`, `season`, `current_version` | — | `type`, `drive_url` |
| `equipment` | `Equipment` | `description`, `requires_certification`, `loanable` | `reference`, `borrowed_by`, `borrowed_until` | `category`, `status` |
| `equipment` | `EquipmentReservation` | `purpose`, `cancelled_by`, `cancelled_at` | — | `status` |
| `equipment` | `EquipmentMaintenance` | — | — | `performed_at` |
| `finance` | `Budget` | `notes` | — | — |
| `finance` | `Expense` | `description` | — | `budget`, `category`, `recorded_at` |
| `finance` | `Sponsorship` | `notes`, `confirmed_at` | — | — |
| `inventory` | `StockItem` | — | `unit` | — |
| `inventory` | `StockMovement` | `handed_to`, `created_at` | `deliverable` | `moved_at` |
| `members` | `Member` | `skill`, `study_level`, `study_field`, `race_number`, `language`, `muted_email_topics` | `number`, `academic_year`, `skills` | — |
| `members` | `Role` | — | `project`, `permission_group`, `default_scope_level`, `grants_executive_bureau`, `is_system_seeded` | `scope` |
| `members` | `OrgUnit` | — | `is_system_seeded`, `short_name`, `head_member` | `type` |
| `members` | `Membership` | `charter_exception` | — | — |
| `projects` | `Project` | `key`, `departments` | `project_kind`, `parent_project`, `progress` | `category`, `season` |
| `projects` | `ProjectMember` | — | `role_ref`, `scope_type`, `org_unit`, `is_project_manager`, `assigned_by`, `updated_at` | — |
| `purchasing` | `Supplier` | — | `partner_since`, `categories` | — |
| `purchasing` | `PurchaseRequest` | `org_unit`, `subsystem`, `suggested_supplier` | `bom_line`, `bom_cost_item` | `status` |
| `purchasing` | `PurchaseOrder` | `batch`, `quantity_received`, `currency`, `exchange_rate`, `total_price_dzd` | — | `status` |
| `subsystems` | `Subsystem` | — | `description` | — |
| `subsystems` | `LifecycleStep` | `applies_to_ic`, `applies_to_ev`, `requires_validation` | `project`, `is_validation_step`, `is_system_seeded` | `step_order` |
| `subsystems` | `SubsystemStepProgress` | — | `step_order`, `is_validation_step_override`, `updated_at` | — |
| `task_management` | `Blocker` | `previous`, `impact`, `responsible_unit`, `resolver` | `created_at` | `deliverable`, `work_order`, `milestone`, `dependency_link`, `origin`, `required_action`, `status`, `resolution_note`, `reported_by`, `resolved_by` |
| `task_management` | `BlockerInvolvement` | — | — | `blocker`, `member`, `involvement_role`, `note` |
| `task_management` | `BlockerValidation` | — | `relief_approved`, `relief_days` | `validated_by`, `impact_note` |
| `task_management` | `ActivityLog` | `deliverable`, `work_order` | — | `entity_type`, `action`, `actor`, `old_value`, `new_value`, `reason` |
| `task_management` | `Deliverable` | `progress_updated_at`, `relief_days` | `subsystem`, `lifecycle_step` | `work_order`, `description`, `acceptance_criteria`, `weight`, `status`, `dep_state`, `progress`, `proposed_by`, `proposal_status`, `proposal_decided_by`, `proposal_note`, `created_by` |
| `task_management` | `DeliverableProgressLog` | — | — | `deliverable`, `progress_pct`, `note`, `recorded_by` |
| `task_management` | `DeliverableWeightSnapshot` | `budget_tier` | — | `work_order`, `snapshotted_by` |
| `task_management` | `DeliverableProposal` | — | `proposed_weight` | `deliverable`, `proposed_by`, `status`, `proposed_title`, `proposed_desc`, `proposed_criteria`, `justification`, `decided_by`, `decision_note` |
| `task_management` | `Milestone` | — | — | `deliverable`, `description`, `completed_by`, `cancelled_by`, `created_by` |
| `task_management` | `MilestoneHistory` | — | — | `milestone`, `old_value`, `new_value`, `changed_by`, `note` |
| `task_management` | `Assignment` | — | — | `deliverable`, `member`, `assigned_by` |
| `task_management` | `AssignmentHistory` | — | — | `deliverable`, `member`, `previous_role`, `new_role`, `changed_by`, `reason` |
| `task_management` | `DependencyLink` | `released_at`, `reason`, `cancelled_by`, `cancelled_at`, `cancel_reason` | — | `prerequisite`, `dependent`, `link_type`, `release_condition`, `release_milestone`, `link_status`, `manual_release_by`, `manual_release_reason`, `created_by`, `approved_by` |
| `task_management` | `DependencyProposal` | — | `action` | `proposed_prerequisite`, `proposed_dependent`, `proposed_link_type`, `proposed_release_condition`, `proposed_milestone`, `justification`, `status`, `proposed_by`, `decided_by`, `decision_note` |
| `task_management` | `ManualDependencyReleaseAudit` | — | — | `dependency_link`, `released_by`, `unmet_condition` |
| `task_management` | `ReliefInterval` ↔ `DependencyReliefInterval` | `blocker`, `team_ready`, `directly_prevented`, `status`, `claimed_by`, `claimed_at`, `approved_days`, `decided_by`, `decided_at`, `decision_note` | `approved_relief_days`, `approved_period`, `validated_by`, `validated_at`, `approved_by`, `approved_at`, `created_at` | `deliverable`, `dependency_link`, `approved_start`, `approved_end` |
| `task_management` | `Season` | — | — | `year` |
| `task_management` | `ProjectDepartment` | — | — | `project`, `org_unit` |
| `task_management` | `WorkOrder` | `justification`, `estimated_effort_units`, `proposal_original` | `subsystem` | `season`, `department`, `project`, `description`, `objectives`, `budget_tier`, `status`, `priority`, `coordinator`, `proposed_by`, `proposal_status`, `proposal_decided_by`, `proposal_note`, `created_by` |
| `task_management` | `WorkOrderStatusHistory` | — | — | `work_order`, `from_status`, `changed_by`, `reason` |
| `task_management` | `FormulaVersion` | `penalty_round_cap` | — | `description`, `created_by` |
| `task_management` | `WoBudgetRubric` | `suggested_tier` | — | `effort_rating`, `complexity_rating`, `uncertainty_rating`, `responsibility_rating`, `entered_by`, `entered_at` |
| `task_management` | `QualityInput` | `note` | — | `raw_quality`, `entered_by`, `last_modified_at`, `data_status` |
| `task_management` | `TimeInput` | — | `snapshot` | `total_relief_days`, `formula_version`, `calculated_at` |
| `task_management` | `CalculationRun` | `issues`, `is_published`, `published_at`, `published_by` | `error_detail` | `season`, `formula_version`, `triggered_by`, `status`, `records_processed`, `warnings_count`, `errors_count`, `notes` |
| `task_management` | `ScoreSnapshot` | `department`, `revision_rounds`, `delay_ratio`, `effective_deadline`, `first_submission_at` | — | `deliverable`, `member`, `formula_version`, `calculation_run`, `budget_tier`, `member_count`, `superseded_by`, `superseded_reason`, `created_by` |
| `task_management` | `RankingAuditLog` | — | — | `actor`, `old_value`, `new_value`, `reason` |
| `task_management` | `Submission` | — | — | `deliverable`, `submission_number`, `submitted_by`, `submission_note` |
| `task_management` | `SubmissionEvidence` | — | — | `submission`, `label`, `link_type`, `uploaded_by` |
| `task_management` | `Review` | — | — | `submission`, `reviewer`, `decision`, `review_note` |
| `task_management` | `ReviewRevisionRequest` | — | — | `review`, `attribution_reason` |
| `task_management` | `FirstCompleteSubmissionSnapshot` | — | — | `deliverable`, `submission`, `member_count` |
| `task_management` | `FcssMember` | — | — | `snapshot`, `member` |
| `tasks` | `Task` | `department`, `number`, `progress`, `current_phase`, `next_step`, `points`, `start_date`, `initial_due_date`, `deliverable`, `success_criteria`, `actual_deliverable`, `quality_mark`, `started_at`, `submitted_at`, `validated_at`, `validated_by`, `scored` | — | `status` |
