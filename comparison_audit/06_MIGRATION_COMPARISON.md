# 06 — Database Migration History & Conflict Analysis

- **Project A total migrations:** 83 across 18 apps.
- **Project B total migrations:** 55 across 14 apps.

## 1. Divergence Overview by App

| App | Project A Migrations | Project B Migrations | Common Prefix | Divergence / Conflict Risk |
|---|---:|---:|---|---|
| `assistant` | 1 | 0 | 0 (none) | Project A only (clean retention) |
| `bom` | 0 | 2 | 0 (none) | Project B only (clean addition if dependencies satisfied) |
| `communication` | 14 | 3 | 1 (0001_initial.py) | **DIVERGED after `0001_initial.py`:** Conflicting migration numbers (`0002_translatable_labels.py` vs `0002_notification_related_entity_id_bigint.py`) |
| `discipline` | 1 | 0 | 0 (none) | Project A only (clean retention) |
| `documents` | 5 | 1 | 1 (0001_initial.py) | **DIVERGED after `0001_initial.py`:** Conflicting migration numbers (`0002_translatable_labels.py` vs `end`) |
| `engagement` | 1 | 0 | 0 (none) | Project A only (clean retention) |
| `equipment` | 5 | 3 | 2 (0002_initial.py) | **DIVERGED after `0002_initial.py`:** Conflicting migration numbers (`0003_maintenance_editable_performed_at.py` vs `0003_equipment_borrowed_by_equipment_borrowed_until_and_more.py`) |
| `finance` | 5 | 4 | 2 (0002_initial.py) | **DIVERGED after `0002_initial.py`:** Conflicting migration numbers (`0003_expense_editable_recorded_at.py` vs `0003_budgetblock_budgetitem_and_more.py`) |
| `inventory` | 5 | 4 | 2 (0002_initial.py) | **DIVERGED after `0002_initial.py`:** Conflicting migration numbers (`0003_stockmovement_editable_moved_at.py` vs `0003_stockitem_unit.py`) |
| `meetings` | 3 | 0 | 0 (none) | Project A only (clean retention) |
| `members` | 18 | 14 | 10 (0010_loginotp.py) | **DIVERGED after `0010_loginotp.py`:** Conflicting migration numbers (`0011_membership_unique_active.py` vs `0011_remove_member_skill_member_academic_year_and_more.py`) |
| `projects` | 5 | 7 | 1 (0001_initial.py) | **DIVERGED after `0001_initial.py`:** Conflicting migration numbers (`0002_translatable_labels.py` vs `0002_project_progress.py`) |
| `purchasing` | 4 | 3 | 1 (0001_initial.py) | **DIVERGED after `0001_initial.py`:** Conflicting migration numbers (`0002_translatable_labels.py` vs `0002_supplier_categories_supplier_partner_since.py`) |
| `ranking` | 1 | 0 | 0 (none) | Project A only (clean retention) |
| `reporting` | 2 | 1 | 1 (0001_initial.py) | **DIVERGED after `0001_initial.py`:** Conflicting migration numbers (`0002_translatable_labels.py` vs `end`) |
| `subsystems` | 3 | 5 | 1 (0001_initial.py) | **DIVERGED after `0001_initial.py`:** Conflicting migration numbers (`0002_translatable_labels.py` vs `0002_hardening_and_history.py`) |
| `task_management` | 1 | 5 | 0 (none) | **CRITICAL CONFLICT:** Completely independent `0001_initial` histories |
| `tasks` | 7 | 2 | 2 (0002_tasklink.py) | **DIVERGED after `0002_tasklink.py`:** Conflicting migration numbers (`0003_translatable_labels.py` vs `end`) |
| `telemetry` | 2 | 1 | 1 (0001_initial.py) | **DIVERGED after `0001_initial.py`:** Conflicting migration numbers (`0002_translatable_labels.py` vs `end`) |

## 2. App-by-App Detailed Migration Inventories

### App: `assistant`

#### Project A Migrations
- `0001_initial.py` (ops=5, deps=`migrations.swappable_dependency(settings.AUTH_USER_MODEL), ('documents', '0004_season_and_types')`) **[SPECIAL: VectorExtension]**: VectorExtension(), CreateModel('AssistantSource'), CreateModel('Conversation'), CreateModel('AssistantMessage'), CreateModel('SourcePassage')

#### Project B Migrations
- *(none)*

### App: `bom`

#### Project A Migrations
- *(none)*

