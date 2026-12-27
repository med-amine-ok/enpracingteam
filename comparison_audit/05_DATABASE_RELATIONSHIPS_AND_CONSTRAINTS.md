# 05 — Database Relationships, Cross-Module Links, Constraints & Indexes

- **Project A relationships:** 257 total (245 ForeignKey, 9 OneToOneField, 3 ManyToManyField, 56 with `CASCADE`).
- **Project B relationships:** 214 total (205 ForeignKey, 9 OneToOneField, 0 ManyToManyField, 44 with `CASCADE`).

## 1. Complete Relationship Comparison (Every FK, OneToOne, ManyToMany)

| Source Model | Field | Type | Target (A / B) | on_delete (A / B) | related_name (A / B) | Optional (A/B) | Cascade? | Status / Diff |
|---|---|---|---|---|---|---|---|---|
| `assistant.AssistantMessage` | `conversation` | ForeignKey | `Conversation` | `CASCADE` | `messages` | False/— | Yes | **Project A only** |
| `assistant.AssistantSource` | `uploaded_by` | ForeignKey | `settings.AUTH_USER_MODEL` | `PROTECT` | `assistant_sources` | False/— | No | **Project A only** |
| `assistant.Conversation` | `member` | ForeignKey | `settings.AUTH_USER_MODEL` | `CASCADE` | `assistant_conversations` | False/— | Yes | **Project A only** |
| `assistant.SourcePassage` | `source` | ForeignKey | `AssistantSource` | `CASCADE` | `passages` | False/— | Yes | **Project A only** |
| `bom.BomApprovalLog` | `actor` | ForeignKey | `members.Member` | `PROTECT` | `bom_approval_logs` | —/False | No | **Project B only** |
| `bom.BomApprovalLog` | `bom` | ForeignKey | `BomDocument` | `CASCADE` | `approval_logs` | —/False | Yes | **Project B only** |
| `bom.BomAssembly` | `owner_org_unit` | ForeignKey | `members.OrgUnit` | `SET_NULL` | `bom_assemblies` | —/True | No | **Project B only** |
| `bom.BomAssembly` | `section` | ForeignKey | `BomSection` | `CASCADE` | `assemblies` | —/False | Yes | **Project B only** |
| `bom.BomAssembly` | `subsystem` | ForeignKey | `subsystems.Subsystem` | `SET_NULL` | `bom_assemblies` | —/True | No | **Project B only** |
| `bom.BomCostItem` | `bom_line` | ForeignKey | `BomLine` | `CASCADE` | `cost_items` | —/False | Yes | **Project B only** |
| `bom.BomCostItem` | `catalog_part` | ForeignKey | `purchasing.Part` | `SET_NULL` | `bom_cost_items` | —/True | No | **Project B only** |
| `bom.BomCostItem` | `rate_catalog_item` | ForeignKey | `BomRateCatalogItem` | `SET_NULL` | `cost_items` | —/True | No | **Project B only** |
| `bom.BomDocument` | `approved_by` | ForeignKey | `members.Member` | `PROTECT` | `approved_boms` | —/True | No | **Project B only** |
| `bom.BomDocument` | `created_by` | ForeignKey | `members.Member` | `PROTECT` | `created_boms` | —/False | No | **Project B only** |
| `bom.BomDocument` | `previous_revision` | ForeignKey | `self` | `SET_NULL` | `next_revisions` | —/True | No | **Project B only** |
| `bom.BomDocument` | `project` | ForeignKey | `projects.Project` | `PROTECT` | `boms` | —/False | No | **Project B only** |
| `bom.BomDocument` | `submitted_by` | ForeignKey | `members.Member` | `PROTECT` | `submitted_boms` | —/True | No | **Project B only** |
| `bom.BomDocument` | `template` | ForeignKey | `BomTemplate` | `PROTECT` | `documents` | —/False | No | **Project B only** |
| `bom.BomLine` | `assembly` | ForeignKey | `BomAssembly` | `CASCADE` | `lines` | —/False | Yes | **Project B only** |
| `bom.BomLine` | `catalog_part` | ForeignKey | `purchasing.Part` | `SET_NULL` | `bom_lines` | —/True | No | **Project B only** |
| `bom.BomLine` | `created_by` | ForeignKey | `members.Member` | `SET_NULL` | `created_bom_lines` | —/True | No | **Project B only** |
| `bom.BomLine` | `owner_org_unit` | ForeignKey | `members.OrgUnit` | `SET_NULL` | `bom_lines` | —/True | No | **Project B only** |
| `bom.BomLine` | `subsystem` | ForeignKey | `subsystems.Subsystem` | `SET_NULL` | `bom_lines` | —/True | No | **Project B only** |
| `bom.BomLine` | `updated_by` | ForeignKey | `members.Member` | `SET_NULL` | `updated_bom_lines` | —/True | No | **Project B only** |
| `bom.BomRateCatalogItem` | `project` | ForeignKey | `projects.Project` | `CASCADE` | `bom_rate_catalog_items` | —/True | Yes | **Project B only** |
| `bom.BomSection` | `bom` | ForeignKey | `BomDocument` | `CASCADE` | `sections` | —/False | Yes | **Project B only** |
| `communication.Announcement` | `org_unit` | ForeignKey | `members.OrgUnit` | `PROTECT` | `announcements` | True/True | No | Identical |
| `communication.Announcement` | `posted_by` | ForeignKey | `members.Member` | `PROTECT` | `announcements` | False/False | No | Identical |
| `communication.MediaContact` | `handled_by` | ForeignKey | `members.Member` | `PROTECT` | `media_contacts` | True/True | No | Identical |
| `communication.Notification` | `actor` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `communication.Notification` | `member` | ForeignKey | `members.Member` | `CASCADE` | `notifications` | False/False | Yes | Identical |
| `communication.NotificationLog` | `recipient` | ForeignKey | `members.Member` | `SET_NULL` | `notification_logs` | —/True | No | **Project B only** |
| `discipline.Exclusion` | `decided_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `discipline.Exclusion` | `member` | ForeignKey | `members.Member` | `CASCADE` | `exclusions` | False/— | Yes | **Project A only** |
| `discipline.Exclusion` | `proposed_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `discipline.Exclusion` | `warning` | ForeignKey | `MemberWarning` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `discipline.MemberWarning` | `cancelled_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `discipline.MemberWarning` | `council` | ForeignKey | `meetings.Meeting` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `discipline.MemberWarning` | `council_decided_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `discipline.MemberWarning` | `issued_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `discipline.MemberWarning` | `member` | ForeignKey | `members.Member` | `CASCADE` | `warnings` | False/— | Yes | **Project A only** |
| `discipline.MemberWarning` | `project` | ForeignKey | `projects.Project` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `discipline.MemberWarning` | `report` | ForeignKey | `Report` | `SET_NULL` | `warnings` | True/— | No | **Project A only** |
| `discipline.Report` | `handled_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `discipline.Report` | `member` | ForeignKey | `members.Member` | `CASCADE` | `discipline_reports` | False/— | Yes | **Project A only** |
| `discipline.Report` | `reported_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `documents.Document` | `current_version` | ForeignKey | `DocumentVersion` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `documents.Document` | `org_unit` | ForeignKey | `members.OrgUnit` | `PROTECT` | `documents` | True/True | No | Identical |
| `documents.Document` | `project` | ForeignKey | `projects.Project` | `PROTECT` | `documents` | True/— | No | **Project A only** |
| `documents.Document` | `subsystem` | ForeignKey | `subsystems.Subsystem` | `PROTECT` | `documents` | True/True | No | Identical |
| `documents.Document` | `uploaded_by` | ForeignKey | `members.Member` | `PROTECT` | `documents` | False/False | No | Identical |
| `documents.DocumentVersion` | `document` | ForeignKey | `Document` | `CASCADE` | `versions` | False/— | Yes | **Project A only** |
| `documents.DocumentVersion` | `reviewed_by` | ForeignKey | `settings.AUTH_USER_MODEL` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `documents.DocumentVersion` | `uploaded_by` | ForeignKey | `settings.AUTH_USER_MODEL` | `PROTECT` | `document_versions` | False/— | No | **Project A only** |
| `documents.LessonLearned` | `author` | ForeignKey | `settings.AUTH_USER_MODEL` | `PROTECT` | `lessons` | False/— | No | **Project A only** |
| `documents.LessonLearned` | `org_unit` | ForeignKey | `members.OrgUnit` | `PROTECT` | `lessons` | True/— | No | **Project A only** |
| `documents.LessonLearned` | `project` | ForeignKey | `projects.Project` | `SET_NULL` | `lessons` | True/— | No | **Project A only** |
| `engagement.Objective` | `assessed_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `engagement.Objective` | `member` | ForeignKey | `members.Member` | `CASCADE` | `objectives` | False/— | Yes | **Project A only** |
| `engagement.Objective` | `set_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `engagement.Training` | `member` | ForeignKey | `members.Member` | `CASCADE` | `trainings` | False/— | Yes | **Project A only** |
| `engagement.Training` | `session` | ForeignKey | `meetings.Meeting` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `engagement.Training` | `updated_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `engagement.VolunteeringActivity` | `decided_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `engagement.VolunteeringActivity` | `organiser` | ForeignKey | `members.Member` | `PROTECT` | `organised_volunteering` | False/— | No | **Project A only** |
| `engagement.VolunteeringActivity` | `participants` | ManyToManyField | `members.Member` | `N/A` | `volunteering` | False/— | No | **Project A only** |
| `equipment.Equipment` | `borrowed_by` | ForeignKey | `members.Member` | `SET_NULL` | `borrowed_equipment` | —/True | No | **Project B only** |
| `equipment.EquipmentCertification` | `equipment` | ForeignKey | `Equipment` | `CASCADE` | `certifications` | False/— | Yes | **Project A only** |
| `equipment.EquipmentCertification` | `granted_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `equipment.EquipmentCertification` | `member` | ForeignKey | `members.Member` | `CASCADE` | `equipment_certifications` | False/— | Yes | **Project A only** |
| `equipment.EquipmentCertification` | `revoked_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `equipment.EquipmentLoan` | `borrower` | ForeignKey | `members.Member` | `PROTECT` | `equipment_loans` | False/— | No | **Project A only** |
| `equipment.EquipmentLoan` | `decided_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `equipment.EquipmentLoan` | `equipment` | ForeignKey | `Equipment` | `CASCADE` | `loans` | False/— | Yes | **Project A only** |
| `equipment.EquipmentLoan` | `received_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `equipment.EquipmentMaintenance` | `equipment` | ForeignKey | `Equipment` | `CASCADE` | `maintenance_logs` | False/False | Yes | Identical |
| `equipment.EquipmentMaintenance` | `performed_by` | ForeignKey | `members.Member` | `PROTECT` | `equipment_maintenance_performed` | False/False | No | Identical |
| `equipment.EquipmentReservation` | `cancelled_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `equipment.EquipmentReservation` | `equipment` | ForeignKey | `Equipment` | `CASCADE` | `reservations` | False/False | Yes | Identical |
| `equipment.EquipmentReservation` | `reserved_by` | ForeignKey | `members.Member` | `PROTECT` | `equipment_reservations` | False/False | No | Identical |
| `finance.Budget` | `org_unit` | ForeignKey | `members.OrgUnit` | `PROTECT` | `budgets` | False/False | No | Identical |
| `finance.BudgetBlock` | `project` | ForeignKey | `projects.Project` | `SET_NULL` | `budget_blocks` | —/True | No | **Project B only** |
| `finance.BudgetItem` | `block` | ForeignKey | `BudgetBlock` | `PROTECT` | `items` | —/False | No | **Project B only** |
| `finance.BudgetItem` | `project` | ForeignKey | `projects.Project` | `SET_NULL` | `budget_items` | —/True | No | **Project B only** |
| `finance.Expense` | `budget` | ForeignKey | `Budget` | `PROTECT` | `expenses` | True/False | No | Differs: nullability |
| `finance.Expense` | `invoice` | ForeignKey | `purchasing.Invoice` | `PROTECT` | `expenses` | True/True | No | Identical |
| `finance.Expense` | `purchase_order` | ForeignKey | `purchasing.PurchaseOrder` | `PROTECT` | `expenses` | True/True | No | Identical |
| `finance.Expense` | `recorded_by` | ForeignKey | `members.Member` | `PROTECT` | `recorded_expenses` | False/False | No | Identical |
| `finance.Sponsorship` | `managed_by` | ForeignKey | `members.Member` | `PROTECT` | `sponsorships` | True/True | No | Identical |
| `inventory.StockItem` | `part` | ForeignKey | `purchasing.Part` | `PROTECT` | `stock_items` | False/False | No | Identical |
| `inventory.StockMovement` | `deliverable` | ForeignKey | `task_management.Deliverable` | `SET_NULL` | `stock_movements` | —/True | No | **Project B only** |
| `inventory.StockMovement` | `handed_to` | ForeignKey | `members.Member` | `SET_NULL` | `stock_received` | True/— | No | **Project A only** |
| `inventory.StockMovement` | `moved_by` | ForeignKey | `members.Member` | `PROTECT` | `stock_movements` | False/False | No | Identical |
| `inventory.StockMovement` | `related_purchase_order` | ForeignKey | `purchasing.PurchaseOrder` | `PROTECT` | `stock_movements` | True/True | No | Identical |
| `inventory.StockMovement` | `related_task` | ForeignKey | `tasks.Task` | `SET_NULL` | `stock_movements` | True/True | No | Identical |
| `inventory.StockMovement` | `stock_item` | ForeignKey | `StockItem` | `PROTECT` | `movements` | False/False | No | Identical |
| `meetings.Attendance` | `excuse_decided_by` | ForeignKey | `settings.AUTH_USER_MODEL` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `meetings.Attendance` | `marked_by` | ForeignKey | `settings.AUTH_USER_MODEL` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `meetings.Attendance` | `meeting` | ForeignKey | `Meeting` | `CASCADE` | `attendances` | False/— | Yes | **Project A only** |
| `meetings.Attendance` | `member` | ForeignKey | `settings.AUTH_USER_MODEL` | `CASCADE` | `attendances` | False/— | Yes | **Project A only** |
| `meetings.Meeting` | `attendance_confirmed_by` | ForeignKey | `settings.AUTH_USER_MODEL` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `meetings.Meeting` | `created_by` | ForeignKey | `settings.AUTH_USER_MODEL` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `meetings.Meeting` | `invited_units` | ManyToManyField | `members.OrgUnit` | `N/A` | `invited_meetings` | True/— | No | **Project A only** |
| `meetings.Meeting` | `org_unit` | ForeignKey | `members.OrgUnit` | `PROTECT` | `meetings` | True/— | No | **Project A only** |
| `meetings.Meeting` | `organiser` | ForeignKey | `settings.AUTH_USER_MODEL` | `PROTECT` | `organised_meetings` | False/— | No | **Project A only** |
| `meetings.MeetingAction` | `created_by` | ForeignKey | `settings.AUTH_USER_MODEL` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `meetings.MeetingAction` | `meeting` | ForeignKey | `Meeting` | `CASCADE` | `actions` | False/— | Yes | **Project A only** |
| `meetings.MeetingAction` | `responsible` | ForeignKey | `settings.AUTH_USER_MODEL` | `SET_NULL` | `meeting_actions` | True/— | No | **Project A only** |
| `meetings.MeetingAction` | `task` | ForeignKey | `tasks.Task` | `SET_NULL` | `meeting_actions` | True/— | No | **Project A only** |
| `meetings.MeetingDecision` | `created_by` | ForeignKey | `settings.AUTH_USER_MODEL` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `meetings.MeetingDecision` | `meeting` | ForeignKey | `Meeting` | `CASCADE` | `decisions` | False/— | Yes | **Project A only** |
| `members.AlumniProfile` | `member` | OneToOneField | `Member` | `CASCADE` | `alumni_profile` | False/False | Yes | Identical |
| `members.LoginOTP` | `member` | ForeignKey | `settings.AUTH_USER_MODEL` | `CASCADE` | `login_otps` | False/False | Yes | Identical |
| `members.Membership` | `member` | ForeignKey | `Member` | `PROTECT` | `memberships` | False/False | No | Identical |
| `members.Membership` | `org_unit` | ForeignKey | `OrgUnit` | `PROTECT` | `memberships` | False/False | No | Identical |
| `members.Membership` | `role` | ForeignKey | `Role` | `PROTECT` | `memberships` | False/False | No | Identical |
| `members.Membership` | `subsystem` | ForeignKey | `subsystems.Subsystem` | `SET_NULL` | `memberships` | True/True | No | Identical |
| `members.OrgUnit` | `head_member` | ForeignKey | `members.Member` | `SET_NULL` | `headed_units` | —/True | No | **Project B only** |
| `members.OrgUnit` | `parent` | ForeignKey | `self` | `PROTECT` | `children` | True/True | No | Identical |
| `members.Role` | `permission_group` | ForeignKey | `auth.Group` | `PROTECT` | `erp_roles` | —/True | No | **Project B only** |
| `members.Role` | `project` | ForeignKey | `projects.Project` | `CASCADE` | `custom_roles` | —/True | Yes | **Project B only** |
| `projects.Project` | `departments` | ManyToManyField | `members.OrgUnit` | `N/A` | `participating_projects` | True/— | No | **Project A only** |
| `projects.Project` | `org_unit` | ForeignKey | `members.OrgUnit` | `PROTECT` | `projects` | False/False | No | Identical |
| `projects.Project` | `parent_project` | ForeignKey | `self` | `PROTECT` | `sub_projects` | —/True | No | **Project B only** |
| `projects.Project` | `project_manager` | ForeignKey | `members.Member` | `PROTECT` | `managed_projects` | True/True | No | Identical |
| `projects.Project` | `season` | ForeignKey | `task_management.Season` | `SET_NULL` | `projects` | True/True | No | Identical |
| `projects.ProjectMember` | `assigned_by` | ForeignKey | `members.Member` | `SET_NULL` | `assigned_project_members` | —/True | No | **Project B only** |
| `projects.ProjectMember` | `member` | ForeignKey | `members.Member` | `PROTECT` | `project_memberships` | False/False | No | Identical |
| `projects.ProjectMember` | `org_unit` | ForeignKey | `members.OrgUnit` | `PROTECT` | `project_member_assignments` | —/True | No | **Project B only** |
| `projects.ProjectMember` | `project` | ForeignKey | `Project` | `CASCADE` | `members` | False/False | Yes | Identical |
| `projects.ProjectMember` | `role_ref` | ForeignKey | `members.Role` | `PROTECT` | `project_memberships` | —/True | No | **Project B only** |
| `projects.ProjectWizardDraft` | `committed_project` | ForeignKey | `Project` | `SET_NULL` | `source_wizard_drafts` | —/True | No | **Project B only** |
| `projects.ProjectWizardDraft` | `created_by` | ForeignKey | `members.Member` | `PROTECT` | `wizard_drafts` | —/False | No | **Project B only** |
| `purchasing.Invoice` | `supplier` | ForeignKey | `Supplier` | `PROTECT` | `invoices` | False/False | No | Identical |
| `purchasing.InvoiceLineItem` | `invoice` | ForeignKey | `Invoice` | `CASCADE` | `line_items` | False/False | Yes | Identical |
| `purchasing.OrderBatch` | `created_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `purchasing.OrderBatch` | `supplier` | ForeignKey | `Supplier` | `PROTECT` | `order_batches` | False/— | No | **Project A only** |
| `purchasing.Part` | `org_unit` | ForeignKey | `members.OrgUnit` | `PROTECT` | `parts` | True/True | No | Identical |
| `purchasing.Part` | `subsystem` | ForeignKey | `subsystems.Subsystem` | `PROTECT` | `parts` | True/True | No | Identical |
| `purchasing.PurchaseOrder` | `batch` | ForeignKey | `OrderBatch` | `PROTECT` | `orders` | True/— | No | **Project A only** |
| `purchasing.PurchaseOrder` | `purchase_request` | ForeignKey | `PurchaseRequest` | `PROTECT` | `orders` | False/False | No | Identical |
| `purchasing.PurchaseOrder` | `shipping_address` | ForeignKey | `ShippingAddress` | `PROTECT` | `orders` | True/True | No | Identical |
| `purchasing.PurchaseOrder` | `supplier` | ForeignKey | `Supplier` | `PROTECT` | `orders` | False/False | No | Identical |
| `purchasing.PurchaseRequest` | `bom_cost_item` | ForeignKey | `bom.BomCostItem` | `SET_NULL` | `purchase_requests` | —/True | No | **Project B only** |
| `purchasing.PurchaseRequest` | `bom_line` | ForeignKey | `bom.BomLine` | `SET_NULL` | `purchase_requests` | —/True | No | **Project B only** |
| `purchasing.PurchaseRequest` | `org_unit` | ForeignKey | `members.OrgUnit` | `PROTECT` | `purchase_requests` | True/— | No | **Project A only** |
| `purchasing.PurchaseRequest` | `part` | ForeignKey | `Part` | `PROTECT` | `purchase_requests` | False/False | No | Identical |
| `purchasing.PurchaseRequest` | `requested_by` | ForeignKey | `members.Member` | `PROTECT` | `purchase_requests` | False/False | No | Identical |
| `purchasing.PurchaseRequest` | `subsystem` | ForeignKey | `subsystems.Subsystem` | `PROTECT` | `purchase_requests` | True/— | No | **Project A only** |
| `purchasing.PurchaseRequest` | `suggested_supplier` | ForeignKey | `Supplier` | `SET_NULL` | `suggested_in` | True/— | No | **Project A only** |
| `purchasing.PurchaseRequestEvent` | `actor` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `purchasing.PurchaseRequestEvent` | `purchase_request` | ForeignKey | `PurchaseRequest` | `CASCADE` | `events` | False/— | Yes | **Project A only** |
| `purchasing.ShippingAddress` | `contacted_by` | ForeignKey | `members.Member` | `PROTECT` | `shipping_addresses` | True/True | No | Identical |
| `purchasing.Supplier` | `contacted_by` | ForeignKey | `members.Member` | `PROTECT` | `suppliers_contacted` | True/True | No | Identical |
| `ranking.ContributionPoint` | `decided_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `ranking.ContributionPoint` | `member` | ForeignKey | `members.Member` | `CASCADE` | `contribution_points` | False/— | Yes | **Project A only** |
| `ranking.ContributionPoint` | `proposed_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `ranking.MonthlyAssessment` | `assessed_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `ranking.MonthlyAssessment` | `member` | ForeignKey | `members.Member` | `CASCADE` | `monthly_assessments` | False/— | Yes | **Project A only** |
| `ranking.MonthlyScore` | `member` | ForeignKey | `members.Member` | `CASCADE` | `monthly_scores` | False/— | Yes | **Project A only** |
| `ranking.MonthlyScore` | `publication` | ForeignKey | `RankingPublication` | `CASCADE` | `scores` | False/— | Yes | **Project A only** |
| `ranking.RankingPublication` | `published_by` | ForeignKey | `members.Member` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `reporting.SavedReport` | `created_by` | ForeignKey | `members.Member` | `CASCADE` | `saved_reports` | False/False | Yes | Identical |
| `subsystems.LifecycleStep` | `project` | ForeignKey | `projects.Project` | `CASCADE` | `custom_lifecycle_steps` | —/True | Yes | **Project B only** |
| `subsystems.MemberSubsystem` | `member` | ForeignKey | `members.Member` | `PROTECT` | `subsystem_assignments` | False/False | No | Identical |
| `subsystems.MemberSubsystem` | `subsystem` | ForeignKey | `Subsystem` | `CASCADE` | `member_assignments` | False/False | Yes | Identical |
| `subsystems.Subsystem` | `org_unit` | ForeignKey | `members.OrgUnit` | `PROTECT` | `subsystems` | False/False | No | Identical |
| `subsystems.Subsystem` | `parent_subsystem` | ForeignKey | `self` | `PROTECT` | `children` | True/True | No | Identical |
| `subsystems.Subsystem` | `project` | ForeignKey | `projects.Project` | `PROTECT` | `subsystems` | False/False | No | Identical |
| `subsystems.SubsystemStatusHistory` | `changed_by` | ForeignKey | `members.Member` | `SET_NULL` | `subsystem_status_changes` | —/True | No | **Project B only** |
| `subsystems.SubsystemStatusHistory` | `subsystem` | ForeignKey | `Subsystem` | `CASCADE` | `status_history` | —/False | Yes | **Project B only** |
| `subsystems.SubsystemStatusHistory` | `work_order` | ForeignKey | `task_management.WorkOrder` | `SET_NULL` | `subsystem_status_changes` | —/True | No | **Project B only** |
| `subsystems.SubsystemStepProgress` | `lifecycle_step` | ForeignKey | `LifecycleStep` | `PROTECT` | `progress_rows` | False/False | No | Identical |
| `subsystems.SubsystemStepProgress` | `subsystem` | ForeignKey | `Subsystem` | `CASCADE` | `step_progress` | False/False | Yes | Identical |
| `subsystems.SubsystemStepProgress` | `validated_by` | ForeignKey | `members.Member` | `PROTECT` | `validated_steps` | True/True | No | Identical |
| `task_management.ActivityLog` | `actor` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`activity_logs` | True/True | No | Differs: target, related_name |
| `task_management.ActivityLog` | `deliverable` | ForeignKey | `Deliverable` | `SET_NULL` | `activity` | True/— | No | **Project A only** |
| `task_management.ActivityLog` | `work_order` | ForeignKey | `WorkOrder` | `SET_NULL` | `activity` | True/— | No | **Project A only** |
| `task_management.Assignment` | `assigned_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`assigned_deliverables` | True/True | No | Differs: target, related_name |
| `task_management.Assignment` | `deliverable` | ForeignKey | A:`Deliverable` / B:`task_management.Deliverable` | `CASCADE` | `assignments` | False/False | Yes | Differs: target |
| `task_management.Assignment` | `member` | ForeignKey | A:`MEMBER` / B:`members.Member` | `PROTECT` | A:`work_assignments` / B:`assignments` | False/False | No | Differs: target, related_name |
| `task_management.AssignmentHistory` | `changed_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`assignment_history_changes` | True/True | No | Differs: target, related_name |
| `task_management.AssignmentHistory` | `deliverable` | ForeignKey | A:`Deliverable` / B:`task_management.Deliverable` | `CASCADE` | `assignment_history` | False/False | Yes | Differs: target |
| `task_management.AssignmentHistory` | `member` | ForeignKey | A:`MEMBER` / B:`members.Member` | `PROTECT` | A:`+` / B:`assignment_history` | False/False | No | Differs: target, related_name |
| `task_management.Blocker` | `deliverable` | ForeignKey | A:`Deliverable` / B:`task_management.Deliverable` | `SET_NULL` | `blockers` | True/True | No | Differs: target |
| `task_management.Blocker` | `dependency_link` | ForeignKey | A:`DependencyLink` / B:`task_management.DependencyLink` | `SET_NULL` | `blockers` | True/True | No | Differs: target |
| `task_management.Blocker` | `milestone` | ForeignKey | A:`Milestone` / B:`task_management.Milestone` | `SET_NULL` | `blockers` | True/True | No | Differs: target |
| `task_management.Blocker` | `previous` | ForeignKey | `self` | `SET_NULL` | `recurrences` | True/— | No | **Project A only** |
| `task_management.Blocker` | `reported_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`reported_blockers` | True/True | No | Differs: target, related_name |
| `task_management.Blocker` | `resolved_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`resolved_blockers` | True/True | No | Differs: target, related_name |
| `task_management.Blocker` | `resolver` | ForeignKey | `MEMBER` | `SET_NULL` | `blockers_to_resolve` | True/— | No | **Project A only** |
| `task_management.Blocker` | `responsible_unit` | ForeignKey | `members.OrgUnit` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `task_management.Blocker` | `work_order` | ForeignKey | A:`WorkOrder` / B:`task_management.WorkOrder` | `SET_NULL` | `blockers` | True/True | No | Differs: target |
| `task_management.BlockerInvolvement` | `blocker` | ForeignKey | `Blocker` | `CASCADE` | `involvements` | False/False | Yes | Identical |
| `task_management.BlockerInvolvement` | `member` | ForeignKey | A:`MEMBER` / B:`members.Member` | `PROTECT` | A:`+` / B:`blocker_involvements` | False/False | No | Differs: target, related_name |
| `task_management.BlockerResolution` | `blocker` | OneToOneField | `Blocker` | `CASCADE` | `resolution` | —/False | Yes | **Project B only** |
| `task_management.BlockerResolution` | `related_blocker` | ForeignKey | `Blocker` | `SET_NULL` | `related_resolutions` | —/True | No | **Project B only** |
| `task_management.BlockerResolution` | `resolved_by` | ForeignKey | `members.Member` | `SET_NULL` | `blocker_resolutions` | —/True | No | **Project B only** |
| `task_management.BlockerValidation` | `blocker` | OneToOneField | `Blocker` | `CASCADE` | `validation` | False/False | Yes | Identical |
| `task_management.BlockerValidation` | `validated_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`blocker_validations` | True/True | No | Differs: target, related_name |
| `task_management.CalculationRun` | `formula_version` | ForeignKey | `FormulaVersion` | `PROTECT` | A:`runs` / B:`calculation_runs` | False/False | No | Differs: related_name |
| `task_management.CalculationRun` | `published_by` | ForeignKey | `MEMBER` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `task_management.CalculationRun` | `season` | ForeignKey | `task_management.Season` | `PROTECT` | A:`+` / B:`calculation_runs` | False/False | No | Differs: related_name |
| `task_management.CalculationRun` | `triggered_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`triggered_calculation_runs` | True/True | No | Differs: target, related_name |
| `task_management.Deliverable` | `created_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`created_deliverables` | True/True | No | Differs: target, related_name |
| `task_management.Deliverable` | `lifecycle_step` | ForeignKey | `subsystems.LifecycleStep` | `SET_NULL` | `deliverables` | —/True | No | **Project B only** |
| `task_management.Deliverable` | `proposal_decided_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`decided_deliverable_inline_proposals` | True/True | No | Differs: target, related_name |
| `task_management.Deliverable` | `proposed_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | `proposed_deliverables` | True/True | No | Differs: target |
| `task_management.Deliverable` | `subsystem` | ForeignKey | `subsystems.Subsystem` | `SET_NULL` | `deliverables` | —/True | No | **Project B only** |
| `task_management.Deliverable` | `work_order` | ForeignKey | A:`WorkOrder` / B:`task_management.WorkOrder` | `PROTECT` | `deliverables` | False/False | No | Differs: target |
| `task_management.DeliverableProgressLog` | `deliverable` | ForeignKey | `Deliverable` | `CASCADE` | A:`progress_log` / B:`progress_logs` | False/False | Yes | Differs: related_name |
| `task_management.DeliverableProgressLog` | `recorded_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`progress_log_entries` | True/True | No | Differs: target, related_name |
| `task_management.DeliverableProposal` | `decided_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`decided_deliverable_proposals` | True/True | No | Differs: target, related_name |
| `task_management.DeliverableProposal` | `deliverable` | ForeignKey | `Deliverable` | `CASCADE` | `proposals` | False/False | Yes | Identical |
| `task_management.DeliverableProposal` | `proposed_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`deliverable_proposals` | True/True | No | Differs: target, related_name |
| `task_management.DeliverableWeightSnapshot` | `deliverable` | ForeignKey | `Deliverable` | `CASCADE` | `weight_snapshots` | False/False | Yes | Identical |
| `task_management.DeliverableWeightSnapshot` | `snapshotted_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`weight_snapshots` | True/True | No | Differs: target, related_name |
| `task_management.DeliverableWeightSnapshot` | `work_order` | ForeignKey | A:`WorkOrder` / B:`task_management.WorkOrder` | `CASCADE` | `weight_snapshots` | False/False | Yes | Differs: target |
| `task_management.DependencyLink` | `approved_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`approved_dependency_links` | True/True | No | Differs: target, related_name |
| `task_management.DependencyLink` | `cancelled_by` | ForeignKey | `MEMBER` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `task_management.DependencyLink` | `created_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`created_dependency_links` | True/True | No | Differs: target, related_name |
| `task_management.DependencyLink` | `dependent` | ForeignKey | A:`Deliverable` / B:`task_management.Deliverable` | `PROTECT` | A:`prerequisite_links` / B:`dependent_links` | False/False | No | Differs: target, related_name |
| `task_management.DependencyLink` | `manual_release_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`manually_released_links` | True/True | No | Differs: target, related_name |
| `task_management.DependencyLink` | `prerequisite` | ForeignKey | A:`Deliverable` / B:`task_management.Deliverable` | `PROTECT` | A:`dependents_links` / B:`prerequisite_links` | False/False | No | Differs: target, related_name |
| `task_management.DependencyLink` | `release_milestone` | ForeignKey | A:`Milestone` / B:`task_management.Milestone` | A:`PROTECT` / B:`SET_NULL` | `dependency_links` | True/True | No | Differs: target, on_delete |
| `task_management.DependencyMilestoneRelease` | `dependency_link` | OneToOneField | `DependencyLink` | `CASCADE` | `milestone_release` | —/False | Yes | **Project B only** |
| `task_management.DependencyMilestoneRelease` | `milestone` | ForeignKey | `task_management.Milestone` | `PROTECT` | `milestone_releases` | —/False | No | **Project B only** |
| `task_management.DependencyMilestoneRelease` | `verified_by` | ForeignKey | `members.Member` | `SET_NULL` | `verified_milestone_releases` | —/True | No | **Project B only** |
| `task_management.DependencyProposal` | `decided_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`decided_dependency_proposals` | True/True | No | Differs: target, related_name |
| `task_management.DependencyProposal` | `dependency_link` | ForeignKey | `DependencyLink` | `SET_NULL` | `proposals` | True/True | No | Identical |
| `task_management.DependencyProposal` | `proposed_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`dependency_proposals` | True/True | No | Differs: target, related_name |
| `task_management.DependencyProposal` | `proposed_dependent` | ForeignKey | A:`Deliverable` / B:`task_management.Deliverable` | `CASCADE` | A:`+` / B:`proposed_as_dependent` | False/False | Yes | Differs: target, related_name |
| `task_management.DependencyProposal` | `proposed_milestone` | ForeignKey | A:`Milestone` / B:`task_management.Milestone` | `SET_NULL` | A:`+` / B:`dependency_proposals` | True/True | No | Differs: target, related_name |
| `task_management.DependencyProposal` | `proposed_prerequisite` | ForeignKey | A:`Deliverable` / B:`task_management.Deliverable` | `CASCADE` | A:`+` / B:`proposed_as_prerequisite` | False/False | Yes | Differs: target, related_name |
| `task_management.DependencyReliefInterval` | `approved_by` | ForeignKey | `members.Member` | `SET_NULL` | `approved_relief_intervals` | —/True | No | **Project B only** |
| `task_management.DependencyReliefInterval` | `deliverable` | ForeignKey | `task_management.Deliverable` | `PROTECT` | `relief_intervals` | —/False | No | **Project B only** |
| `task_management.DependencyReliefInterval` | `dependency_link` | ForeignKey | `DependencyLink` | `PROTECT` | `relief_intervals` | —/False | No | **Project B only** |
| `task_management.DependencyReliefInterval` | `validated_by` | ForeignKey | `members.Member` | `SET_NULL` | `validated_relief_intervals` | —/True | No | **Project B only** |
| `task_management.FcssMember` | `member` | ForeignKey | A:`MEMBER` / B:`members.Member` | `PROTECT` | A:`+` / B:`fcss_entries` | False/False | No | Differs: target, related_name |
| `task_management.FcssMember` | `snapshot` | ForeignKey | `FirstCompleteSubmissionSnapshot` | `CASCADE` | `members` | False/False | Yes | Identical |
| `task_management.FirstCompleteSubmissionSnapshot` | `deliverable` | OneToOneField | A:`Deliverable` / B:`task_management.Deliverable` | `PROTECT` | A:`first_complete` / B:`fcss` | False/False | No | Differs: target, related_name |
| `task_management.FirstCompleteSubmissionSnapshot` | `submission` | OneToOneField | `Submission` | `PROTECT` | A:`+` / B:`fcss` | False/False | No | Differs: related_name |
| `task_management.FormulaVersion` | `created_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`created_formula_versions` | True/True | No | Differs: target, related_name |
| `task_management.ManualDependencyReleaseAudit` | `dependency_link` | ForeignKey | `DependencyLink` | `PROTECT` | A:`manual_releases` / B:`manual_release_audits` | False/False | No | Differs: related_name |
| `task_management.ManualDependencyReleaseAudit` | `released_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`manual_release_audits` | True/True | No | Differs: target, related_name |
| `task_management.Milestone` | `cancelled_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`cancelled_milestones` | True/True | No | Differs: target, related_name |
| `task_management.Milestone` | `completed_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`completed_milestones` | True/True | No | Differs: target, related_name |
| `task_management.Milestone` | `created_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`created_milestones` | True/True | No | Differs: target, related_name |
| `task_management.Milestone` | `deliverable` | ForeignKey | A:`Deliverable` / B:`task_management.Deliverable` | `CASCADE` | `milestones` | False/False | Yes | Differs: target |
| `task_management.MilestoneHistory` | `changed_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`milestone_history_entries` | True/True | No | Differs: target, related_name |
| `task_management.MilestoneHistory` | `milestone` | ForeignKey | `Milestone` | `CASCADE` | `history` | False/False | Yes | Identical |
| `task_management.ProjectDepartment` | `org_unit` | ForeignKey | `members.OrgUnit` | `PROTECT` | `project_participations` | False/False | No | Identical |
| `task_management.ProjectDepartment` | `project` | ForeignKey | `projects.Project` | `CASCADE` | `department_participations` | False/False | Yes | Identical |
| `task_management.QualityInput` | `deliverable` | OneToOneField | `task_management.Deliverable` | `PROTECT` | `quality_input` | False/False | No | Identical |
| `task_management.QualityInput` | `entered_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`entered_quality_inputs` | True/True | No | Differs: target, related_name |
| `task_management.RankingAuditLog` | `actor` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`ranking_audit_logs` | True/True | No | Differs: target, related_name |
| `task_management.ReliefInterval` | `blocker` | ForeignKey | `task_management.Blocker` | `PROTECT` | `relief_intervals` | True/— | No | **Project A only** |
| `task_management.ReliefInterval` | `claimed_by` | ForeignKey | `MEMBER` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `task_management.ReliefInterval` | `decided_by` | ForeignKey | `MEMBER` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `task_management.ReliefInterval` | `deliverable` | ForeignKey | `Deliverable` | `PROTECT` | `relief_intervals` | False/— | No | **Project A only** |
| `task_management.ReliefInterval` | `dependency_link` | ForeignKey | `DependencyLink` | `PROTECT` | `relief_intervals` | True/— | No | **Project A only** |
| `task_management.Review` | `reviewer` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`reviews` | True/True | No | Differs: target, related_name |
| `task_management.Review` | `submission` | A:OneToOneField / B:ForeignKey | `Submission` | `PROTECT` | A:`review` / B:`reviews` | False/False | No | Differs: type, related_name |
| `task_management.ReviewRevisionRequest` | `review` | A:OneToOneField / B:ForeignKey | `Review` | `CASCADE` | A:`revision` / B:`revision_requests` | False/False | Yes | Differs: type, related_name |
| `task_management.ScoreSnapshot` | `calculation_run` | ForeignKey | `CalculationRun` | `SET_NULL` | A:`snapshots` / B:`score_snapshots` | True/True | No | Differs: related_name |
| `task_management.ScoreSnapshot` | `created_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`created_score_snapshots` | True/True | No | Differs: target, related_name |
| `task_management.ScoreSnapshot` | `deliverable` | ForeignKey | `task_management.Deliverable` | `PROTECT` | A:`+` / B:`score_snapshots` | False/False | No | Differs: related_name |
| `task_management.ScoreSnapshot` | `department` | ForeignKey | `members.OrgUnit` | `SET_NULL` | `+` | True/— | No | **Project A only** |
| `task_management.ScoreSnapshot` | `formula_version` | ForeignKey | `FormulaVersion` | `PROTECT` | A:`+` / B:`score_snapshots` | False/False | No | Differs: related_name |
| `task_management.ScoreSnapshot` | `member` | ForeignKey | A:`MEMBER` / B:`members.Member` | `PROTECT` | A:`+` / B:`score_snapshots` | False/False | No | Differs: target, related_name |
| `task_management.ScoreSnapshot` | `superseded_by` | ForeignKey | `self` | `SET_NULL` | A:`+` / B:`supersedes` | True/True | No | Differs: related_name |
| `task_management.Submission` | `deliverable` | ForeignKey | A:`Deliverable` / B:`task_management.Deliverable` | `PROTECT` | `submissions` | False/False | No | Differs: target |
| `task_management.Submission` | `submitted_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`submissions` | True/True | No | Differs: target, related_name |
| `task_management.SubmissionEvidence` | `submission` | ForeignKey | `Submission` | `CASCADE` | `evidence` | False/False | Yes | Identical |
| `task_management.SubmissionEvidence` | `uploaded_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`uploaded_evidence` | True/True | No | Differs: target, related_name |
| `task_management.TimeInput` | `deliverable` | OneToOneField | `task_management.Deliverable` | `PROTECT` | `time_input` | False/False | No | Identical |
| `task_management.TimeInput` | `formula_version` | ForeignKey | `FormulaVersion` | `SET_NULL` | A:`+` / B:`time_inputs` | True/True | No | Differs: related_name |
| `task_management.TimeInput` | `snapshot` | ForeignKey | `task_management.FirstCompleteSubmissionSnapshot` | `SET_NULL` | `time_inputs` | —/True | No | **Project B only** |
| `task_management.WoBudgetRubric` | `entered_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`entered_rubrics` | True/True | No | Differs: target, related_name |
| `task_management.WoBudgetRubric` | `work_order` | OneToOneField | `task_management.WorkOrder` | `CASCADE` | `budget_rubric` | False/False | Yes | Identical |
| `task_management.WorkOrder` | `coordinator` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | `coordinated_work_orders` | True/True | No | Differs: target |
| `task_management.WorkOrder` | `created_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`created_work_orders` | True/True | No | Differs: target, related_name |
| `task_management.WorkOrder` | `department` | ForeignKey | `members.OrgUnit` | `PROTECT` | `work_orders` | False/False | No | Identical |
| `task_management.WorkOrder` | `project` | ForeignKey | `projects.Project` | `SET_NULL` | `work_orders` | True/True | No | Identical |
| `task_management.WorkOrder` | `proposal_decided_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`decided_work_order_proposals` | True/True | No | Differs: target, related_name |
| `task_management.WorkOrder` | `proposed_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | `proposed_work_orders` | True/True | No | Differs: target |
| `task_management.WorkOrder` | `season` | ForeignKey | A:`Season` / B:`task_management.Season` | `PROTECT` | `work_orders` | False/False | No | Differs: target |
| `task_management.WorkOrder` | `subsystem` | ForeignKey | `subsystems.Subsystem` | `SET_NULL` | `work_orders` | —/True | No | **Project B only** |
| `task_management.WorkOrderStatusHistory` | `changed_by` | ForeignKey | A:`MEMBER` / B:`members.Member` | `SET_NULL` | A:`+` / B:`work_order_status_changes` | True/True | No | Differs: target, related_name |
| `task_management.WorkOrderStatusHistory` | `work_order` | ForeignKey | `WorkOrder` | `CASCADE` | `status_history` | False/False | Yes | Identical |
| `tasks.Blocker` | `decided_by` | ForeignKey | `members.Member` | `SET_NULL` | `decided_blockers` | True/— | No | **Project A only** |
| `tasks.Blocker` | `reported_by` | ForeignKey | `members.Member` | `SET_NULL` | `reported_blockers` | True/— | No | **Project A only** |
| `tasks.Blocker` | `responsible` | ForeignKey | `members.Member` | `SET_NULL` | `blockers_to_solve` | True/— | No | **Project A only** |
| `tasks.Blocker` | `responsible_unit` | ForeignKey | `members.OrgUnit` | `SET_NULL` | `blockers` | True/— | No | **Project A only** |
| `tasks.Blocker` | `task` | ForeignKey | `Task` | `CASCADE` | `blockers` | False/— | Yes | **Project A only** |
| `tasks.Task` | `created_by` | ForeignKey | `members.Member` | `PROTECT` | `created_tasks` | True/True | No | Identical |
| `tasks.Task` | `department` | ForeignKey | `members.OrgUnit` | `PROTECT` | `department_tasks` | True/— | No | **Project A only** |
| `tasks.Task` | `lifecycle_step` | ForeignKey | `subsystems.LifecycleStep` | `PROTECT` | `tasks` | True/True | No | Identical |
| `tasks.Task` | `parent_task` | ForeignKey | `self` | `CASCADE` | `subtasks` | True/True | Yes | Identical |
| `tasks.Task` | `project` | ForeignKey | `projects.Project` | `PROTECT` | `tasks` | False/False | No | Identical |
| `tasks.Task` | `subsystem` | ForeignKey | `subsystems.Subsystem` | `PROTECT` | `tasks` | True/True | No | Identical |
| `tasks.Task` | `validated_by` | ForeignKey | `members.Member` | `SET_NULL` | `validated_tasks` | True/— | No | **Project A only** |
| `tasks.TaskAssignee` | `member` | ForeignKey | `members.Member` | `PROTECT` | `task_assignments` | False/False | No | Identical |
| `tasks.TaskAssignee` | `task` | ForeignKey | `Task` | `CASCADE` | `assignees` | False/False | Yes | Identical |
| `tasks.TaskComment` | `author` | ForeignKey | `members.Member` | `PROTECT` | `task_comments` | False/False | No | Identical |
| `tasks.TaskComment` | `task` | ForeignKey | `Task` | `CASCADE` | `comments` | False/False | Yes | Identical |
| `tasks.TaskEvent` | `actor` | ForeignKey | `members.Member` | `SET_NULL` | `task_events` | True/— | No | **Project A only** |
| `tasks.TaskEvent` | `task` | ForeignKey | `Task` | `CASCADE` | `events` | False/— | Yes | **Project A only** |
| `tasks.TaskLink` | `added_by` | ForeignKey | `members.Member` | `PROTECT` | `task_links` | False/False | No | Identical |
| `tasks.TaskLink` | `task` | ForeignKey | `Task` | `CASCADE` | `links` | False/False | Yes | Identical |
| `telemetry.TelemetryDataPoint` | `telemetry_session` | ForeignKey | `TelemetrySession` | `CASCADE` | `data_points` | False/False | Yes | Identical |
| `telemetry.TelemetrySession` | `competition_edition` | ForeignKey | `CompetitionEdition` | `PROTECT` | `sessions` | True/True | No | Identical |
| `telemetry.TelemetrySession` | `recorded_by` | ForeignKey | `members.Member` | `PROTECT` | `telemetry_sessions` | False/False | No | Identical |
| `telemetry.TelemetrySession` | `subsystem` | ForeignKey | `subsystems.Subsystem` | `PROTECT` | `telemetry_sessions` | True/True | No | Identical |