#### Project B Migrations
- `0001_initial.py` (ops=50, deps=`('members', '0014_backfill_role_groups_and_flags'), ('projects', '0007_project_wizard_draft'), ('purchasing', '0002_supplier_categories_supplier_partner_since'), ('subsystems', '0004_backfill_project_lifecycle_steps'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('BomAssembly'), CreateModel('BomDocument'), CreateModel('BomLine'), CreateModel('BomRateCatalogItem'), CreateModel('BomCostItem'), CreateModel('BomSection'), AddField('section'), CreateModel('BomTemplate') ... (+42 more)
- `0002_alter_bomassembly_total_cost_and_more.py` (ops=8, deps=`('bom', '0001_initial')`): AlterField('total_cost'), AlterField('extended_cost'), AlterField('unit_cost'), AlterField('total_cost'), AlterField('extended_cost'), AlterField('unit_cost'), AlterField('default_unit_cost'), AlterField('total_cost')

### App: `communication`

#### Project A Migrations
- `0001_initial.py` (ops=3, deps=`('members', '0009_membership_subsystem'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('MediaContact'), CreateModel('Announcement'), CreateModel('Notification')
- `0002_translatable_labels.py` (ops=22, deps=`('communication', '0001_initial'), ('members', '0013_translatable_labels'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AlterModelOptions('announcement'), AlterModelOptions('mediacontact'), AlterModelOptions('notification'), AlterField('body'), AlterField('org_unit'), AlterField('posted_at'), AlterField('posted_by'), AlterField('title') ... (+14 more)
- `0003_notification_kind_actor_data.py` (ops=5, deps=`('communication', '0002_translatable_labels'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AlterModelOptions('notification'), AddField('actor'), AddField('data'), AddField('kind'), AlterField('message')
- `0004_purchase_notifications.py` (ops=1, deps=`('communication', '0003_notification_kind_actor_data')`): AlterField('kind')
- `0005_stock_low_notification.py` (ops=1, deps=`('communication', '0004_purchase_notifications')`): AlterField('kind')
- `0006_budget_exceeded_notification.py` (ops=1, deps=`('communication', '0005_stock_low_notification')`): AlterField('kind')
- `0007_task_steps_notifications.py` (ops=1, deps=`('communication', '0006_budget_exceeded_notification')`): AlterField('kind')
- `0008_meeting_notifications.py` (ops=1, deps=`('communication', '0007_task_steps_notifications')`): AlterField('kind')
- `0009_document_notifications.py` (ops=1, deps=`('communication', '0008_meeting_notifications')`): AlterField('kind')
- `0010_workshop_notifications.py` (ops=1, deps=`('communication', '0009_document_notifications')`): AlterField('kind')
- `0011_ranking_notifications.py` (ops=1, deps=`('communication', '0010_workshop_notifications')`): AlterField('kind')
- `0012_discipline_notifications.py` (ops=1, deps=`('communication', '0011_ranking_notifications')`): AlterField('kind')
- `0013_engagement_notifications.py` (ops=1, deps=`('communication', '0012_discipline_notifications')`): AlterField('kind')
- `0014_work_event_bigint_entity.py` (ops=2, deps=`('communication', '0013_engagement_notifications')`): AlterField('kind'), AlterField('related_entity_id')

#### Project B Migrations
- `0001_initial.py` (ops=3, deps=`('members', '0009_membership_subsystem'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('MediaContact'), CreateModel('Announcement'), CreateModel('Notification')
- `0002_notification_related_entity_id_bigint.py` (ops=1, deps=`('communication', '0001_initial')`): AlterField('related_entity_id')
- `0003_notificationlog.py` (ops=1, deps=`('communication', '0002_notification_related_entity_id_bigint'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('NotificationLog')

### App: `discipline`

#### Project A Migrations
- `0001_initial.py` (ops=3, deps=`('meetings', '0002_council_kind'), ('projects', '0002_translatable_labels'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Report'), CreateModel('MemberWarning'), CreateModel('Exclusion')

#### Project B Migrations
- *(none)*

### App: `documents`

#### Project A Migrations
- `0001_initial.py` (ops=1, deps=`('members', '0009_membership_subsystem'), ('subsystems', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Document')
- `0002_translatable_labels.py` (ops=10, deps=`('documents', '0001_initial'), ('members', '0013_translatable_labels'), ('subsystems', '0002_translatable_labels'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AlterModelOptions('document'), AlterField('created_at'), AlterField('drive_url'), AlterField('org_unit'), AlterField('status'), AlterField('subsystem'), AlterField('title'), AlterField('type') ... (+2 more)
- `0003_versions_knowledge_lessons.py` (ops=10, deps=`('documents', '0002_translatable_labels'), ('members', '0013_translatable_labels'), ('projects', '0002_translatable_labels'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AlterModelOptions('document'), AddField('category'), AddField('description'), AddField('project'), AlterField('drive_url'), AlterField('type'), CreateModel('DocumentVersion'), AddField('current_version') ... (+2 more)
- `0004_season_and_types.py` (ops=4, deps=`('documents', '0003_versions_knowledge_lessons'), ('members', '0014_study_and_charter_exception'), ('projects', '0002_translatable_labels'), ('subsystems', '0003_lifecyclestep_requires_validation'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`) **[SPECIAL: migrations.RunPython]**: AddField('season'), AlterField('type'), AddIndex('document'), RunPython()
- `0005_version_links.py` (ops=7, deps=`('documents', '0004_season_and_types'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AddField('link'), AlterField('category'), AlterField('file'), AlterField('file_name'), AlterField('size'), AlterField('category'), AddConstraint('documentversion')

#### Project B Migrations
- `0001_initial.py` (ops=1, deps=`('members', '0009_membership_subsystem'), ('subsystems', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Document')

### App: `engagement`

#### Project A Migrations
- `0001_initial.py` (ops=3, deps=`('meetings', '0002_council_kind'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Objective'), CreateModel('Training'), CreateModel('VolunteeringActivity')

#### Project B Migrations
- *(none)*

### App: `equipment`

#### Project A Migrations
- `0001_btree_gist.py` (ops=1, deps=``) **[SPECIAL: BtreeGistExtension]**: BtreeGistExtension()
- `0002_initial.py` (ops=3, deps=`('equipment', '0001_btree_gist'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Equipment'), CreateModel('EquipmentMaintenance'), CreateModel('EquipmentReservation')
- `0003_maintenance_editable_performed_at.py` (ops=1, deps=`('equipment', '0002_initial')`): AlterField('performed_at')
- `0004_translatable_labels.py` (ops=23, deps=`('equipment', '0003_maintenance_editable_performed_at'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AlterModelOptions('equipment'), AlterModelOptions('equipmentmaintenance'), AlterModelOptions('equipmentreservation'), AlterField('category'), AlterField('created_at'), AlterField('last_maintenance_at'), AlterField('location'), AlterField('name') ... (+15 more)
- `0005_certifications_loans_workshop.py` (ops=15, deps=`('equipment', '0004_translatable_labels'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`) **[SPECIAL: migrations.RunPython]**: AlterModelOptions('equipment'), AlterModelOptions('equipmentmaintenance'), AlterModelOptions('equipmentreservation'), AddField('description'), AddField('loanable'), AddField('requires_certification'), AddField('cancelled_at'), AddField('cancelled_by') ... (+7 more)

#### Project B Migrations
- `0001_btree_gist.py` (ops=1, deps=``) **[SPECIAL: BtreeGistExtension]**: BtreeGistExtension()
- `0002_initial.py` (ops=3, deps=`('equipment', '0001_btree_gist'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Equipment'), CreateModel('EquipmentMaintenance'), CreateModel('EquipmentReservation')
- `0003_equipment_borrowed_by_equipment_borrowed_until_and_more.py` (ops=3, deps=`('equipment', '0002_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AddField('borrowed_by'), AddField('borrowed_until'), AddField('reference')

### App: `finance`

#### Project A Migrations
- `0001_initial.py` (ops=3, deps=`('members', '0009_membership_subsystem')`): CreateModel('Sponsorship'), CreateModel('Budget'), CreateModel('Expense')
- `0002_initial.py` (ops=10, deps=`('finance', '0001_initial'), ('purchasing', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AddField('invoice'), AddField('purchase_order'), AddField('recorded_by'), AddField('managed_by'), AddConstraint('budget'), AddConstraint('budget'), AddIndex('expense'), AddConstraint('expense') ... (+2 more)
- `0003_expense_editable_recorded_at.py` (ops=1, deps=`('finance', '0002_initial')`): AlterField('recorded_at')
- `0004_translatable_labels.py` (ops=25, deps=`('finance', '0003_expense_editable_recorded_at'), ('members', '0013_translatable_labels'), ('purchasing', '0002_translatable_labels'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AlterModelOptions('budget'), AlterModelOptions('expense'), AlterModelOptions('sponsorship'), AlterField('allocated_amount'), AlterField('created_at'), AlterField('fiscal_year'), AlterField('org_unit'), AlterField('updated_at') ... (+17 more)
- `0005_finance_budgets_expenses_sponsors.py` (ops=8, deps=`('finance', '0004_translatable_labels'), ('purchasing', '0003_approvals_history_currency'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AddField('notes'), AddField('description'), AddField('confirmed_at'), AddField('notes'), AlterField('budget'), AlterField('category'), AddConstraint('expense'), AddConstraint('expense')

#### Project B Migrations
- `0001_initial.py` (ops=3, deps=`('members', '0009_membership_subsystem')`): CreateModel('Sponsorship'), CreateModel('Budget'), CreateModel('Expense')
- `0002_initial.py` (ops=10, deps=`('finance', '0001_initial'), ('purchasing', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AddField('invoice'), AddField('purchase_order'), AddField('recorded_by'), AddField('managed_by'), AddConstraint('budget'), AddConstraint('budget'), AddIndex('expense'), AddConstraint('expense') ... (+2 more)
- `0003_budgetblock_budgetitem_and_more.py` (ops=13, deps=`('finance', '0002_initial'), ('projects', '0007_project_wizard_draft')`): CreateModel('BudgetBlock'), CreateModel('BudgetItem'), AddConstraint('budgetblock'), AddIndex('budgetitem'), AddIndex('budgetitem'), AddIndex('budgetitem'), AddIndex('budgetitem'), AddIndex('budgetitem') ... (+5 more)
- `0004_budgetitem_project_budgetitem_idx_bitem_project.py` (ops=2, deps=`('finance', '0003_budgetblock_budgetitem_and_more'), ('projects', '0007_project_wizard_draft')`): AddField('project'), AddIndex('budgetitem')

### App: `inventory`

#### Project A Migrations
- `0001_initial.py` (ops=2, deps=``): CreateModel('StockItem'), CreateModel('StockMovement')
- `0002_initial.py` (ops=10, deps=`('inventory', '0001_initial'), ('purchasing', '0001_initial'), ('tasks', '0002_tasklink'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AddField('part'), AddField('moved_by'), AddField('related_purchase_order'), AddField('related_task'), AddField('stock_item'), AddIndex('stockitem'), AddConstraint('stockitem'), AddConstraint('stockitem') ... (+2 more)
- `0003_stockmovement_editable_moved_at.py` (ops=3, deps=`('inventory', '0002_initial')`) **[SPECIAL: migrations.RunPython]**: AddField('created_at'), RunPython(), AlterField('moved_at')
- `0004_translatable_labels.py` (ops=16, deps=`('inventory', '0003_stockmovement_editable_moved_at'), ('purchasing', '0002_translatable_labels'), ('tasks', '0003_translatable_labels'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AlterModelOptions('stockitem'), AlterModelOptions('stockmovement'), AlterField('location'), AlterField('min_threshold'), AlterField('part'), AlterField('quantity_available'), AlterField('updated_at'), AlterField('created_at') ... (+8 more)
- `0005_exits_handed_to_one_line_per_place.py` (ops=2, deps=`('inventory', '0004_translatable_labels'), ('purchasing', '0003_approvals_history_currency'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AddField('handed_to'), AddConstraint('stockitem')

#### Project B Migrations
- `0001_initial.py` (ops=2, deps=``): CreateModel('StockItem'), CreateModel('StockMovement')
- `0002_initial.py` (ops=10, deps=`('inventory', '0001_initial'), ('purchasing', '0001_initial'), ('tasks', '0002_tasklink'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AddField('part'), AddField('moved_by'), AddField('related_purchase_order'), AddField('related_task'), AddField('stock_item'), AddIndex('stockitem'), AddConstraint('stockitem'), AddConstraint('stockitem') ... (+2 more)
- `0003_stockitem_unit.py` (ops=1, deps=`('inventory', '0002_initial')`): AddField('unit')
- `0004_stockmovement_deliverable.py` (ops=2, deps=`('inventory', '0003_stockitem_unit'), ('purchasing', '0002_supplier_categories_supplier_partner_since'), ('task_management', '0003_create_ranking_tables'), ('tasks', '0002_tasklink'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AddField('deliverable'), AddIndex('stockmovement')

### App: `meetings`

#### Project A Migrations
- `0001_initial.py` (ops=7, deps=`('members', '0013_translatable_labels'), ('tasks', '0005_convert_statuses'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Meeting'), CreateModel('Attendance'), CreateModel('MeetingAction'), CreateModel('MeetingDecision'), AddIndex('meeting'), AddConstraint('meeting'), AddConstraint('attendance')
- `0002_council_kind.py` (ops=1, deps=`('meetings', '0001_initial')`): AlterField('kind')
- `0003_meeting_link_invited_units.py` (ops=2, deps=`('meetings', '0002_council_kind'), ('members', '0018_governing_rights')`): AddField('invited_units'), AddField('meeting_link')

#### Project B Migrations
- *(none)*

### App: `members`

#### Project A Migrations
- `0001_initial.py` (ops=12, deps=`('auth', '0012_alter_user_first_name_max_length')`): CreateModel('Member'), CreateModel('AlumniProfile'), CreateModel('OrgUnit'), CreateModel('Role'), CreateModel('Membership'), AddIndex('member'), AddIndex('orgunit'), AddConstraint('orgunit') ... (+4 more)
- `0002_orgunit_code_role_code.py` (ops=2, deps=`('members', '0001_initial')`): AddField('code'), AddField('code')
- `0003_role_in_executive_bureau.py` (ops=1, deps=`('members', '0002_orgunit_code_role_code')`): AddField('in_executive_bureau')
- `0004_membership_is_auto.py` (ops=1, deps=`('members', '0003_role_in_executive_bureau')`): AddField('is_auto')
- `0005_remove_role_in_executive_bureau.py` (ops=1, deps=`('members', '0004_membership_is_auto')`): RemoveField('in_executive_bureau')
- `0006_remove_membership_is_auto.py` (ops=1, deps=`('members', '0005_remove_role_in_executive_bureau')`): RemoveField('is_auto')
- `0007_member_code.py` (ops=1, deps=`('members', '0006_remove_membership_is_auto')`): AddField('code')
- `0008_member_facebook_url.py` (ops=1, deps=`('members', '0007_member_code')`): AddField('facebook_url')
- `0009_membership_subsystem.py` (ops=1, deps=`('members', '0008_member_facebook_url'), ('subsystems', '0001_initial')`): AddField('subsystem')
- `0010_loginotp.py` (ops=1, deps=`('members', '0009_membership_subsystem')`): CreateModel('LoginOTP')
- `0011_membership_unique_active.py` (ops=2, deps=`('members', '0010_loginotp'), ('subsystems', '0001_initial')`) **[SPECIAL: migrations.RunPython]**: RunPython(), AddConstraint('membership')
- `0012_member_language.py` (ops=1, deps=`('members', '0011_membership_unique_active')`): AddField('language')
- `0013_translatable_labels.py` (ops=59, deps=`('members', '0012_member_language'), ('subsystems', '0001_initial')`): AlterModelOptions('alumniprofile'), AlterModelOptions('loginotp'), AlterModelOptions('member'), AlterModelOptions('membership'), AlterModelOptions('orgunit'), AlterModelOptions('role'), AlterField('created_at'), AlterField('current_company') ... (+51 more)
- `0014_study_and_charter_exception.py` (ops=3, deps=`('members', '0013_translatable_labels')`): AddField('study_field'), AddField('study_level'), AddField('charter_exception')
- `0015_race_number.py` (ops=3, deps=`('auth', '0012_alter_user_first_name_max_length'), ('members', '0014_study_and_charter_exception')`): AddField('race_number'), AddConstraint('member'), AddConstraint('member')
- `0016_unit_description.py` (ops=1, deps=`('members', '0015_race_number')`): AddField('description')
- `0017_email_topics.py` (ops=1, deps=`('members', '0016_unit_description')`): AddField('muted_email_topics')
- `0018_governing_rights.py` (ops=1, deps=`('auth', '0012_alter_user_first_name_max_length'), ('members', '0017_email_topics')`) **[SPECIAL: migrations.RunPython]**: RunPython()

#### Project B Migrations
- `0001_initial.py` (ops=12, deps=`('auth', '0012_alter_user_first_name_max_length')`): CreateModel('Member'), CreateModel('AlumniProfile'), CreateModel('OrgUnit'), CreateModel('Role'), CreateModel('Membership'), AddIndex('member'), AddIndex('orgunit'), AddConstraint('orgunit') ... (+4 more)
- `0002_orgunit_code_role_code.py` (ops=2, deps=`('members', '0001_initial')`): AddField('code'), AddField('code')
- `0003_role_in_executive_bureau.py` (ops=1, deps=`('members', '0002_orgunit_code_role_code')`): AddField('in_executive_bureau')
- `0004_membership_is_auto.py` (ops=1, deps=`('members', '0003_role_in_executive_bureau')`): AddField('is_auto')
- `0005_remove_role_in_executive_bureau.py` (ops=1, deps=`('members', '0004_membership_is_auto')`): RemoveField('in_executive_bureau')
- `0006_remove_membership_is_auto.py` (ops=1, deps=`('members', '0005_remove_role_in_executive_bureau')`): RemoveField('is_auto')
- `0007_member_code.py` (ops=1, deps=`('members', '0006_remove_membership_is_auto')`): AddField('code')
- `0008_member_facebook_url.py` (ops=1, deps=`('members', '0007_member_code')`): AddField('facebook_url')
- `0009_membership_subsystem.py` (ops=1, deps=`('members', '0008_member_facebook_url'), ('subsystems', '0001_initial')`): AddField('subsystem')
- `0010_loginotp.py` (ops=1, deps=`('members', '0009_membership_subsystem')`): CreateModel('LoginOTP')
- `0011_remove_member_skill_member_academic_year_and_more.py` (ops=7, deps=`('members', '0010_loginotp')`): RemoveField('skill'), AddField('academic_year'), AddField('number'), AddField('skills'), AddField('description'), AddField('head_member'), AddField('short_name')
- `0012_orgunit_technical_types.py` (ops=5, deps=`('members', '0011_remove_member_skill_member_academic_year_and_more')`) **[SPECIAL: migrations.RunPython]**: AddField('is_system_seeded'), AlterField('type'), AddConstraint('orgunit'), AddConstraint('orgunit'), RunPython()
- `0013_role_groups_and_scopes.py` (ops=11, deps=`('auth', '0012_alter_user_first_name_max_length'), ('members', '0012_orgunit_technical_types'), ('projects', '0006_backfill_project_manager_memberships')`): RemoveConstraint('uq_role_name_scope'), AddField('default_scope_level'), AddField('grants_executive_bureau'), AddField('is_system_seeded'), AddField('permission_group'), AddField('project'), AlterField('scope'), AddIndex('role') ... (+3 more)
- `0014_backfill_role_groups_and_flags.py` (ops=1, deps=`('auth', '0012_alter_user_first_name_max_length'), ('members', '0013_role_groups_and_scopes')`) **[SPECIAL: migrations.RunPython]**: RunPython()

### App: `projects`

#### Project A Migrations
- `0001_initial.py` (ops=7, deps=`('members', '0008_member_facebook_url'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Project'), CreateModel('ProjectMember'), AddIndex('project'), AddIndex('project'), AddConstraint('project'), AddConstraint('projectmember'), AddConstraint('projectmember')
- `0002_translatable_labels.py` (ops=20, deps=`('members', '0013_translatable_labels'), ('projects', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AlterModelOptions('project'), AlterModelOptions('projectmember'), AlterField('category'), AlterField('code'), AlterField('created_at'), AlterField('description'), AlterField('end_date'), AlterField('name') ... (+12 more)
- `0003_work_orders.py` (ops=2, deps=`('members', '0015_race_number'), ('projects', '0002_translatable_labels'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AddField('key'), AddConstraint('project')
- `0004_project_season.py` (ops=1, deps=`('projects', '0003_work_orders'), ('task_management', '0001_initial')`): AddField('season')
- `0005_project_departments.py` (ops=1, deps=`('members', '0018_governing_rights'), ('projects', '0004_project_season')`): AddField('departments')

#### Project B Migrations
- `0001_initial.py` (ops=7, deps=`('members', '0008_member_facebook_url'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Project'), CreateModel('ProjectMember'), AddIndex('project'), AddIndex('project'), AddConstraint('project'), AddConstraint('projectmember'), AddConstraint('projectmember')
- `0002_project_progress.py` (ops=1, deps=`('projects', '0001_initial')`): AddField('progress')
- `0003_project_season.py` (ops=2, deps=`('members', '0011_remove_member_skill_member_academic_year_and_more'), ('projects', '0002_project_progress'), ('task_management', '0003_create_ranking_tables'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AddField('season'), AddIndex('project')
- `0004_project_kind_and_program_hierarchy.py` (ops=7, deps=`('members', '0011_remove_member_skill_member_academic_year_and_more'), ('projects', '0003_project_season'), ('task_management', '0005_subsystem_links'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`) **[SPECIAL: migrations.RunPython]**: AddField('parent_project'), AddField('project_kind'), AlterField('category'), AddIndex('project'), AddIndex('project'), AddConstraint('project'), RunPython()
- `0005_projectmember_scopes.py` (ops=13, deps=`('members', '0012_orgunit_technical_types'), ('projects', '0004_project_kind_and_program_hierarchy'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): RemoveConstraint('uq_project_member_project_member'), AddField('assigned_by'), AddField('is_project_manager'), AddField('org_unit'), AddField('role_ref'), AddField('scope_type'), AddField('updated_at'), AddIndex('projectmember') ... (+5 more)
- `0006_backfill_project_manager_memberships.py` (ops=1, deps=`('projects', '0005_projectmember_scopes')`) **[SPECIAL: migrations.RunPython]**: RunPython()
- `0007_project_wizard_draft.py` (ops=1, deps=`('projects', '0006_backfill_project_manager_memberships'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('ProjectWizardDraft')

### App: `purchasing`

#### Project A Migrations
- `0001_initial.py` (ops=26, deps=`('members', '0009_membership_subsystem'), ('subsystems', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Part'), CreateModel('PurchaseRequest'), CreateModel('ShippingAddress'), CreateModel('Supplier'), CreateModel('PurchaseOrder'), CreateModel('Invoice'), CreateModel('InvoiceLineItem'), AddIndex('part') ... (+18 more)
- `0002_translatable_labels.py` (ops=70, deps=`('members', '0013_translatable_labels'), ('purchasing', '0001_initial'), ('subsystems', '0002_translatable_labels'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AlterModelOptions('invoice'), AlterModelOptions('invoicelineitem'), AlterModelOptions('part'), AlterModelOptions('purchaseorder'), AlterModelOptions('purchaserequest'), AlterModelOptions('shippingaddress'), AlterModelOptions('supplier'), AlterField('created_at') ... (+62 more)
- `0003_approvals_history_currency.py` (ops=17, deps=`('members', '0013_translatable_labels'), ('purchasing', '0002_translatable_labels'), ('subsystems', '0003_lifecyclestep_requires_validation'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`) **[SPECIAL: migrations.RunPython]**: CreateModel('PurchaseRequestEvent'), AddField('currency'), AddField('exchange_rate'), AddField('total_price_dzd'), RunPython(), AddField('org_unit'), AddField('subsystem'), AddField('suggested_supplier') ... (+9 more)
- `0004_grouped_orders_partial_deliveries.py` (ops=6, deps=`('purchasing', '0003_approvals_history_currency'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`) **[SPECIAL: migrations.RunPython]**: AddField('quantity_received'), AddField('quantity'), AlterField('action'), CreateModel('OrderBatch'), AddField('batch'), RunPython()

#### Project B Migrations
- `0001_initial.py` (ops=26, deps=`('members', '0009_membership_subsystem'), ('subsystems', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Part'), CreateModel('PurchaseRequest'), CreateModel('ShippingAddress'), CreateModel('Supplier'), CreateModel('PurchaseOrder'), CreateModel('Invoice'), CreateModel('InvoiceLineItem'), AddIndex('part') ... (+18 more)
- `0002_supplier_categories_supplier_partner_since.py` (ops=2, deps=`('purchasing', '0001_initial')`): AddField('categories'), AddField('partner_since')
- `0003_purchaserequest_bom_links.py` (ops=5, deps=`('bom', '0001_initial'), ('purchasing', '0002_supplier_categories_supplier_partner_since'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AddField('bom_cost_item'), AddField('bom_line'), AddIndex('purchaserequest'), AddIndex('purchaserequest'), AddConstraint('purchaserequest')

### App: `ranking`

#### Project A Migrations
- `0001_initial.py` (ops=4, deps=`migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('RankingPublication'), CreateModel('ContributionPoint'), CreateModel('MonthlyAssessment'), CreateModel('MonthlyScore')

#### Project B Migrations
- *(none)*

### App: `reporting`

#### Project A Migrations
- `0001_initial.py` (ops=1, deps=`migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('SavedReport')
- `0002_translatable_labels.py` (ops=5, deps=`('reporting', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AlterModelOptions('savedreport'), AlterField('config_json'), AlterField('created_at'), AlterField('created_by'), AlterField('name')

#### Project B Migrations
- `0001_initial.py` (ops=1, deps=`migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('SavedReport')

### App: `subsystems`

#### Project A Migrations
- `0001_initial.py` (ops=8, deps=`('members', '0008_member_facebook_url'), ('projects', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('LifecycleStep'), CreateModel('Subsystem'), CreateModel('MemberSubsystem'), CreateModel('SubsystemStepProgress'), AddConstraint('subsystem'), AddConstraint('membersubsystem'), AddConstraint('membersubsystem'), AddConstraint('subsystemstepprogress')
- `0002_translatable_labels.py` (ops=31, deps=`('members', '0013_translatable_labels'), ('projects', '0002_translatable_labels'), ('subsystems', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AlterModelOptions('lifecyclestep'), AlterModelOptions('membersubsystem'), AlterModelOptions('subsystem'), AlterModelOptions('subsystemstepprogress'), AlterField('applies_to_ev'), AlterField('applies_to_ic'), AlterField('created_at'), AlterField('name') ... (+23 more)
- `0003_lifecyclestep_requires_validation.py` (ops=2, deps=`('subsystems', '0002_translatable_labels')`) **[SPECIAL: migrations.RunPython]**: AddField('requires_validation'), RunPython()

#### Project B Migrations
- `0001_initial.py` (ops=8, deps=`('members', '0008_member_facebook_url'), ('projects', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('LifecycleStep'), CreateModel('Subsystem'), CreateModel('MemberSubsystem'), CreateModel('SubsystemStepProgress'), AddConstraint('subsystem'), AddConstraint('membersubsystem'), AddConstraint('membersubsystem'), AddConstraint('subsystemstepprogress')
- `0002_hardening_and_history.py` (ops=12, deps=`('members', '0011_remove_member_skill_member_academic_year_and_more'), ('projects', '0003_project_season'), ('subsystems', '0001_initial'), ('task_management', '0005_subsystem_links'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('SubsystemStatusHistory'), AddField('is_validation_step'), AddField('description'), AddField('updated_at'), AddIndex('membersubsystem'), AddIndex('subsystem'), AddIndex('subsystemstepprogress'), AddConstraint('membersubsystem') ... (+4 more)
- `0003_project_independent_lifecycle_steps.py` (ops=13, deps=`('projects', '0006_backfill_project_manager_memberships'), ('subsystems', '0002_hardening_and_history')`): CreateModel('ProjectLifecycleStep'), AlterModelOptions('lifecyclestep'), AddField('is_system_seeded'), AddField('project'), AlterField('step_order'), AddIndex('lifecyclestep'), AddConstraint('lifecyclestep'), AddConstraint('lifecyclestep') ... (+5 more)
- `0004_backfill_project_lifecycle_steps.py` (ops=1, deps=`('projects', '0006_backfill_project_manager_memberships'), ('subsystems', '0003_project_independent_lifecycle_steps')`) **[SPECIAL: migrations.RunPython]**: RunPython()
- `0005_subsystem_owned_lifecycle_steps.py` (ops=9, deps=`('subsystems', '0004_backfill_project_lifecycle_steps')`) **[SPECIAL: migrations.RunPython]**: AddField('step_order'), AddField('is_validation_step_override'), RunPython(), AlterModelOptions('subsystemstepprogress'), AddIndex('subsystemstepprogress'), AddConstraint('subsystemstepprogress'), DeleteModel('ProjectLifecycleStep'), RemoveField('applies_to_ic') ... (+1 more)

### App: `task_management`

#### Project A Migrations
- `0001_initial.py` (ops=87, deps=`('members', '0018_governing_rights'), ('projects', '0003_work_orders'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`) **[SPECIAL: migrations.RunSQL]**: RunSQL(), CreateModel('Blocker'), CreateModel('BlockerValidation'), CreateModel('Deliverable'), AddField('deliverable'), CreateModel('DeliverableProposal'), CreateModel('DependencyLink'), AddField('dependency_link') ... (+79 more)

#### Project B Migrations
- `0001_create_ranking_schema_and_extensions.py` (ops=2, deps=`('equipment', '0001_btree_gist'), ('members', '0011_remove_member_skill_member_academic_year_and_more'), ('projects', '0002_project_progress')`) **[SPECIAL: migrations.RunSQL, migrations.RunSQL]**: RunSQL(), RunSQL()
- `0002_create_public_tables.py` (ops=116, deps=`('members', '0011_remove_member_skill_member_academic_year_and_more'), ('projects', '0002_project_progress'), ('task_management', '0001_create_ranking_schema_and_extensions'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Blocker'), CreateModel('BlockerResolution'), CreateModel('Deliverable'), AddField('deliverable'), CreateModel('DependencyLink'), AddField('dependency_link'), CreateModel('ManualDependencyReleaseAudit'), CreateModel('Milestone') ... (+108 more)
- `0003_create_ranking_tables.py` (ops=29, deps=`('task_management', '0002_create_public_tables'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('FormulaVersion'), CreateModel('CalculationRun'), CreateModel('QualityInput'), CreateModel('RankingAuditLog'), CreateModel('ScoreSnapshot'), AddField('season'), CreateModel('TimeInput'), CreateModel('WoBudgetRubric') ... (+21 more)
- `0004_workorder_budget_tier_nullable.py` (ops=3, deps=`('members', '0011_remove_member_skill_member_academic_year_and_more'), ('projects', '0003_project_season'), ('task_management', '0003_create_ranking_tables'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): RemoveConstraint('ck_wo_budget_tier'), AlterField('budget_tier'), AddConstraint('workorder')
- `0005_subsystem_links.py` (ops=6, deps=`('members', '0011_remove_member_skill_member_academic_year_and_more'), ('projects', '0003_project_season'), ('subsystems', '0001_initial'), ('task_management', '0004_workorder_budget_tier_nullable'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AddField('lifecycle_step'), AddField('subsystem'), AddField('subsystem'), AddIndex('deliverable'), AddIndex('deliverable'), AddIndex('workorder')

### App: `tasks`

#### Project A Migrations
- `0001_initial.py` (ops=7, deps=`('projects', '0001_initial'), ('subsystems', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Task'), CreateModel('TaskAssignee'), CreateModel('TaskComment'), AddIndex('task'), AddIndex('task'), AddConstraint('taskassignee'), AddConstraint('taskassignee')
- `0002_tasklink.py` (ops=1, deps=`('tasks', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('TaskLink')
- `0003_translatable_labels.py` (ops=30, deps=`('projects', '0001_initial'), ('subsystems', '0001_initial'), ('tasks', '0002_tasklink'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AlterModelOptions('task'), AlterModelOptions('taskassignee'), AlterModelOptions('taskcomment'), AlterModelOptions('tasklink'), AlterField('created_at'), AlterField('created_by'), AlterField('description'), AlterField('due_date') ... (+22 more)
- `0004_blockers_points_validation.py` (ops=27, deps=`('members', '0013_translatable_labels'), ('projects', '0002_translatable_labels'), ('subsystems', '0003_lifecyclestep_requires_validation'), ('tasks', '0003_translatable_labels'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Blocker'), CreateModel('TaskEvent'), AddField('actual_deliverable'), AddField('deliverable'), AddField('initial_due_date'), AddField('points'), AddField('quality_mark'), AddField('scored') ... (+19 more)
- `0005_convert_statuses.py` (ops=1, deps=`('tasks', '0004_blockers_points_validation')`) **[SPECIAL: migrations.RunPython]**: RunPython()
- `0006_work_orders.py` (ops=8, deps=`('projects', '0003_work_orders'), ('subsystems', '0003_lifecyclestep_requires_validation'), ('tasks', '0005_convert_statuses'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`) **[SPECIAL: migrations.RunPython]**: AddField('current_phase'), AddField('next_step'), AddField('number'), AddField('progress'), AlterField('kind'), AddConstraint('task'), RunPython(), AddConstraint('task')
- `0007_task_department.py` (ops=1, deps=`('members', '0018_governing_rights'), ('tasks', '0006_work_orders')`): AddField('department')

#### Project B Migrations
- `0001_initial.py` (ops=7, deps=`('projects', '0001_initial'), ('subsystems', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('Task'), CreateModel('TaskAssignee'), CreateModel('TaskComment'), AddIndex('task'), AddIndex('task'), AddConstraint('taskassignee'), AddConstraint('taskassignee')
- `0002_tasklink.py` (ops=1, deps=`('tasks', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('TaskLink')

### App: `telemetry`

#### Project A Migrations
- `0001_initial.py` (ops=5, deps=`('subsystems', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('CompetitionEdition'), CreateModel('TelemetrySession'), CreateModel('TelemetryDataPoint'), AddIndex('telemetrysession'), AddIndex('telemetrydatapoint')
- `0002_translatable_labels.py` (ops=19, deps=`('subsystems', '0002_translatable_labels'), ('telemetry', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): AlterModelOptions('competitionedition'), AlterModelOptions('telemetrydatapoint'), AlterModelOptions('telemetrysession'), AlterField('created_at'), AlterField('location'), AlterField('name'), AlterField('year'), AlterField('id') ... (+11 more)

#### Project B Migrations
- `0001_initial.py` (ops=5, deps=`('subsystems', '0001_initial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)`): CreateModel('CompetitionEdition'), CreateModel('TelemetrySession'), CreateModel('TelemetryDataPoint'), AddIndex('telemetrysession'), AddIndex('telemetrydatapoint')