## 2. Cross-Module Relationship Matrix (App → Target App)

| Source App | Target App | Project A Links | Project B Links | Key Architectural Observation |
|---|---|---|---|---|
| `assistant` | `members` | 2 (AssistantSource.uploaded_by, Conversation.member) | 0 () | Project A only |
| `bom` | `members` | 0 () | 8 (BomDocument.created_by, BomDocument.submitted_by, BomDocument.approved_by, BomAssembly.owner_org_unit, BomLine.owner_org_unit...) | Project B only |
| `bom` | `projects` | 0 () | 2 (BomRateCatalogItem.project, BomDocument.project) | Project B only |
| `bom` | `purchasing` | 0 () | 2 (BomLine.catalog_part, BomCostItem.catalog_part) | Project B only |
| `bom` | `subsystems` | 0 () | 2 (BomAssembly.subsystem, BomLine.subsystem) | Project B only |
| `communication` | `members` | 5 (Announcement.posted_by, Announcement.org_unit, Notification.member, Notification.actor, MediaContact.handled_by) | 5 (Announcement.posted_by, Announcement.org_unit, Notification.member, MediaContact.handled_by, NotificationLog.recipient) | Different cross-module coupling |
| `discipline` | `meetings` | 1 (MemberWarning.council) | 0 () | Project A only |
| `discipline` | `members` | 10 (Report.member, Report.reported_by, Report.handled_by, MemberWarning.member, MemberWarning.issued_by...) | 0 () | Project A only |
| `discipline` | `projects` | 1 (MemberWarning.project) | 0 () | Project A only |
| `documents` | `members` | 6 (Document.org_unit, Document.uploaded_by, DocumentVersion.uploaded_by, DocumentVersion.reviewed_by, LessonLearned.org_unit...) | 2 (Document.org_unit, Document.uploaded_by) | Different cross-module coupling |
| `documents` | `projects` | 2 (Document.project, LessonLearned.project) | 0 () | Project A only |
| `documents` | `subsystems` | 1 (Document.subsystem) | 1 (Document.subsystem) | Both |
| `engagement` | `meetings` | 1 (Training.session) | 0 () | Project A only |
| `engagement` | `members` | 8 (Objective.member, Objective.set_by, Objective.assessed_by, Training.member, Training.updated_by...) | 0 () | Project A only |
| `equipment` | `members` | 9 (EquipmentCertification.member, EquipmentCertification.granted_by, EquipmentCertification.revoked_by, EquipmentReservation.reserved_by, EquipmentReservation.cancelled_by...) | 3 (Equipment.borrowed_by, EquipmentReservation.reserved_by, EquipmentMaintenance.performed_by) | Different cross-module coupling |
| `finance` | `members` | 3 (Budget.org_unit, Expense.recorded_by, Sponsorship.managed_by) | 3 (Budget.org_unit, Expense.recorded_by, Sponsorship.managed_by) | Both |
| `finance` | `projects` | 0 () | 2 (BudgetBlock.project, BudgetItem.project) | Project B only |
| `finance` | `purchasing` | 2 (Expense.purchase_order, Expense.invoice) | 2 (Expense.purchase_order, Expense.invoice) | Both |
| `inventory` | `members` | 2 (StockMovement.moved_by, StockMovement.handed_to) | 1 (StockMovement.moved_by) | Different cross-module coupling |
| `inventory` | `purchasing` | 2 (StockItem.part, StockMovement.related_purchase_order) | 2 (StockItem.part, StockMovement.related_purchase_order) | Both |
| `inventory` | `task_management` | 0 () | 1 (StockMovement.deliverable) | Project B only |
| `inventory` | `tasks` | 1 (StockMovement.related_task) | 1 (StockMovement.related_task) | Both |
| `meetings` | `members` | 11 (Meeting.org_unit, Meeting.invited_units, Meeting.organiser, Meeting.created_by, Meeting.attendance_confirmed_by...) | 0 () | Project A only |
| `meetings` | `tasks` | 1 (MeetingAction.task) | 0 () | Project A only |
| `members` | `auth` | 0 () | 1 (Role.permission_group) | Project B only |
| `members` | `projects` | 0 () | 1 (Role.project) | Project B only |
| `members` | `subsystems` | 1 (Membership.subsystem) | 1 (Membership.subsystem) | Both |
| `projects` | `members` | 4 (Project.org_unit, Project.departments, Project.project_manager, ProjectMember.member) | 7 (Project.org_unit, Project.project_manager, ProjectMember.member, ProjectMember.role_ref, ProjectMember.org_unit...) | Different cross-module coupling |
| `projects` | `task_management` | 1 (Project.season) | 1 (Project.season) | Both |
| `purchasing` | `bom` | 0 () | 2 (PurchaseRequest.bom_line, PurchaseRequest.bom_cost_item) | Project B only |
| `purchasing` | `members` | 7 (Supplier.contacted_by, Part.org_unit, PurchaseRequest.requested_by, PurchaseRequest.org_unit, PurchaseRequestEvent.actor...) | 4 (Supplier.contacted_by, Part.org_unit, PurchaseRequest.requested_by, ShippingAddress.contacted_by) | Different cross-module coupling |
| `purchasing` | `subsystems` | 2 (Part.subsystem, PurchaseRequest.subsystem) | 1 (Part.subsystem) | Different cross-module coupling |
| `ranking` | `members` | 7 (ContributionPoint.member, ContributionPoint.proposed_by, ContributionPoint.decided_by, MonthlyAssessment.member, MonthlyAssessment.assessed_by...) | 0 () | Project A only |
| `reporting` | `members` | 1 (SavedReport.created_by) | 1 (SavedReport.created_by) | Both |
| `subsystems` | `members` | 3 (Subsystem.org_unit, SubsystemStepProgress.validated_by, MemberSubsystem.member) | 4 (Subsystem.org_unit, SubsystemStatusHistory.changed_by, SubsystemStepProgress.validated_by, MemberSubsystem.member) | Different cross-module coupling |
| `subsystems` | `projects` | 1 (Subsystem.project) | 2 (Subsystem.project, LifecycleStep.project) | Different cross-module coupling |
| `subsystems` | `task_management` | 0 () | 1 (SubsystemStatusHistory.work_order) | Project B only |
| `task_management` | `members` | 4 (Blocker.responsible_unit, ProjectDepartment.org_unit, WorkOrder.department, ScoreSnapshot.department) | 48 (ActivityLog.actor, Assignment.member, Assignment.assigned_by, AssignmentHistory.member, AssignmentHistory.changed_by...) | Different cross-module coupling |
| `task_management` | `projects` | 2 (ProjectDepartment.project, WorkOrder.project) | 2 (ProjectDepartment.project, WorkOrder.project) | Both |
| `task_management` | `subsystems` | 0 () | 3 (Deliverable.subsystem, Deliverable.lifecycle_step, WorkOrder.subsystem) | Project B only |
| `tasks` | `members` | 11 (Task.department, Task.validated_by, Task.created_by, TaskAssignee.member, TaskComment.author...) | 4 (Task.created_by, TaskAssignee.member, TaskComment.author, TaskLink.added_by) | Different cross-module coupling |
| `tasks` | `projects` | 1 (Task.project) | 1 (Task.project) | Both |
| `tasks` | `subsystems` | 2 (Task.subsystem, Task.lifecycle_step) | 2 (Task.subsystem, Task.lifecycle_step) | Both |
| `telemetry` | `members` | 1 (TelemetrySession.recorded_by) | 1 (TelemetrySession.recorded_by) | Both |
| `telemetry` | `subsystems` | 1 (TelemetrySession.subsystem) | 1 (TelemetrySession.subsystem) | Both |

## 3. Database Constraints, Indexes & Meta Options Comparison

Every model with any `Meta.constraints`, `Meta.indexes`, `Meta.ordering`, `Meta.db_table`, or `unique_together` in either Project A or Project B:

### `assistant.AssistantSource`
- **ordering:** A=`['-season', 'title', 'id']` | B=`None`

### `assistant.SourcePassage`
- **ordering:** A=`['source', 'position']` | B=`None`

### `assistant.Conversation`
- **ordering:** A=`['-updated_at', '-id']` | B=`None`

### `assistant.AssistantMessage`
- **ordering:** A=`['created_at', 'id']` | B=`None`

### `bom.BomTemplate`
- **ordering:** A=`None` | B=`['name', 'id']`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['is_active'], name='idx_bom_tpl_active')`

### `bom.BomRateCatalogItem`
- **ordering:** A=`None` | B=`['item_type', 'name', 'id']`
- **Constraints (A=0, B=4):**
  - [**B ONLY**] `models.UniqueConstraint(fields=['code'], condition=Q(project__isnull=True, code__isnull=False), name='uq_bom_rate_global_code')`
  - [**B ONLY**] `models.UniqueConstraint(fields=['project', 'code'], condition=Q(project__isnull=False, code__isnull=False), name='uq_bom_rate_proj_code')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(default_unit_cost__isnull=True) | Q(default_unit_cost__gte=0), name='ck_bom_rate_unit_cost_gte_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(default_unit_carbon_kg__isnull=True) | Q(default_unit_carbon_kg__gte=0), name='ck_bom_rate_unit_carbon_gte_0')`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['project', 'item_type', 'is_active'], name='idx_bom_rate_proj_type')`

### `bom.BomDocument`
- **ordering:** A=`None` | B=`['-updated_at', '-id']`
- **Constraints (A=0, B=5):**
  - [**B ONLY**] `models.UniqueConstraint(fields=['project', 'code', 'revision_number'], name='uq_bom_doc_proj_code_rev')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(revision_number__gte=1), name='ck_bom_doc_rev_gte_1')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(total_cost__gte=0), name='ck_bom_doc_total_cost_gte_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(total_carbon_kg__gte=0), name='ck_bom_doc_total_carbon_gte_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=~Q(previous_revision=F('id')), name='ck_bom_doc_not_own_prev')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['project', 'status'], name='idx_bom_doc_proj_status')`
  - [**B ONLY**] `models.Index(fields=['project', 'code', 'revision_number'], name='idx_bom_doc_proj_code_rev')`

### `bom.BomSection`
- **ordering:** A=`None` | B=`['sort_order', 'id']`
- **Constraints (A=0, B=3):**
  - [**B ONLY**] `models.UniqueConstraint(fields=['bom', 'code'], name='uq_bom_sec_bom_code')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(total_cost__gte=0), name='ck_bom_sec_cost_gte_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(total_carbon_kg__gte=0), name='ck_bom_sec_carbon_gte_0')`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['bom', 'sort_order'], name='idx_bom_sec_bom_order')`

### `bom.BomAssembly`
- **ordering:** A=`None` | B=`['sort_order', 'id']`
- **Constraints (A=0, B=3):**
  - [**B ONLY**] `models.UniqueConstraint(fields=['section', 'code'], name='uq_bom_asm_sec_code')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(total_cost__gte=0), name='ck_bom_asm_cost_gte_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(total_carbon_kg__gte=0), name='ck_bom_asm_carbon_gte_0')`
- **Indexes (A=0, B=3):**
  - [**B ONLY**] `models.Index(fields=['section', 'sort_order'], name='idx_bom_asm_sec_order')`
  - [**B ONLY**] `models.Index(fields=['owner_org_unit'], name='idx_bom_asm_org_unit')`
  - [**B ONLY**] `models.Index(fields=['subsystem'], name='idx_bom_asm_subsystem')`

### `bom.BomLine`
- **ordering:** A=`None` | B=`['sequence_number', 'id']`
- **Constraints (A=0, B=5):**
  - [**B ONLY**] `models.CheckConstraint(condition=Q(quantity__gt=0), name='ck_bom_line_qty_gt_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(unit_cost__isnull=True) | Q(unit_cost__gte=0), name='ck_bom_line_unit_cost_gte_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(unit_carbon_kg__isnull=True) | Q(unit_carbon_kg__gte=0), name='ck_bom_line_unit_carbon_gte_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(extended_cost__gte=0), name='ck_bom_line_ext_cost_gte_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(extended_carbon_kg__gte=0), name='ck_bom_line_ext_carbon_gte_0')`
- **Indexes (A=0, B=4):**
  - [**B ONLY**] `models.Index(fields=['assembly', 'sequence_number'], name='idx_bom_line_asm_seq')`
  - [**B ONLY**] `models.Index(fields=['make_or_buy'], name='idx_bom_line_mb')`
  - [**B ONLY**] `models.Index(fields=['catalog_part'], name='idx_bom_line_cat_part')`
  - [**B ONLY**] `models.Index(fields=['line_code'], name='idx_bom_line_code')`

### `bom.BomCostItem`
- **ordering:** A=`None` | B=`['sequence_number', 'id']`
- **Constraints (A=0, B=5):**
  - [**B ONLY**] `models.CheckConstraint(condition=Q(quantity__gt=0), name='ck_bom_ci_qty_gt_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(unit_cost__isnull=True) | Q(unit_cost__gte=0), name='ck_bom_ci_unit_cost_gte_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(unit_carbon_kg__isnull=True) | Q(unit_carbon_kg__gte=0), name='ck_bom_ci_unit_carbon_gte_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(extended_cost__gte=0), name='ck_bom_ci_ext_cost_gte_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(extended_carbon_kg__gte=0), name='ck_bom_ci_ext_carbon_gte_0')`
- **Indexes (A=0, B=4):**
  - [**B ONLY**] `models.Index(fields=['bom_line', 'sequence_number'], name='idx_bom_ci_line_seq')`
  - [**B ONLY**] `models.Index(fields=['item_type'], name='idx_bom_ci_type')`
  - [**B ONLY**] `models.Index(fields=['catalog_part'], name='idx_bom_ci_cat_part')`
  - [**B ONLY**] `models.Index(fields=['item_code'], name='idx_bom_ci_code')`

### `bom.BomApprovalLog`
- **ordering:** A=`None` | B=`['-created_at', '-id']`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['bom', '-created_at'], name='idx_bom_log_bom_created')`

### `communication.Announcement`
- **ordering:** A=`['-posted_at']` | B=`['-posted_at']`
- **Indexes (A=1, B=1):**
  - [BOTH] `models.Index(fields=['-posted_at'], name='idx_announcement_posted_at')`

### `communication.Notification`
- **ordering:** A=`['-created_at', '-id']` | B=`None`
- **Indexes (A=2, B=2):**
  - [BOTH] `models.Index(fields=['member', '-created_at'], name='idx_notif_member_created')`
  - [BOTH] `models.Index(fields=['member'], condition=models.Q(is_read=False), name='idx_notif_member_unread')`

### `communication.NotificationLog`
- **ordering:** A=`None` | B=`['-sent_at', '-id']`
- **Indexes (A=0, B=3):**
  - [**B ONLY**] `models.Index(fields=['event_type', 'object_type', 'object_id', 'dedupe_key'], name='idx_notiflog_dedupe')`
  - [**B ONLY**] `models.Index(fields=['recipient', '-sent_at'], name='idx_notiflog_recip_sent')`
  - [**B ONLY**] `models.Index(fields=['status', '-sent_at'], name='idx_notiflog_status_sent')`

### `discipline.Report`
- **ordering:** A=`['-created_at']` | B=`None`

### `discipline.MemberWarning`
- **ordering:** A=`['-issued_at']` | B=`None`

### `discipline.Exclusion`
- **ordering:** A=`['-proposed_at']` | B=`None`
- **Constraints (A=1, B=0):**
  - [**A ONLY**] `models.UniqueConstraint(fields=['member'], condition=models.Q(status='pending'), name='uq_exclusion_one_pending')`

### `documents.Document`
- **ordering:** A=`['title', 'id']` | B=`None`
- **Indexes (A=3, B=2):**
  - [BOTH] `models.Index(fields=['status'], name='idx_document_status')`
  - [BOTH] `models.Index(fields=['type'], name='idx_document_type')`
  - [**A ONLY**] `models.Index(fields=['season'], name='idx_document_season')`

### `documents.DocumentVersion`
- **ordering:** A=`['document', '-number']` | B=`None`
- **Constraints (A=2, B=0):**
  - [**A ONLY**] `models.UniqueConstraint(fields=['document', 'number'], name='uq_document_version_number')`
  - [**A ONLY**] `models.CheckConstraint(condition=~Q(link='') | ~Q(file=''), name='ck_document_version_link_or_file')`

### `documents.LessonLearned`
- **ordering:** A=`['-created_at', '-id']` | B=`None`

### `engagement.Objective`
- **ordering:** A=`['status', 'due_date', '-created_at']` | B=`None`

### `engagement.Training`
- **ordering:** A=`['topic', '-created_at']` | B=`None`

### `engagement.VolunteeringActivity`
- **ordering:** A=`['-date', '-created_at']` | B=`None`

### `equipment.Equipment`
- **ordering:** A=`['name']` | B=`None`
- **Indexes (A=2, B=2):**
  - [BOTH] `models.Index(fields=['status'], name='idx_equipment_status')`
  - [BOTH] `models.Index(fields=['category'], name='idx_equipment_category')`

### `equipment.EquipmentCertification`
- **ordering:** A=`['-granted_at']` | B=`None`
- **Constraints (A=1, B=0):**
  - [**A ONLY**] `models.UniqueConstraint(fields=['equipment', 'member'], condition=models.Q(revoked_at__isnull=True), name='uq_equipment_certification_active')`

### `equipment.EquipmentReservation`
- **ordering:** A=`['reserved_from']` | B=`None`
- **Constraints (A=2, B=2):**
  - [BOTH] `models.CheckConstraint(condition=models.Q(reserved_to__gt=models.F('reserved_from')), name='ck_equipment_reservation_period')`
  - [BOTH] `ExclusionConstraint(name='ex_equipment_reservation_no_overlap', expressions=[('equipment', RangeOperators.EQUAL), (Func('reserved_from', 'reserved_to', function='tstzrange', output_field=DateTimeRangeField()), RangeOperators.OVERLAPS)], condition=models.Q(status__in=['pending', 'confirmed']))`

### `equipment.EquipmentLoan`
- **ordering:** A=`['-requested_at']` | B=`None`
- **Constraints (A=1, B=0):**
  - [**A ONLY**] `models.UniqueConstraint(fields=['equipment'], condition=models.Q(status='out'), name='uq_equipment_loan_one_out')`

### `equipment.EquipmentMaintenance`
- **ordering:** A=`['-performed_at']` | B=`None`
- **Constraints (A=1, B=1):**
  - [BOTH] `models.CheckConstraint(condition=models.Q(cost__isnull=True) | models.Q(cost__gte=0), name='ck_equipment_maint_cost')`

### `finance.Budget`
- **Constraints (A=2, B=2):**
  - [BOTH] `models.UniqueConstraint(fields=['org_unit', 'fiscal_year'], name='uq_budget_org_unit_year')`
  - [BOTH] `models.CheckConstraint(condition=Q(allocated_amount__gte=0), name='ck_budget_allocated_amount')`

### `finance.Expense`
- **Constraints (A=3, B=1):**
  - [BOTH] `models.CheckConstraint(condition=Q(amount__gte=0), name='ck_expense_amount')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(budget__isnull=False) | Q(purchase_order__isnull=False), name='ck_expense_budget_or_order')`
  - [**A ONLY**] `models.UniqueConstraint(fields=['purchase_order'], condition=Q(purchase_order__isnull=False), name='uq_expense_one_per_order')`
- **Indexes (A=1, B=1):**
  - [BOTH] `models.Index(fields=['recorded_at'], name='idx_expense_recorded_at')`

### `finance.Sponsorship`
- **Constraints (A=1, B=1):**
  - [BOTH] `models.CheckConstraint(condition=Q(amount__isnull=True) | Q(amount__gte=0), name='ck_sponsorship_amount')`
- **Indexes (A=1, B=1):**
  - [BOTH] `models.Index(fields=['status'], name='idx_sponsorship_status')`

### `finance.BudgetBlock`
- **ordering:** A=`None` | B=`['position', 'id']`
- **Constraints (A=0, B=1):**
  - [**B ONLY**] `models.CheckConstraint(condition=Q(contingency_rate__gte=0) & Q(contingency_rate__lte=1), name='ck_budget_block_contingency_rate')`

### `finance.BudgetItem`
- **ordering:** A=`None` | B=`['block__position', 'position', 'id']`
- **Constraints (A=0, B=5):**
  - [**B ONLY**] `models.UniqueConstraint(fields=['block', 'source_row'], condition=Q(source_row__isnull=False), name='uq_bitem_block_source_row')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(quantity__gt=0), name='ck_bitem_qty_gt_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(unit_price__gte=0), name='ck_bitem_unit_price_gte_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(delivery_fee__gte=0), name='ck_bitem_delivery_fee_gte_0')`
  - [**B ONLY**] `models.CheckConstraint(condition=Q(total_cost__gte=0), name='ck_bitem_total_cost_gte_0')`
- **Indexes (A=0, B=6):**
  - [**B ONLY**] `models.Index(fields=['block', 'position'], name='idx_bitem_block_pos')`
  - [**B ONLY**] `models.Index(fields=['block', 'sub_block'], name='idx_bitem_block_sub')`
  - [**B ONLY**] `models.Index(fields=['project'], name='idx_bitem_project')`
  - [**B ONLY**] `models.Index(fields=['category'], name='idx_bitem_category')`
  - [**B ONLY**] `models.Index(fields=['priority'], name='idx_bitem_priority')`
  - [**B ONLY**] `models.Index(fields=['status'], name='idx_bitem_status')`

### `inventory.StockItem`
- **Constraints (A=3, B=2):**
  - [**A ONLY**] `models.UniqueConstraint(fields=['part', 'location'], name='uq_stock_item_part_location')`
  - [BOTH] `models.CheckConstraint(condition=models.Q(quantity_available__gte=0), name='ck_stock_item_qty_available')`
  - [BOTH] `models.CheckConstraint(condition=models.Q(min_threshold__gte=0), name='ck_stock_item_min_threshold')`
- **Indexes (A=1, B=1):**
  - [BOTH] `models.Index(fields=['part'], condition=models.Q(quantity_available__lte=models.F('min_threshold')), name='idx_stock_item_low_stock')`

### `inventory.StockMovement`
- **Constraints (A=1, B=1):**
  - [BOTH] `models.CheckConstraint(condition=models.Q(movement_type='adjustment') & ~models.Q(quantity=0) | ~models.Q(movement_type='adjustment') & models.Q(quantity__gt=0), name='ck_stock_movement_quantity')`
- **Indexes (A=1, B=2):**
  - [BOTH] `models.Index(fields=['moved_at'], name='idx_stock_movement_moved_at')`
  - [**B ONLY**] `models.Index(fields=['deliverable'], name='idx_stock_movement_deliverable')`

### `meetings.Meeting`
- **ordering:** A=`['starts_at', 'id']` | B=`None`
- **Constraints (A=1, B=0):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(ends_at__gt=F('starts_at')), name='ck_meeting_ends_after_start')`
- **Indexes (A=1, B=0):**
  - [**A ONLY**] `models.Index(fields=['starts_at'], name='idx_meeting_starts_at')`

### `meetings.Attendance`
- **ordering:** A=`['meeting__starts_at', 'member__first_name', 'member__last_name', 'id']` | B=`None`
- **Constraints (A=1, B=0):**
  - [**A ONLY**] `models.UniqueConstraint(fields=['meeting', 'member'], name='uq_attendance_meeting_member')`

### `meetings.MeetingDecision`
- **ordering:** A=`['created_at', 'id']` | B=`None`

### `meetings.MeetingAction`
- **ordering:** A=`['created_at', 'id']` | B=`None`

### `members.LoginOTP`
- **Indexes (A=1, B=1):**
  - [BOTH] `models.Index(fields=['member', '-created_at'], name='idx_login_otp_member_created')`

### `members.Member`
- **Constraints (A=2, B=0):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(race_number__gte=1, race_number__lte=99), name='chk_member_race_number_range')`
  - [**A ONLY**] `models.UniqueConstraint(fields=['race_number'], condition=~Q(status=MemberStatus.ALUMNI), name='uniq_member_race_number_in_team', violation_error_message=_('Another member of the team already has this number.'))`
- **Indexes (A=1, B=1):**
  - [BOTH] `models.Index(fields=['status'], name='idx_member_status')`

### `members.Role`
- **Constraints (A=1, B=2):**
  - [**A ONLY**] `models.UniqueConstraint(fields=['name', 'scope'], name='uq_role_name_scope')`
  - [**B ONLY**] `models.UniqueConstraint(Lower('name'), 'scope', condition=Q(project__isnull=True), name='uq_role_catalog_lower_name_scope')`
  - [**B ONLY**] `models.UniqueConstraint(Lower('name'), 'project', condition=Q(project__isnull=False), name='uq_role_project_lower_name')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['project'], name='idx_role_project')`
  - [**B ONLY**] `models.Index(fields=['permission_group'], name='idx_role_permission_group')`

### `members.OrgUnit`
- **Constraints (A=1, B=3):**
  - [BOTH] `models.CheckConstraint(condition=~Q(parent=F('id')), name='ck_org_unit_not_own_parent')`
  - [**B ONLY**] `models.UniqueConstraint(Lower('name'), 'parent', condition=Q(is_active=True, parent__isnull=False), name='uq_orgunit_active_lower_name_parent')`
  - [**B ONLY**] `models.UniqueConstraint(Lower('name'), condition=Q(is_active=True, parent__isnull=True), name='uq_orgunit_active_lower_name_root')`
- **Indexes (A=1, B=1):**
  - [BOTH] `models.Index(fields=['type'], name='idx_org_unit_type')`

### `members.Membership`
- **Constraints (A=4, B=3):**
  - [BOTH] `models.UniqueConstraint(fields=['member', 'org_unit', 'role', 'start_date'], name='uq_membership_member_org_role_start')`
  - [BOTH] `models.CheckConstraint(condition=Q(end_date__isnull=True) | Q(start_date__isnull=True) | Q(end_date__gte=F('start_date')), name='ck_membership_dates')`
  - [BOTH] `models.UniqueConstraint(fields=['member'], condition=Q(is_primary=True, end_date__isnull=True), name='uq_membership_one_active_primary')`
  - [**A ONLY**] `models.UniqueConstraint(fields=['member', 'org_unit', 'role'], condition=Q(end_date__isnull=True), name='uq_membership_active_member_org_role')`
- **Indexes (A=1, B=1):**
  - [BOTH] `models.Index(fields=['org_unit', 'member_level'], condition=Q(end_date__isnull=True), name='idx_mship_unit_level_active')`

### `projects.Project`
- **Constraints (A=2, B=2):**
  - [BOTH] `models.CheckConstraint(condition=Q(end_date__isnull=True) | Q(start_date__isnull=True) | Q(end_date__gte=F('start_date')), name='ck_project_dates')`
  - [**A ONLY**] `models.UniqueConstraint(fields=['key'], condition=~Q(key=''), name='uniq_project_key')`
  - [**B ONLY**] `models.CheckConstraint(condition=~Q(parent_project=F('id')), name='ck_project_not_own_parent')`
- **Indexes (A=2, B=5):**
  - [BOTH] `models.Index(fields=['category'], name='idx_project_category')`
  - [BOTH] `models.Index(fields=['status'], name='idx_project_status')`
  - [**B ONLY**] `models.Index(fields=['project_kind'], name='idx_project_kind')`
  - [**B ONLY**] `models.Index(fields=['parent_project'], name='idx_project_parent')`
  - [**B ONLY**] `models.Index(fields=['season'], name='idx_project_season')`

### `projects.ProjectMember`
- **Constraints (A=2, B=5):**
  - [**A ONLY**] `models.UniqueConstraint(fields=['project', 'member'], name='uq_project_member_project_member')`
  - [BOTH] `models.CheckConstraint(condition=Q(end_date__isnull=True) | Q(start_date__isnull=True) | Q(end_date__gte=F('start_date')), name='ck_project_member_dates')`
  - [**B ONLY**] `models.UniqueConstraint(fields=['project'], condition=Q(is_project_manager=True, is_active=True), name='uq_project_one_active_pm')`
  - [**B ONLY**] `models.UniqueConstraint(fields=['project', 'member', 'role_ref', 'org_unit'], condition=Q(is_active=True, role_ref__isnull=False, org_unit__isnull=False), name='uq_pm_active_proj_mem_role_unit')`
  - [**B ONLY**] `models.UniqueConstraint(fields=['project', 'member', 'role_ref'], condition=Q(is_active=True, role_ref__isnull=False, org_unit__isnull=True), name='uq_pm_active_proj_mem_role_nounit')`
  - [**B ONLY**] `models.UniqueConstraint(fields=['project', 'member', 'role'], condition=Q(is_active=True, role_ref__isnull=True), name='uq_pm_active_proj_mem_legacy_norole')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['project', 'is_active'], name='idx_pm_project_active')`
  - [**B ONLY**] `models.Index(fields=['member', 'is_active'], name='idx_pm_member_active')`

### `projects.ProjectWizardDraft`
- **ordering:** A=`None` | B=`['-updated_at']`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['created_by', 'status'], name='idx_wizdraft_owner_status')`
  - [**B ONLY**] `models.Index(fields=['status', 'updated_at'], name='idx_wizdraft_status_updated')`

### `purchasing.Supplier`
- **Constraints (A=1, B=1):**
  - [BOTH] `models.CheckConstraint(condition=Q(average_lead_time_days__isnull=True) | Q(average_lead_time_days__gte=0), name='ck_supplier_lead_time')`
- **Indexes (A=3, B=3):**
  - [BOTH] `models.Index(fields=['name'], name='idx_supplier_name')`
  - [BOTH] `models.Index(fields=['status'], name='idx_supplier_status')`
  - [BOTH] `models.Index(fields=['type'], name='idx_supplier_type')`

### `purchasing.Part`
- **Constraints (A=1, B=1):**
  - [BOTH] `models.CheckConstraint(condition=Q(quantity__isnull=True) | Q(quantity__gte=0), name='ck_part_quantity')`
- **Indexes (A=2, B=2):**
  - [BOTH] `models.Index(fields=['category'], name='idx_part_category')`
  - [BOTH] `models.Index(fields=['reference'], name='idx_part_reference')`

### `purchasing.PurchaseRequest`
- **Constraints (A=1, B=2):**
  - [BOTH] `models.CheckConstraint(condition=Q(quantity__gt=0), name='ck_purchase_request_quantity')`
  - [**B ONLY**] `models.CheckConstraint(condition=~(Q(bom_line__isnull=False) & Q(bom_cost_item__isnull=False)), name='ck_pr_single_bom_source')`
- **Indexes (A=1, B=3):**
  - [BOTH] `models.Index(fields=['status'], name='idx_purchase_request_status')`
  - [**B ONLY**] `models.Index(fields=['bom_line'], name='idx_pr_bom_line')`
  - [**B ONLY**] `models.Index(fields=['bom_cost_item'], name='idx_pr_bom_cost_item')`

### `purchasing.PurchaseRequestEvent`
- **ordering:** A=`['created_at', 'id']` | B=`None`

### `purchasing.PurchaseOrder`
- **Constraints (A=10, B=6):**
  - [BOTH] `models.CheckConstraint(condition=Q(unit_price__isnull=True) | Q(unit_price__gte=0), name='ck_po_unit_price')`
  - [BOTH] `models.CheckConstraint(condition=Q(delivery_cost__gte=0), name='ck_po_delivery_cost')`
  - [BOTH] `models.CheckConstraint(condition=Q(customs_cost__gte=0), name='ck_po_customs_cost')`
  - [BOTH] `models.CheckConstraint(condition=Q(total_price__isnull=True) | Q(total_price__gte=0), name='ck_po_total_price')`
  - [BOTH] `models.CheckConstraint(condition=Q(estimated_delivery_date__isnull=True) | Q(ordered_at__isnull=True) | Q(estimated_delivery_date__gte=F('ordered_at')), name='ck_po_estimated_date')`
  - [BOTH] `models.CheckConstraint(condition=Q(actual_delivery_date__isnull=True) | Q(ordered_at__isnull=True) | Q(actual_delivery_date__gte=F('ordered_at')), name='ck_po_actual_date')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(exchange_rate__gt=0), name='ck_po_exchange_rate')`
  - [**A ONLY**] `models.CheckConstraint(condition=~Q(currency='DZD') | Q(exchange_rate=1), name='ck_po_dzd_rate')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(status__in=['en_commande', 'livre', 'annule']), name='ck_po_status')`
  - [**A ONLY**] `models.UniqueConstraint(fields=['purchase_request'], condition=~Q(status='annule'), name='uq_po_one_active_per_request')`
- **Indexes (A=1, B=1):**
  - [BOTH] `models.Index(fields=['status'], name='idx_purchase_order_status')`

### `purchasing.Invoice`
- **Constraints (A=2, B=2):**
  - [BOTH] `models.UniqueConstraint(fields=['supplier', 'reference'], name='uq_invoice_supplier_reference')`
  - [BOTH] `models.CheckConstraint(condition=Q(total_amount__gte=0), name='ck_invoice_total_amount')`
- **Indexes (A=1, B=1):**
  - [BOTH] `models.Index(fields=['issued_at'], name='idx_invoice_issued_at')`

### `purchasing.InvoiceLineItem`
- **Constraints (A=3, B=3):**
  - [BOTH] `models.CheckConstraint(condition=Q(quantity__gt=0), name='ck_invoice_line_quantity')`
  - [BOTH] `models.CheckConstraint(condition=Q(unit_price__gte=0), name='ck_invoice_line_unit_price')`
  - [BOTH] `models.CheckConstraint(condition=Q(total_price__gte=0), name='ck_invoice_line_total_price')`

### `ranking.ContributionPoint`
- **ordering:** A=`['-occurred_on', '-created_at']` | B=`None`
- **Constraints (A=1, B=0):**
  - [**A ONLY**] `models.CheckConstraint(condition=models.Q(points__gte=1, points__lte=3), name='ck_contribution_points')`

### `ranking.MonthlyAssessment`
- **ordering:** A=`['-month']` | B=`None`
- **Constraints (A=1, B=0):**
  - [**A ONLY**] `models.UniqueConstraint(fields=['member', 'month'], name='uq_monthly_assessment')`

### `ranking.RankingPublication`
- **ordering:** A=`['-month']` | B=`None`

### `ranking.MonthlyScore`
- **ordering:** A=`['rank', 'member__first_name']` | B=`None`
- **Constraints (A=1, B=0):**
  - [**A ONLY**] `models.UniqueConstraint(fields=['publication', 'member'], name='uq_monthly_score')`

### `subsystems.Subsystem`
- **Constraints (A=1, B=1):**
  - [BOTH] `models.CheckConstraint(condition=~Q(parent_subsystem=F('id')), name='ck_subsystem_not_own_parent')`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['status'], name='idx_subsystem_status')`

### `subsystems.LifecycleStep`
- **ordering:** A=`['step_order']` | B=`['step_order', 'id']`
- **Constraints (A=0, B=2):**
  - [**B ONLY**] `models.UniqueConstraint(fields=['step_order'], condition=Q(project__isnull=True), name='uq_lifecyclestep_template_order')`
  - [**B ONLY**] `models.UniqueConstraint(Lower('name'), 'project', condition=Q(project__isnull=False), name='uq_lifecyclestep_proj_lower_name')`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['project'], name='idx_lifecyclestep_project')`

### `subsystems.SubsystemStepProgress`
- **ordering:** A=`None` | B=`['step_order', 'id']`
- **Constraints (A=1, B=2):**
  - [BOTH] `models.UniqueConstraint(fields=['subsystem', 'lifecycle_step'], name='uq_substep_progress_subsystem_step')`
  - [**B ONLY**] `models.UniqueConstraint(fields=['subsystem', 'step_order'], name='uq_substep_progress_sub_order')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['is_complete'], name='idx_substep_is_complete')`
  - [**B ONLY**] `models.Index(fields=['subsystem', 'step_order'], name='idx_substep_sub_order')`

### `subsystems.MemberSubsystem`
- **Constraints (A=2, B=3):**
  - [BOTH] `models.UniqueConstraint(fields=['subsystem', 'member', 'start_date'], name='uq_membersubsystem_subsystem_member_start')`
  - [BOTH] `models.CheckConstraint(condition=Q(end_date__isnull=True) | Q(start_date__isnull=True) | Q(end_date__gte=F('start_date')), name='ck_membersubsystem_dates')`
  - [**B ONLY**] `models.UniqueConstraint(fields=['subsystem', 'member'], condition=Q(end_date__isnull=True), name='uq_membersubsystem_active_sub_member')`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['end_date'], name='idx_membersubsystem_end_date')`

### `subsystems.SubsystemStatusHistory`
- **ordering:** A=`None` | B=`['-changed_at', '-id']`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['subsystem', '-changed_at'], name='idx_subsh_sub_changed')`

### `task_management.Blocker`
- **db_table:** A=`default` | B=`'blocker'`
- **ordering:** A=`['-reported_at', '-id']` | B=`['-reported_at']`
- **Constraints (A=2, B=5):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(deliverable__isnull=False) | Q(work_order__isnull=False), name='ck_blocker_target')`
  - [**A ONLY**] `models.CheckConstraint(condition=~Q(status=BlockerStatus.RESOLVED) | ~Q(resolution_note=''), name='ck_blocker_resolution')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(deliverable__isnull=False) | models.Q(work_order__isnull=False), name='ck_blocker_target')`
  - [**B ONLY**] `models.CheckConstraint(condition=~models.Q(status='resolved') | models.Q(resolution_note__isnull=False), name='ck_blocker_resolution')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(origin__in=BlockerOrigin.values), name='ck_blk_origin')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(severity__in=BlockerSeverity.values), name='ck_blk_severity')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(status__in=BlockerStatus.values), name='ck_blk_status')`
- **Indexes (A=0, B=4):**
  - [**B ONLY**] `models.Index(fields=['deliverable'], name='idx_blk_deliverable')`
  - [**B ONLY**] `models.Index(fields=['work_order'], name='idx_blk_work_order')`
  - [**B ONLY**] `models.Index(fields=['status'], name='idx_blk_status')`
  - [**B ONLY**] `models.Index(fields=['severity'], name='idx_blk_severity')`

### `task_management.BlockerInvolvement`
- **db_table:** A=`default` | B=`'blocker_involvement'`
- **Constraints (A=1, B=2):**
  - [BOTH] `models.UniqueConstraint(fields=['blocker', 'member'], name='uq_blkinv_blocker_member')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(involvement_role__in=BlockerInvolvementRole.values), name='ck_blkinv_role')`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['blocker'], name='idx_blkinv_blocker')`

### `task_management.BlockerValidation`
- **db_table:** A=`default` | B=`'blocker_validation'`
- **Constraints (A=0, B=1):**
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(relief_days__isnull=True) | models.Q(relief_days__gte=0), name='ck_blkval_relief')`

### `task_management.ActivityLog`
- **db_table:** A=`default` | B=`'activity_log'`
- **ordering:** A=`['-occurred_at', '-id']` | B=`['-occurred_at']`
- **Constraints (A=0, B=2):**
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(entity_type__in=ActivityEntityType.values), name='ck_act_entity_type')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(action__in=ActivityActionType.values), name='ck_act_action')`
- **Indexes (A=3, B=4):**
  - [BOTH] `models.Index(fields=['entity_type', 'entity_id'], name='idx_act_entity')`
  - [**A ONLY**] `models.Index(fields=['deliverable', '-occurred_at'], name='idx_act_deliverable')`
  - [**A ONLY**] `models.Index(fields=['work_order', '-occurred_at'], name='idx_act_work_order')`
  - [**B ONLY**] `models.Index(fields=['occurred_at'], name='idx_act_occurred')`
  - [**B ONLY**] `models.Index(fields=['actor'], name='idx_act_actor')`
  - [**B ONLY**] `models.Index(fields=['action'], name='idx_act_action')`

### `task_management.Deliverable`
- **db_table:** A=`default` | B=`'deliverable'`
- **ordering:** A=`['work_order_id', 'id']` | B=`['work_order', '-created_at']`
- **Constraints (A=7, B=7):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(weight__gte=0, weight__lte=100), name='ck_del_weight')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(progress__lte=100), name='ck_del_progress')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(status__in=DeliverableStatus.values), name='ck_del_status')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(dep_state__in=DependencyState.values), name='ck_del_dep_state')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(execution_state__in=ExecutionState.values), name='ck_del_execution_state')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(original_deadline__isnull=True) | Q(start_date__isnull=True) | Q(original_deadline__gte=F('start_date')), name='ck_del_dates')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(status=DeliverableStatus.DRAFT) | Q(status=DeliverableStatus.CANCELLED) | Q(proposal_status__isnull=True) | Q(proposal_status=ProposalStatus.APPROVED), name='ck_del_official_before_ready')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(weight__gte=Decimal('0.000')) & models.Q(weight__lte=Decimal('100.000')), name='ck_del_weight')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(progress__gte=0) & models.Q(progress__lte=100), name='ck_del_progress')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(original_deadline__isnull=True) | models.Q(start_date__isnull=True) | models.Q(original_deadline__gte=models.F('start_date')), name='ck_del_dates')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(status__in=DeliverableStatus.values), name='ck_del_status')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(dep_state__in=DepState.values), name='ck_del_dep_state')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(execution_state__in=ExecutionState.values), name='ck_del_exec_state')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(proposal_status__isnull=True) | models.Q(proposal_status__in=ProposalStatus.values), name='ck_del_prop_status')`
- **Indexes (A=4, B=7):**
  - [BOTH] `models.Index(fields=['status'], name='idx_del_status')`
  - [BOTH] `models.Index(fields=['dep_state'], name='idx_del_dep_state')`
  - [BOTH] `models.Index(fields=['original_deadline'], name='idx_del_deadline')`
  - [BOTH] `models.Index(fields=['proposal_status'], name='idx_del_proposal_status')`
  - [**B ONLY**] `models.Index(fields=['work_order'], name='idx_del_work_order')`
  - [**B ONLY**] `models.Index(fields=['subsystem'], name='idx_del_subsystem')`
  - [**B ONLY**] `models.Index(fields=['lifecycle_step'], name='idx_del_lifecycle_step')`

### `task_management.DeliverableProgressLog`
- **db_table:** A=`default` | B=`'deliverable_progress_log'`
- **ordering:** A=`['-recorded_at', '-id']` | B=`['-recorded_at']`
- **Constraints (A=1, B=1):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(progress_pct__lte=100), name='ck_dpl_progress')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(progress_pct__gte=0) & models.Q(progress_pct__lte=100), name='ck_dpl_progress')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['deliverable'], name='idx_dpl_deliverable')`
  - [**B ONLY**] `models.Index(fields=['recorded_at'], name='idx_dpl_recorded_at')`

### `task_management.DeliverableWeightSnapshot`
- **db_table:** A=`default` | B=`'deliverable_weight_snapshot'`
- **Constraints (A=1, B=2):**
  - [BOTH] `models.UniqueConstraint(fields=['work_order', 'deliverable'], name='uq_dws_wo_del')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(weight__gte=Decimal('0.000')) & models.Q(weight__lte=Decimal('100.000')), name='ck_dws_weight')`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['work_order'], name='idx_dws_work_order')`

### `task_management.DeliverableProposal`
- **db_table:** A=`default` | B=`'deliverable_proposal'`
- **ordering:** A=`['-created_at', '-id']` | B=`['-created_at']`
- **Constraints (A=0, B=2):**
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(proposed_weight__isnull=True) | models.Q(proposed_weight__gte=Decimal('0.000')) & models.Q(proposed_weight__lte=Decimal('100.000')), name='ck_dprop_weight')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(status__in=ProposalStatus.values), name='ck_dprop_status')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['deliverable'], name='idx_dprop_deliverable')`
  - [**B ONLY**] `models.Index(fields=['status'], name='idx_dprop_status')`

### `task_management.Milestone`
- **db_table:** A=`default` | B=`'milestone'`
- **ordering:** A=`['deliverable_id', 'created_at', 'id']` | B=`['deliverable', 'created_at']`
- **Constraints (A=1, B=2):**
  - [**A ONLY**] `models.CheckConstraint(condition=~Q(is_completed=True, is_cancelled=True), name='ck_ms_no_complete_and_cancel')`
  - [**B ONLY**] `models.CheckConstraint(condition=~(models.Q(is_completed=True) & models.Q(is_cancelled=True)), name='ck_ms_no_complete_and_cancel')`
  - [**B ONLY**] `models.UniqueConstraint(fields=['id', 'deliverable'], name='uq_ms_id_deliverable')`
- **Indexes (A=0, B=3):**
  - [**B ONLY**] `models.Index(fields=['deliverable'], name='idx_ms_deliverable')`
  - [**B ONLY**] `models.Index(fields=['is_completed'], name='idx_ms_completed')`
  - [**B ONLY**] `models.Index(fields=['is_cancelled'], name='idx_ms_cancelled')`

### `task_management.MilestoneHistory`
- **db_table:** A=`default` | B=`'milestone_history'`
- **ordering:** A=`['-changed_at', '-id']` | B=`['-changed_at']`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['milestone'], name='idx_msh_milestone')`
  - [**B ONLY**] `models.Index(fields=['changed_at'], name='idx_msh_changed_at')`

### `task_management.Assignment`
- **db_table:** A=`default` | B=`'assignment'`
- **ordering:** A=`['deliverable_id', '-role', 'member__last_name', 'member__first_name']` | B=`None`
- **Constraints (A=1, B=2):**
  - [BOTH] `models.UniqueConstraint(fields=['deliverable', 'member'], name='uq_assign_del_member')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(role__in=AssignmentRole.values), name='ck_assign_role')`
- **Indexes (A=1, B=3):**
  - [**A ONLY**] `models.Index(fields=['member', 'is_active'], name='idx_assign_member_active')`
  - [**B ONLY**] `models.Index(fields=['deliverable'], name='idx_assign_deliverable')`
  - [**B ONLY**] `models.Index(fields=['member'], name='idx_assign_member')`
  - [**B ONLY**] `models.Index(fields=['is_active'], name='idx_assign_active')`

### `task_management.AssignmentHistory`
- **db_table:** A=`default` | B=`'assignment_history'`
- **ordering:** A=`['-changed_at', '-id']` | B=`['-changed_at']`
- **Constraints (A=1, B=3):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(action__in=['assigned', 'unassigned', 'role_changed']), name='ck_ash_action')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(action__in=['assigned', 'unassigned', 'role_changed']), name='ck_ash_action')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(previous_role__isnull=True) | models.Q(previous_role__in=AssignmentRole.values), name='ck_ash_prev_role')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(new_role__isnull=True) | models.Q(new_role__in=AssignmentRole.values), name='ck_ash_new_role')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['deliverable'], name='idx_ash_deliverable')`
  - [**B ONLY**] `models.Index(fields=['changed_at'], name='idx_ash_changed_at')`

### `task_management.DependencyLink`
- **db_table:** A=`default` | B=`'dependency_link'`
- **ordering:** A=`['-created_at', '-id']` | B=`['-created_at']`
- **Constraints (A=4, B=7):**
  - [**A ONLY**] `models.CheckConstraint(condition=~Q(prerequisite=F('dependent')), name='ck_dep_no_self')`
  - [**A ONLY**] `models.CheckConstraint(condition=~Q(release_condition=ReleaseCondition.MILESTONE_COMPLETED) | Q(release_milestone__isnull=False), name='ck_dep_milestone_required')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(manually_released=False) | Q(manual_release_by__isnull=False) & ~Q(manual_release_reason=''), name='ck_dep_manual_release')`
  - [**A ONLY**] `models.UniqueConstraint(fields=['prerequisite', 'dependent', 'link_type'], condition=Q(link_status=LinkStatus.ACTIVE), name='uq_dep_prereq_dep_type_act')`
  - [**B ONLY**] `models.CheckConstraint(condition=~models.Q(prerequisite=models.F('dependent')), name='ck_dep_no_self')`
  - [**B ONLY**] `models.CheckConstraint(condition=~models.Q(release_condition='milestone_completed') | models.Q(release_milestone__isnull=False), name='ck_dep_milestone_required')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(manually_released=False) | models.Q(manual_release_by__isnull=False) & models.Q(manual_release_reason__isnull=False), name='ck_dep_manual_release')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(link_type__in=DepLinkType.values), name='ck_dep_link_type')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(release_condition__in=DepReleaseCondition.values), name='ck_dep_rel_cond')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(link_status__in=DepLinkStatus.values), name='ck_dep_link_status')`
  - [**B ONLY**] `models.UniqueConstraint(fields=['prerequisite', 'dependent', 'link_type'], condition=models.Q(link_status='active'), name='uq_dep_prereq_dep_type_act')`
- **Indexes (A=0, B=4):**
  - [**B ONLY**] `models.Index(fields=['prerequisite'], name='idx_dep_prerequisite')`
  - [**B ONLY**] `models.Index(fields=['dependent'], name='idx_dep_dependent')`
  - [**B ONLY**] `models.Index(fields=['link_status'], name='idx_dep_status')`
  - [**B ONLY**] `models.Index(fields=['release_milestone'], name='idx_dep_milestone')`

### `task_management.DependencyProposal`
- **db_table:** A=`default` | B=`'dependency_proposal'`
- **ordering:** A=`['-created_at', '-id']` | B=`['-created_at']`
- **Constraints (A=1, B=5):**
  - [**A ONLY**] `models.CheckConstraint(condition=~Q(proposed_prerequisite=F('proposed_dependent')), name='ck_dlp_no_self')`
  - [**B ONLY**] `models.CheckConstraint(condition=~models.Q(proposed_prerequisite=models.F('proposed_dependent')), name='ck_dlp_no_self')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(action__in=DepProposalAction.values), name='ck_dlp_action')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(proposed_link_type__in=DepLinkType.values), name='ck_dlp_link_type')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(proposed_release_condition__in=DepReleaseCondition.values), name='ck_dlp_rel_cond')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(status__in=ProposalStatus.values), name='ck_dlp_status')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['status'], name='idx_dlp_status')`
  - [**B ONLY**] `models.Index(fields=['proposed_prerequisite'], name='idx_dlp_prereq')`

### `task_management.ManualDependencyReleaseAudit`
- **db_table:** A=`default` | B=`'manual_dependency_release_audit'`
- **ordering:** A=`['-released_at', '-id']` | B=`['-released_at']`
- **Constraints (A=0, B=1):**
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(unmet_condition__in=DepReleaseCondition.values), name='ck_mdra_unmet_cond')`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['dependency_link'], name='idx_mdra_link')`

### `task_management.ReliefInterval` ↔ `DependencyReliefInterval`
- **db_table:** A=`default` | B=`'dependency_relief_interval'`
- **ordering:** A=`['deliverable_id', 'needed_at', 'id']` | B=`None`
- **Constraints (A=3, B=3):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(dependency_link__isnull=False) | Q(blocker__isnull=False), name='ck_relief_source')`
  - [**A ONLY**] `models.CheckConstraint(condition=~Q(status=ReliefStatus.APPROVED) | Q(approved_start__isnull=False, approved_end__isnull=False, approved_start__lt=F('approved_end')), name='ck_relief_approved_period')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(released_at__isnull=True) | Q(released_at__gte=F('waiting_started_at')), name='ck_relief_dates')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(approved_relief_days__gte=0), name='ck_dri_relief_days')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(approved_start__lte=models.F('approved_end')) & (models.Q(released_at__isnull=True) | models.Q(waiting_started_at__lte=models.F('released_at'))), name='ck_dri_dates')`
  - [**B ONLY**] `ExclusionConstraint(name='ex_dri_no_overlap', expressions=[('deliverable', RangeOperators.EQUAL), ('approved_period', RangeOperators.OVERLAPS)])`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['deliverable'], name='idx_dri_deliverable')`
  - [**B ONLY**] `models.Index(fields=['dependency_link'], name='idx_dri_dep_link')`

### `task_management.Season`
- **db_table:** A=`default` | B=`'season'`
- **ordering:** A=`['-year', '-id']` | B=`['-year']`
- **Constraints (A=2, B=2):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(year__gte=2000, year__lte=2100), name='ck_season_year')`
  - [**A ONLY**] `models.UniqueConstraint(fields=['is_active'], condition=Q(is_active=True), name='uq_season_one_active')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(year__gte=2000) & models.Q(year__lte=2100), name='ck_season_year')`
  - [**B ONLY**] `models.UniqueConstraint(fields=['is_active'], condition=models.Q(is_active=True), name='uq_season_one_active')`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['year'], name='idx_season_year')`

### `task_management.ProjectDepartment`
- **db_table:** A=`default` | B=`'project_department'`
- **Constraints (A=1, B=1):**
  - [BOTH] `models.UniqueConstraint(fields=['project', 'org_unit'], name='uq_proj_dept')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['project'], name='idx_projdept_project')`
  - [**B ONLY**] `models.Index(fields=['org_unit'], name='idx_projdept_org_unit')`

### `task_management.WorkOrder`
- **db_table:** A=`default` | B=`'work_order'`
- **ordering:** A=`['-created_at', '-id']` | B=`['-created_at']`
- **Constraints (A=4, B=4):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(budget_tier__isnull=True) | Q(budget_tier__gte=1, budget_tier__lte=5), name='ck_wo_budget_tier')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(status__in=WorkOrderStatus.values), name='ck_wo_status')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(proposal_status__isnull=True) | Q(proposal_status__in=ProposalStatus.values), name='ck_wo_proposal_status')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(status=WorkOrderStatus.DRAFT) | Q(status=WorkOrderStatus.CANCELLED) | Q(proposal_status__isnull=True) | Q(proposal_status=ProposalStatus.APPROVED), name='ck_wo_official_before_planning')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(budget_tier__isnull=True) | models.Q(budget_tier__gte=1) & models.Q(budget_tier__lte=5), name='ck_wo_budget_tier')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(priority__isnull=True) | models.Q(priority__in=['low', 'medium', 'high']), name='ck_wo_priority')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(status__in=WoStatus.values), name='ck_wo_status')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(proposal_status__isnull=True) | models.Q(proposal_status__in=ProposalStatus.values), name='ck_wo_proposal_status')`
- **Indexes (A=3, B=6):**
  - [**A ONLY**] `models.Index(fields=['season', 'department'], name='idx_wo_season_dept')`
  - [BOTH] `models.Index(fields=['status'], name='idx_wo_status')`
  - [BOTH] `models.Index(fields=['proposal_status'], name='idx_wo_proposal_status')`
  - [**B ONLY**] `models.Index(fields=['season'], name='idx_wo_season')`
  - [**B ONLY**] `models.Index(fields=['department'], name='idx_wo_department')`
  - [**B ONLY**] `models.Index(fields=['project'], name='idx_wo_project')`
  - [**B ONLY**] `models.Index(fields=['subsystem'], name='idx_wo_subsystem')`

### `task_management.WorkOrderStatusHistory`
- **db_table:** A=`default` | B=`'work_order_status_history'`
- **ordering:** A=`['-changed_at', '-id']` | B=`['-changed_at']`
- **Constraints (A=0, B=2):**
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(from_status__isnull=True) | models.Q(from_status__in=WoStatus.values), name='ck_wosh_from_status')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(to_status__in=WoStatus.values), name='ck_wosh_to_status')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['work_order'], name='idx_wosh_wo')`
  - [**B ONLY**] `models.Index(fields=['changed_at'], name='idx_wosh_changed_at')`

### `task_management.FormulaVersion`
- **db_table:** A=`ranking_table('formula_version')` | B=`'"ranking"."formula_version"'`
- **ordering:** A=`['-created_at', '-id']` | B=`None`
- **Constraints (A=1, B=1):**
  - [**A ONLY**] `models.UniqueConstraint(fields=['is_current'], condition=Q(is_current=True), name='uq_fv_one_current')`
  - [**B ONLY**] `models.UniqueConstraint(fields=['is_current'], condition=models.Q(is_current=True), name='uq_fv_one_current')`

### `task_management.WoBudgetRubric`
- **db_table:** A=`ranking_table('wo_budget_rubric')` | B=`'"ranking"."wo_budget_rubric"'`
- **Constraints (A=1, B=4):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(effort_rating__gte=1, effort_rating__lte=5, complexity_rating__gte=1, complexity_rating__lte=5, uncertainty_rating__gte=1, uncertainty_rating__lte=5, responsibility_rating__gte=1, responsibility_rating__lte=5), name='ck_wbr_ratings')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(effort_rating__gte=1) & models.Q(effort_rating__lte=5), name='ck_wbr_effort')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(complexity_rating__gte=1) & models.Q(complexity_rating__lte=5), name='ck_wbr_complexity')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(uncertainty_rating__gte=1) & models.Q(uncertainty_rating__lte=5), name='ck_wbr_uncertainty')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(responsibility_rating__gte=1) & models.Q(responsibility_rating__lte=5), name='ck_wbr_responsibility')`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['work_order'], name='idx_wbr_work_order')`

### `task_management.QualityInput`
- **db_table:** A=`ranking_table('quality_input')` | B=`'"ranking"."quality_input"'`
- **Constraints (A=2, B=2):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(raw_quality__isnull=True) | Q(raw_quality__gte=0, raw_quality__lte=5), name='ck_qi_quality')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(data_status__in=QualityDataStatus.values), name='ck_qi_status')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(raw_quality__gte=Decimal('0.0')) & models.Q(raw_quality__lte=Decimal('5.0')), name='ck_qi_quality')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(data_status__in=['incomplete', 'complete', 'requires_correction', 'submitted']), name='ck_qi_status')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['deliverable'], name='idx_qi_deliverable')`
  - [**B ONLY**] `models.Index(fields=['data_status'], name='idx_qi_data_status')`

### `task_management.TimeInput`
- **db_table:** A=`ranking_table('time_input')` | B=`'"ranking"."time_input"'`

### `task_management.CalculationRun`
- **db_table:** A=`ranking_table('calculation_run')` | B=`'"ranking"."calculation_run"'`
- **ordering:** A=`['-triggered_at', '-id']` | B=`None`
- **Constraints (A=1, B=1):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(status__in=RunStatus.values), name='ck_rcr_status')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(status__in=['running', 'completed', 'failed']), name='ck_rcr_status')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['season'], name='idx_rcr_season')`
  - [**B ONLY**] `models.Index(fields=['triggered_at'], name='idx_rcr_triggered_at')`

### `task_management.ScoreSnapshot`
- **db_table:** A=`ranking_table('score_snapshot')` | B=`'"ranking"."score_snapshot"'`
- **ordering:** A=`['-created_at', '-id']` | B=`None`
- **Constraints (A=1, B=1):**
  - [BOTH] `models.UniqueConstraint(fields=['deliverable', 'member', 'calculation_run'], name='uq_score_del_member_run')`
- **Indexes (A=0, B=4):**
  - [**B ONLY**] `models.Index(fields=['deliverable'], name='idx_ss_deliverable')`
  - [**B ONLY**] `models.Index(fields=['member'], name='idx_ss_member')`
  - [**B ONLY**] `models.Index(fields=['calculation_run'], name='idx_ss_run')`
  - [**B ONLY**] `models.Index(fields=['is_superseded'], name='idx_ss_superseded')`

### `task_management.RankingAuditLog`
- **db_table:** A=`ranking_table('ranking_audit_log')` | B=`'"ranking"."ranking_audit_log"'`
- **ordering:** A=`['-occurred_at', '-id']` | B=`['-occurred_at']`
- **Indexes (A=0, B=3):**
  - [**B ONLY**] `models.Index(fields=['entity_type', 'entity_id'], name='idx_ral_entity')`
  - [**B ONLY**] `models.Index(fields=['occurred_at'], name='idx_ral_occurred')`
  - [**B ONLY**] `models.Index(fields=['actor'], name='idx_ral_actor')`

### `task_management.Submission`
- **db_table:** A=`default` | B=`'submission'`
- **ordering:** A=`['deliverable_id', 'submission_number']` | B=`['deliverable', 'submission_number']`
- **Constraints (A=2, B=2):**
  - [BOTH] `models.UniqueConstraint(fields=['deliverable', 'submission_number'], name='uq_sub_del_num')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(submission_number__gte=1), name='ck_sub_number')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(submission_number__gte=1), name='ck_sub_number')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['deliverable'], name='idx_sub_deliverable')`
  - [**B ONLY**] `models.Index(fields=['submitted_at'], name='idx_sub_submitted_at')`

### `task_management.SubmissionEvidence`
- **db_table:** A=`default` | B=`'submission_evidence'`
- **ordering:** A=`['submission_id', 'id']` | B=`['submission', 'created_at']`
- **Constraints (A=0, B=1):**
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(link_type__in=EvidenceLinkType.values), name='ck_subev_link_type')`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['submission'], name='idx_subev_submission')`

### `task_management.Review`
- **db_table:** A=`default` | B=`'review'`
- **ordering:** A=`['-reviewed_at', '-id']` | B=`None`
- **Constraints (A=1, B=2):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(decision__in=ReviewDecision.values), name='ck_review_decision')`
  - [**B ONLY**] `models.UniqueConstraint(fields=['submission'], name='uq_review_submission')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(decision__in=['validated', 'revision_requested']), name='ck_review_decision')`
- **Indexes (A=0, B=2):**
  - [**B ONLY**] `models.Index(fields=['submission'], name='idx_review_submission')`
  - [**B ONLY**] `models.Index(fields=['reviewed_at'], name='idx_review_reviewed_at')`

### `task_management.ReviewRevisionRequest`
- **db_table:** A=`default` | B=`'review_revision_request'`
- **Constraints (A=2, B=3):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(severity__in=RevisionSeverity.values), name='ck_rrr_severity')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(is_attributable=True) | ~Q(attribution_reason=''), name='ck_rrr_attribution')`
  - [**B ONLY**] `models.UniqueConstraint(fields=['review'], name='uq_rrr_review')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(is_attributable=True) | models.Q(attribution_reason__isnull=False), name='ck_rrr_attribution')`
  - [**B ONLY**] `models.CheckConstraint(condition=models.Q(severity__in=RevisionSeverity.values), name='ck_rrr_severity')`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['review'], name='idx_rrr_review')`

### `task_management.FirstCompleteSubmissionSnapshot`
- **db_table:** A=`default` | B=`'first_complete_submission_snapshot'`

### `task_management.FcssMember`
- **db_table:** A=`default` | B=`'fcss_member'`
- **Constraints (A=1, B=1):**
  - [BOTH] `models.UniqueConstraint(fields=['snapshot', 'member'], name='uq_fcssm_snap_member')`
- **Indexes (A=0, B=1):**
  - [**B ONLY**] `models.Index(fields=['snapshot'], name='idx_fcssm_snapshot')`

### `task_management.BlockerResolution`
- **db_table:** A=`default` | B=`'blocker_resolution'`

### `task_management.DependencyMilestoneRelease`
- **db_table:** A=`default` | B=`'dependency_milestone_release'`

### `tasks.Task`
- **Constraints (A=5, B=0):**
  - [**A ONLY**] `models.CheckConstraint(condition=Q(points__isnull=True) | Q(points__gte=1, points__lte=5), name='ck_task_points')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(quality_mark__isnull=True) | Q(quality_mark__lte=5), name='ck_task_quality_mark')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(start_date__isnull=True) | Q(due_date__isnull=True) | Q(due_date__gte=F('start_date')), name='ck_task_start_before_due')`
  - [**A ONLY**] `models.CheckConstraint(condition=Q(progress__lte=100), name='ck_task_progress')`
  - [**A ONLY**] `models.UniqueConstraint(fields=['project', 'number'], name='uniq_task_number_in_project')`
- **Indexes (A=2, B=2):**
  - [BOTH] `models.Index(fields=['status'], name='idx_task_status')`
  - [BOTH] `models.Index(fields=['due_date'], name='idx_task_due_date')`

### `tasks.TaskAssignee`
- **Constraints (A=2, B=2):**
  - [BOTH] `models.UniqueConstraint(fields=['task', 'member'], name='uq_task_assignee_task_member')`
  - [BOTH] `models.UniqueConstraint(fields=['task'], condition=models.Q(is_primary=True), name='uq_task_assignee_one_primary')`

### `tasks.TaskLink`
- **Indexes (A=1, B=1):**
  - [BOTH] `models.Index(fields=['task'], name='idx_task_link_task_id')`

### `tasks.Blocker`
- **Indexes (A=1, B=0):**
  - [**A ONLY**] `models.Index(fields=['status'], name='idx_blocker_status')`

### `tasks.TaskEvent`
- **ordering:** A=`['created_at', 'id']` | B=`None`
- **Indexes (A=1, B=0):**
  - [**A ONLY**] `models.Index(fields=['task', 'created_at'], name='idx_task_event_task_date')`

### `telemetry.CompetitionEdition`
- **Constraints (A=1, B=1):**
  - [BOTH] `models.UniqueConstraint(fields=['name', 'year'], name='uq_competition_edition_name_year')`

### `telemetry.TelemetrySession`
- **Indexes (A=1, B=1):**
  - [BOTH] `models.Index(fields=['session_date'], name='idx_telemetry_session_date')`

### `telemetry.TelemetryDataPoint`
- **Indexes (A=1, B=1):**
  - [BOTH] `models.Index(fields=['telemetry_session', 'sensor_name', 'timestamp_ms'], name='idx_telemetry_dp_sess_sens_t')`

