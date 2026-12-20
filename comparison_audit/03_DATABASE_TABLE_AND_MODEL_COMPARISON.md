# 03 — Database Table and Model Comparison

> **Scope:** Exhaustive table-by-table and model-by-model comparison of every Django model defined in Project A (`backend/apps/`) and Project B (`ENPRacingTeam101/backend/apps/`). Generated from complete AST inspection of every non-migration `.py` file; 0 models omitted.

## 1. High-Level Database Summary

| Metric                                        | Project A (`backend/`) | Project B (`ENPRacingTeam101/backend/`) |
| --------------------------------------------- | ---------------------- | --------------------------------------- | ------------------------------------------------------------------ |
| Django apps with models                       | 18                     | 14                                      |
| Concrete models (DB tables)                   | **98**                 | **87**                                  |
| Explicit model fields declared                | **941**                | **834**                                 |
| Migration files                               | **83**                 | **55**                                  |
| Models present in BOTH (incl. 1 renamed pair) | 72                     | 72                                      | # ENP RACING TEAM — COMPLETE CODEBASE COMPARISON & TECHNICAL AUDIT |

## 1. Objective

I have two versions of the same ENP Racing Team project.

- **Project A — Main Integrated Project:** The main project, developed collaboratively. It contains the frontend, backend, and other project components. My friend primarily worked on this version and developed several features and modules.
- **Project B — My Backend Project:** Located inside Project A in a folder named `EnpRacingTeam101`. This is my separate backend-focused implementation. It does not contain a frontend. I worked extensively on the backend architecture, business logic, database design, data models, module workflows, validations, permissions, and implementation details.

Both projects are based on the same overall application, but their implementations are not necessarily identical.

My work contains many additional details and more developed implementations, particularly in the backend and database layer.

**Your task is to perform an exhaustive, systematic, technically rigorous comparison of both projects.**

The objective is to understand exactly what each project contains, identify every difference, and determine how to eventually consolidate them into one coherent project without losing the work implemented in either version.

This is an AUDIT ONLY.

**Do not modify, delete, overwrite, merge, refactor, migrate, or generate implementation code.**

---

## 2. First: Understand Both Project Structures

Before comparing implementations:

1. Inspect the complete directory structure of Project A.
2. Inspect the complete directory structure of Project B (`EnpRacingTeam101`).
3. Identify their respective:
   - Frameworks and technologies.
   - Backend architecture.
   - Frontend architecture.
   - Applications and modules.
   - Configuration files.
   - Database configuration.
   - Models and entities.
   - Serializers and schemas.
   - Views, controllers, and API endpoints.
   - Services and business logic.
   - Permissions and authentication.
   - Signals, tasks, and background jobs.
   - Tests and documentation.
   - Dependencies and environment configuration.

Produce a structural overview of both projects.

Do not assume that identically named modules have identical functionality.

Also, do not assume that a missing frontend in Project B means its backend implementation is incomplete.

---

## 3. Module-by-Module Comparison

Identify every module in both projects.

For each module, compare:

### A. Functional coverage

- Features implemented in Project A.
- Features implemented in Project B.
- Features present in both.
- Features missing from either project.
- Features partially implemented.
- Features implemented but not connected to the rest of the application.

### B. Implementation depth

Compare the actual implementation, not just whether a file or class exists.

For example:

- Business rules.
- Workflows and state transitions.
- Validation rules.
- Permission checks.
- Calculations and formulas.
- Relationships with other modules.
- Error handling.
- Edge cases.
- Automatic processes.
- Signals and side effects.
- API behavior.
- Transaction management.

Identify cases where a feature exists in both projects but Project B has a more complete or detailed implementation.

Do not automatically consider one implementation better because it has more lines of code.

### C. Completeness classification

Classify every feature using:

- **Complete:** Fully implemented and operational.
- **Partially implemented:** Some functionality exists, but important parts are missing.
- **Scaffolded:** Models or files exist, but the actual functionality is limited.
- **Missing:** No corresponding implementation.
- **Different implementation:** Both versions implement the feature differently.
- **Requires verification:** Cannot establish its operational status through static inspection alone.

---

## 4. EXTREMELY IMPORTANT: Exhaustive Database Comparison

This is one of the highest-priority parts of the audit.

I specifically want a detailed comparison of the database architecture, not a superficial comparison of model names.

Inspect every model in both backends.

Compare every database table and every field/attribute.

### A. Table-by-table comparison

For each table/model, identify:

- Model/table name.
- Application/module.
- Purpose.
- Whether it exists in Project A.
- Whether it exists in Project B.
- Whether the implementation is equivalent.
- Differences in structure and functionality.

### B. Field-by-field comparison

For EVERY model, compare EVERY field.

Include:

| Attribute       | Required information                                              |
| --------------- | ----------------------------------------------------------------- |
| Field name      | Exact field name                                                  |
| Field type      | CharField, TextField, IntegerField, DecimalField, UUIDField, etc. |
| Null            | null=True/False                                                   |
| Blank           | blank=True/False                                                  |
| Default         | Exact default value or callable                                   |
| Unique          | Unique constraint                                                 |
| Primary key     | Whether it is a primary key                                       |
| Choices         | All available choices                                             |
| Max length      | Exact value                                                       |
| Precision       | max_digits and decimal_places                                     |
| Foreign key     | Referenced model                                                  |
| on_delete       | CASCADE, PROTECT, SET_NULL, etc.                                  |
| related_name    | Exact reverse relationship                                        |
| Index           | Whether indexed                                                   |
| Help text       | If present                                                        |
| Validators      | All validators                                                    |
| Database column | db_column if specified                                            |
| Other options   | Any additional field configuration                                |

Do not summarize multiple fields into a single statement.

Do not omit fields because they appear unimportant.

### C. Relationships

Compare every:

- ForeignKey.
- OneToOneField.
- ManyToManyField.
- Through model.
- Reverse relationship.
- GenericForeignKey, if present.

For each relationship, explain:

- Source model.
- Target model.
- Relationship type.
- on_delete behavior.
- related_name.
- Whether the relationship is optional.
- Whether it introduces cascading behavior.
- Whether the relationship differs between the two versions.

### D. Database constraints and indexes

Compare:

- UniqueConstraint.
- CheckConstraint.
- Index.
- Conditional constraints.
- Composite indexes.
- Case-insensitive uniqueness.
- Ordering.
- Model Meta options.

Identify constraints that exist in one version but are missing in the other.

### E. Database migrations

Inspect migration histories in both projects.

Identify:

- Models created or removed.
- Fields added, removed, or altered.
- Relationship changes.
- Constraint changes.
- Data migrations.
- Migration dependencies.
- Potential conflicting migrations.
- Differences between migration history and current model definitions.

Do not assume that identical models mean compatible database schemas.

### F. Cross-module relationships

Pay special attention to relationships between applications.

For example:

- Members and permissions.
- Projects and organizational units.
- Tasks and deliverables.
- Documents and projects.
- Purchasing and inventory.
- Inventory and equipment.
- Finance and purchasing.
- Notifications and related entities.
- Reporting and other modules.

Identify missing relationships, inconsistent foreign keys, duplicated entities, and differences in ownership.

### G. Database comparison deliverable

Produce a complete field-level comparison.

For example:

| Model       | Field  | Project A              | Project B               | Difference            | Impact                 |
| ----------- | ------ | ---------------------- | ----------------------- | --------------------- | ---------------------- |
| Member      | email  | CharField, unique=True | EmailField, unique=True | Different field type  | Validation differences |
| Deliverable | status | Limited choices        | Extended choices        | Missing states in A   | Workflow impact        |
| Project     | season | Missing                | CharField               | Additional field in B | Project organization   |

These are illustrative examples only. Never assume these differences actually exist.

Create a separate section for each model.

**The final audit must account for every model and every field in both projects.**

---

## 5. Business Logic and Workflow Comparison

This section is just as important as the database comparison.

For each module, reconstruct the actual business workflows.

For example:

1. What triggers the process?
2. Who is allowed to initiate it?
3. What data is required?
4. What validations are performed?
5. What happens after submission?
6. What status transitions are possible?
7. Who approves or rejects the operation?
8. What happens automatically?
9. What happens when an operation fails?
10. What other modules are affected?

Compare both implementations step by step.

Pay particular attention to:

- State machines.
- Approval pipelines.
- Role-based workflows.
- Multi-step operations.
- Automatic calculations.
- Financial logic.
- Inventory movements.
- Task dependencies.
- Notifications.
- Audit trails.
- Business-specific edge cases.

If Project B has more detailed logic, document exactly what is missing from Project A.

Do not simply say "Project B has better task management."

Explain precisely which rules, conditions, transitions, validations, and behaviors are absent.

---

## 6. API Comparison

Compare every API endpoint in both backends.

For each endpoint, document:

- HTTP method.
- URL.
- Application.
- Purpose.
- Authentication requirements.
- Permission requirements.
- Input parameters.
- Request body.
- Validation.
- Response structure.
- Error responses.
- Business logic executed.
- Database operations.
- Side effects.
- Related endpoints.

Identify:

- Endpoints present only in Project A.
- Endpoints present only in Project B.
- Endpoints implemented in both but with different behavior.
- Endpoints with different request or response schemas.
- Missing CRUD operations.
- Missing filtering, search, pagination, or ordering.
- Inconsistent naming conventions.
- Frontend integration incompatibilities.

Pay attention to whether the frontend in Project A expects API structures that differ from the actual backend implementation in either project.

---

## 7. Authentication, Authorization and Security

Compare:

- Authentication mechanisms.
- Login and logout.
- Session management.
- JWT, if present.
- OTP and invitation systems.
- Password handling.
- CSRF protection.
- Cookie configuration.
- Role-based access control.
- Object-level permissions.
- Module-level permissions.
- Admin privileges.
- Permission inheritance.
- Security-sensitive API endpoints.
- Audit logging.
- Environment variables and secrets handling.

Identify security differences and potential vulnerabilities.

Never expose actual secrets, API keys, tokens, or passwords in the report. Only identify their locations and configuration risks.

---

## 8. Frontend-to-Backend Compatibility

Since Project A contains the frontend and Project B does not, this comparison must be handled differently.

Do not penalize Project B for not having frontend files.

Instead, inspect the frontend in Project A and identify what its backend needs to provide.

Compare the frontend's expectations against the actual backend implementations.

Inspect:

- API URLs.
- Request payloads.
- Response schemas.
- Field names.
- Enumerations and statuses.
- Authentication behavior.
- Permissions.
- Error handling.
- Pagination.
- Filtering.
- Data relationships.
- Dashboard statistics.
- Forms and validation requirements.

Identify every incompatibility between the frontend and the backend versions.

For each mismatch, explain which backend implementation supports the frontend correctly and what adaptation would be required.

Also identify frontend features that currently have no corresponding backend implementation.

---

## 9. Configuration, Dependencies and Infrastructure

Compare:

- Django versions.
- Python versions.
- requirements.txt.
- Installed packages.
- PostgreSQL configuration.
- Redis.
- Celery.
- Django Channels.
- WebSockets.
- File storage.
- Docker and Docker Compose.
- Environment variables.
- Static and media files.
- CORS and CSRF settings.
- Logging.
- Development and production settings.

Identify configuration conflicts and potential deployment issues.

---

## 10. Testing and Code Quality

Compare:

- Unit tests.
- Integration tests.
- API tests.
- Model tests.
- Permission tests.
- Workflow tests.
- Test coverage, where measurable.
- Missing critical tests.
- Duplicate code.
- Circular dependencies.
- Architectural inconsistencies.
- Unused code.
- Potential bugs.
- Inconsistent naming and conventions.

Do not claim that a feature works merely because its code exists.

Distinguish static implementation evidence from behavior verified by tests.

Do not run destructive operations, migrations, or tests that could modify databases or external resources.

---

# 11. FINAL DELIVERABLES

Produce a structured audit report in Markdown.

Save the report inside a NEW documentation folder or another appropriate documentation location in Project A, without overwriting existing files.

Suggested structure:

`comparison_audit/`

- `00_EXECUTIVE_SUMMARY.md`
- `01_PROJECT_ARCHITECTURE.md`
- `02_MODULE_BY_MODULE_COMPARISON.md`
- `03_DATABASE_TABLE_AND_MODEL_COMPARISON.md`
- `04_DATABASE_FIELD_LEVEL_COMPARISON.md`
- `05_DATABASE_RELATIONSHIPS_AND_CONSTRAINTS.md`
- `06_MIGRATION_COMPARISON.md`
- `07_BUSINESS_LOGIC_AND_WORKFLOWS.md`
- `08_API_ENDPOINT_COMPARISON.md`
- `09_AUTHENTICATION_AND_PERMISSIONS.md`
- `10_FRONTEND_BACKEND_COMPATIBILITY.md`
- `11_INFRASTRUCTURE_AND_DEPENDENCIES.md`
- `12_TESTING_AND_CODE_QUALITY.md`
- `13_MISSING_FEATURES_AND_IMPLEMENTATION_GAPS.md`
- `14_CONSOLIDATION_AND_MERGE_RECOMMENDATIONS.md`
- `15_COMPLETE_DIFFERENCE_INVENTORY.md`

You may add supporting files when necessary, especially for large field-level database comparisons.

## 12. Consolidation Recommendations

After completing the audit, recommend a consolidation strategy.

Classify every significant difference into:

1. **Preserve from Project A:** Functionality or architecture that should be retained.
2. **Preserve from Project B:** More complete backend logic, models, workflows, or database structures that should be retained.
3. **Merge:** Features that complement each other.
4. **Adapt:** Features that need modifications to become compatible.
5. **Resolve conflict:** Two implementations represent different approaches to the same functionality.
6. **Investigate:** Insufficient evidence to recommend a decision.

For every recommendation, explain:

- What should be retained.
- Why.
- What depends on it.
- Potential breaking changes.
- Database implications.
- API implications.
- Frontend implications.
- Migration risks.

Prioritize preserving the more complete business logic and database design rather than automatically favoring the main branch.

However, do not assume Project B is always superior. Evaluate both implementations objectively.

---

# 13. CRITICAL RULES

1. This is a read-only technical audit, apart from creating the requested documentation files.
2. Do not modify existing source code.
3. Do not perform a Git merge.
4. Do not switch branches.
5. Do not commit or push.
6. Do not delete or overwrite files.
7. Do not run migrations against any database.
8. Do not reset, recreate, or alter any database.
9. Do not install or update dependencies.
10. Do not assume that a missing file means missing functionality; inspect the relevant implementation elsewhere.
11. Do not compare only filenames or Git diffs.
12. Follow the complete implementation across models, serializers, views, services, signals, permissions, and tests.
13. Do not skip models or fields because the report becomes large.
14. If the analysis is too large, split it into phases and maintain a checklist of completed and pending modules.
15. Record exact file paths and line references for every important finding.
16. Distinguish verified facts from assumptions.
17. Never invent functionality or database differences.
18. Preserve all existing work in both projects.

# 14. FINAL EXPECTATION

I do not want a superficial report saying that one project has more features than the other.

I want a genuine engineering-level comparison.

Imagine that you are auditing two production codebases before consolidating them into a single system.

I need to know:

- Every module.
- Every feature.
- Every model.
- Every database table.
- Every attribute.
- Every relationship.
- Every constraint.
- Every API endpoint.
- Every business rule.
- Every workflow.
- Every permission.
- Every important implementation detail.

**The most important question is: What exactly did I implement in my backend project that is missing, simplified, incomplete, or implemented differently in the main project?**

I also need to know what my friend's project has that my backend project does not, so we do not lose his work.

The final result must allow us to make informed consolidation decisions with full visibility into both codebases.

Start by identifying and confirming the two project roots. Then proceed with the audit systematically.
| Models exclusive to Project A | **26** | — |
| Models exclusive to Project B | — | **15** |

### Key Architectural Database Highlights

- **PostgreSQL `ranking` schema in `task_management`:** Both Project A and Project B place FCSS scoring tables (`formula_versions`, `wo_budget_rubrics`, `quality_inputs`, `time_inputs`, `calculation_runs`, `score_snapshots`, `ranking_audit_log`, `fcss_members`) in a dedicated PostgreSQL schema (`"ranking"."..."`) — inspect exact `Meta.db_table` values below!
- **PostgreSQL `GeneratedField` (Project B only):** Project B uses Django 5+/6+ `models.GeneratedField(..., db_persist=True)` in `bom` / `finance` for database-enforced computed columns.
- **PostgreSQL `pgvector` (`VectorField`, Project A & B):** Project A uses `pgvector.django.VectorField(dimensions=1024)` in `assistant.SourcePassage` for RAG embeddings; both enable the `vector` extension.
- **PostgreSQL `btree_gist` & `ExclusionConstraint` (Project A & B):** Used in `equipment.EquipmentReservation` to prevent overlapping reservations at the database level.
- **Renamed Equivalent Table:** `task_management.ReliefInterval` (Project A) corresponds to `task_management.DependencyReliefInterval` (Project B).
- **Duplicate Domain Entities in Project A:** Project A has BOTH `apps.tasks` (`Task`, `Blocker`, etc.) AND `apps.task_management` (`WorkOrder`, `Deliverable`, `Blocker`, etc.), AND BOTH `apps.ranking` (`MonthlyScore`, `ContributionPoint`, etc.) AND `apps.task_management` FCSS scoring tables (`ScoreSnapshot`, `CalculationRun`, etc.).

## 2. Complete Table-by-Table & Model-by-Model Matrix

| App               | Model (A / B)                                 | Effective DB Table (A / B)                                                                     | Exists A                                                 | Exists B                                                     | Classification                      | Structural Summary (Fields, Constraints, Indexes)                                                                                                                                                                                                                                                                   |
| ----------------- | --------------------------------------------- | ---------------------------------------------------------------------------------------------- | -------------------------------------------------------- | ------------------------------------------------------------ | ----------------------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `assistant`       | `AssistantSource`                             | `assistant_assistantsource`                                                                    | Yes (`apps/assistant/models.py:L36`)                     | No                                                           | **Project A only**                  | Fields=11, Constraints=0, Indexes=0 — A file the assistant answers from: the charter, a rules book, a document of the                                                                                                                                                                                               |
| `assistant`       | `SourcePassage`                               | `assistant_sourcepassage`                                                                      | Yes (`apps/assistant/models.py:L65`)                     | No                                                           | **Project A only**                  | Fields=5, Constraints=0, Indexes=0 — A piece of a source's text (about 1,000 characters) with its vector, found by th                                                                                                                                                                                               |
| `assistant`       | `Conversation`                                | `assistant_conversation`                                                                       | Yes (`apps/assistant/models.py:L84`)                     | No                                                           | **Project A only**                  | Fields=4, Constraints=0, Indexes=0 — A member's questions and the assistant's answers: only that member reads it.                                                                                                                                                                                                   |
| `assistant`       | `AssistantMessage`                            | `assistant_assistantmessage`                                                                   | Yes (`apps/assistant/models.py:L107`)                    | No                                                           | **Project A only**                  | Fields=5, Constraints=0, Indexes=0                                                                                                                                                                                                                                                                                  |
| `bom`             | `BomTemplate`                                 | `bom_bomtemplate`                                                                              | No                                                       | Yes (`apps/bom/models.py:L53`)                               | **Project B only**                  | Fields=14, Constraints=0, Indexes=1 — Reusable structural blueprint for Bills of Materials across projects. Allows For                                                                                                                                                                                              |
| `bom`             | `BomRateCatalogItem`                          | `bom_bomratecatalogitem`                                                                       | No                                                       | Yes (`apps/bom/models.py:L94`)                               | **Project B only**                  | Fields=13, Constraints=4, Indexes=1 — Reusable P/M/F/T (Process / Material / Fastener / Tooling) cost & carbon rate li                                                                                                                                                                                              |
| `bom`             | `BomDocument`                                 | `bom_bomdocument`                                                                              | No                                                       | Yes (`apps/bom/models.py:L162`)                              | **Project B only**                  | Fields=20, Constraints=5, Indexes=2 — Versioned Bill of Materials document belonging to a Project (r1, r2, ...). Edita                                                                                                                                                                                              |
| `bom`             | `BomSection`                                  | `bom_bomsection`                                                                               | No                                                       | Yes (`apps/bom/models.py:L274`)                              | **Project B only**                  | Fields=9, Constraints=3, Indexes=1 — Level 1 BOM grouping (e.g., FSUK System BR / FR / DR / EN / EL / MS / ST / SU /                                                                                                                                                                                                |
| `bom`             | `BomAssembly`                                 | `bom_bomassembly`                                                                              | No                                                       | Yes (`apps/bom/models.py:L324`)                              | **Project B only**                  | Fields=10, Constraints=3, Indexes=3 — Level 2 BOM grouping (e.g., Brake Lines [0004], Fuel Tank [0032], Front Uprights                                                                                                                                                                                              |
| `bom`             | `BomLine`                                     | `bom_bomline`                                                                                  | No                                                       | Yes (`apps/bom/models.py:L387`)                              | **Project B only**                  | Fields=23, Constraints=5, Indexes=4 — Level 3 BOM row representing a single Bought ('b') or Made ('m') part inside an                                                                                                                                                                                               |
| `bom`             | `BomCostItem`                                 | `bom_bomcostitem`                                                                              | No                                                       | Yes (`apps/bom/models.py:L507`)                              | **Project B only**                  | Fields=20, Constraints=5, Indexes=4 — Level 4 P/M/F/T (Process / Material / Fastener / Tooling) manufacturing breakdow                                                                                                                                                                                              |
| `bom`             | `BomApprovalLog`                              | `bom_bomapprovallog`                                                                           | No                                                       | Yes (`apps/bom/models.py:L600`)                              | **Project B only**                  | Fields=6, Constraints=0, Indexes=1 — Immutable audit trail of every BOM status transition and review decision.                                                                                                                                                                                                      |
| `communication`   | `Announcement`                                | `communication_announcement`                                                                   | Yes (`apps/communication/models.py:L5`)                  | Yes (`apps/communication/models.py:L4`)                      | **Equivalent (i18n metadata only)** | Fields A=5/B=5                                                                                                                                                                                                                                                                                                      |
| `communication`   | `Notification`                                | `communication_notification`                                                                   | Yes (`apps/communication/models.py:L90`)                 | Yes (`apps/communication/models.py:L25`)                     | **Significantly diverged**          | Fields A=9/B=6; +A: `kind, actor, data`; Δ: `message`                                                                                                                                                                                                                                                               |
| `communication`   | `MediaContact`                                | `communication_mediacontact`                                                                   | Yes (`apps/communication/models.py:L124`)                | Yes (`apps/communication/models.py:L48`)                     | **Equivalent (i18n metadata only)** | Fields A=8/B=8                                                                                                                                                                                                                                                                                                      |
| `communication`   | `NotificationLog`                             | `communication_notificationlog`                                                                | No                                                       | Yes (`apps/communication/models.py:L84`)                     | **Project B only**                  | Fields=11, Constraints=0, Indexes=3 — Audit and deduplication log for every email notification attempt.                                                                                                                                                                                                             |
| `discipline`      | `Report`                                      | `discipline_report`                                                                            | Yes (`apps/discipline/models.py:L51`)                    | No                                                           | **Project A only**                  | Fields=9, Constraints=0, Indexes=0 — A breach reported by a department head to the authority (charter art. 27.3); the                                                                                                                                                                                               |
| `discipline`      | `MemberWarning`                               | `discipline_memberwarning`                                                                     | Yes (`apps/discipline/models.py:L86`)                    | No                                                           | **Project A only**                  | Fields=21, Constraints=0, Indexes=0 — An official warning (charter art. 27.4-27.6): its number in the season, the rule                                                                                                                                                                                              |
| `discipline`      | `Exclusion`                                   | `discipline_exclusion`                                                                         | Yes (`apps/discipline/models.py:L150`)                   | No                                                           | **Project A only**                  | Fields=11, Constraints=1, Indexes=0 — An exclusion from the team: prepared by the third warning or proposed by the Bur                                                                                                                                                                                              |
| `documents`       | `Document`                                    | `documents_document`                                                                           | Yes (`apps/documents/models.py:L68`)                     | Yes (`apps/documents/models.py:L20`)                         | **Significantly diverged**          | Fields A=14/B=9; +A: `description, category, project, season, current_version`; Δ: `type, drive_url`; Constraints A=0/B=0, Indexes A=3/B=2                                                                                                                                                                          |
| `documents`       | `DocumentVersion`                             | `documents_documentversion`                                                                    | Yes (`apps/documents/models.py:L124`)                    | No                                                           | **Project A only**                  | Fields=15, Constraints=2, Indexes=0 — One version of a document: it becomes the document's current version at once (D-                                                                                                                                                                                              |
| `documents`       | `LessonLearned`                               | `documents_lessonlearned`                                                                      | Yes (`apps/documents/models.py:L166`)                    | No                                                           | **Project A only**                  | Fields=13, Constraints=0, Indexes=0 — What a problem taught the team (Team Manager – ERP Requirements §10).                                                                                                                                                                                                         |
| `engagement`      | `Objective`                                   | `engagement_objective`                                                                         | Yes (`apps/engagement/models.py:L22`)                    | No                                                           | **Project A only**                  | Fields=15, Constraints=0, Indexes=0 — A goal of a member for the season (from September 1st), set by their department                                                                                                                                                                                               |
| `engagement`      | `Training`                                    | `engagement_training`                                                                          | Yes (`apps/engagement/models.py:L67`)                    | No                                                           | **Project A only**                  | Fields=10, Constraints=0, Indexes=0 — A training a member wants (or followed): planned by a head, possibly through a "                                                                                                                                                                                              |
| `engagement`      | `VolunteeringActivity`                        | `engagement_volunteeringactivity`                                                              | Yes (`apps/engagement/models.py:L118`)                   | No                                                           | **Project A only**                  | Fields=11, Constraints=0, Indexes=0 — A volunteering task on a date, with its participants (charter art. 21): created                                                                                                                                                                                               |
| `equipment`       | `Equipment`                                   | `equipment_equipment`                                                                          | Yes (`apps/equipment/models.py:L61`)                     | Yes (`apps/equipment/models.py:L22`)                         | **Significantly diverged**          | Fields A=11/B=11; +A: `description, requires_certification, loanable`; +B: `reference, borrowed_by, borrowed_until`; Δ: `category, status`                                                                                                                                                                          |
| `equipment`       | `EquipmentCertification`                      | `equipment_equipmentcertification`                                                             | Yes (`apps/equipment/models.py:L97`)                     | No                                                           | **Project A only**                  | Fields=7, Constraints=1, Indexes=0 — A member allowed to use a machine that needs it (charter, art. 22-23); kept once                                                                                                                                                                                               |
| `equipment`       | `EquipmentReservation`                        | `equipment_equipmentreservation`                                                               | Yes (`apps/equipment/models.py:L134`)                    | Yes (`apps/equipment/models.py:L51`)                         | **Significantly diverged**          | Fields A=9/B=6; +A: `purpose, cancelled_by, cancelled_at`; Δ: `status`                                                                                                                                                                                                                                              |
| `equipment`       | `EquipmentLoan`                               | `equipment_equipmentloan`                                                                      | Yes (`apps/equipment/models.py:L188`)                    | No                                                           | **Project A only**                  | Fields=13, Constraints=1, Indexes=0 — Equipment taken out of the workshop (charter, art. 24): asked, then handed out b                                                                                                                                                                                              |
| `equipment`       | `EquipmentMaintenance`                        | `equipment_equipmentmaintenance`                                                               | Yes (`apps/equipment/models.py:L235`)                    | Yes (`apps/equipment/models.py:L90`)                         | **Equivalent with differences**     | Fields A=6/B=6; Δ: `performed_at`                                                                                                                                                                                                                                                                                   |
| `finance`         | `Budget`                                      | `finance_budget`                                                                               | Yes (`apps/finance/models.py:L32`)                       | Yes (`apps/finance/models.py:L15`)                           | **Equivalent with differences**     | Fields A=6/B=5; +A: `notes`                                                                                                                                                                                                                                                                                         |
| `finance`         | `Expense`                                     | `finance_expense`                                                                              | Yes (`apps/finance/models.py:L56`)                       | Yes (`apps/finance/models.py:L34`)                           | **Significantly diverged**          | Fields A=9/B=8; +A: `description`; Δ: `budget, category, recorded_at`; Constraints A=3/B=1, Indexes A=1/B=1                                                                                                                                                                                                         |
| `finance`         | `Sponsorship`                                 | `finance_sponsorship`                                                                          | Yes (`apps/finance/models.py:L101`)                      | Yes (`apps/finance/models.py:L62`)                           | **Equivalent with differences**     | Fields A=11/B=9; +A: `notes, confirmed_at`                                                                                                                                                                                                                                                                          |
| `finance`         | `BudgetBlock`                                 | `finance_budgetblock`                                                                          | No                                                       | Yes (`apps/finance/models.py:L120`)                          | **Project B only**                  | Fields=14, Constraints=1, Indexes=0 — Top-level budget block (e.g. Formula Student IC+EV vs MATE ROV Pioneer). Holds c                                                                                                                                                                                              |
| `finance`         | `BudgetItem`                                  | `finance_budgetitem`                                                                           | No                                                       | Yes (`apps/finance/models.py:L174`)                          | **Project B only**                  | Fields=21, Constraints=5, Indexes=6 — Single detailed budget / procurement-planning line item (in Algerian Dinars, DA)                                                                                                                                                                                              |
| `inventory`       | `StockItem`                                   | `inventory_stockitem`                                                                          | Yes (`apps/inventory/models.py:L12`)                     | Yes (`apps/inventory/models.py:L10`)                         | **Equivalent with differences**     | Fields A=5/B=6; +B: `unit`; Constraints A=3/B=2, Indexes A=1/B=1                                                                                                                                                                                                                                                    |
| `inventory`       | `StockMovement`                               | `inventory_stockmovement`                                                                      | Yes (`apps/inventory/models.py:L46`)                     | Yes (`apps/inventory/models.py:L41`)                         | **Significantly diverged**          | Fields A=10/B=9; +A: `handed_to, created_at`; +B: `deliverable`; Δ: `moved_at`; Constraints A=1/B=1, Indexes A=1/B=2                                                                                                                                                                                                |
| `meetings`        | `Meeting`                                     | `meetings_meeting`                                                                             | Yes (`apps/meetings/models.py:L31`)                      | No                                                           | **Project A only**                  | Fields=21, Constraints=1, Indexes=1 — A session: who is invited (a unit and the units below it, or the whole team), wh                                                                                                                                                                                              |
| `meetings`        | `Attendance`                                  | `meetings_attendance`                                                                          | Yes (`apps/meetings/models.py:L121`)                     | No                                                           | **Project A only**                  | Fields=13, Constraints=1, Indexes=0 — One invited person at one session: their check-in, the organiser's mark, and the                                                                                                                                                                                              |
| `meetings`        | `MeetingDecision`                             | `meetings_meetingdecision`                                                                     | Yes (`apps/meetings/models.py:L162`)                     | No                                                           | **Project A only**                  | Fields=4, Constraints=0, Indexes=0                                                                                                                                                                                                                                                                                  |
| `meetings`        | `MeetingAction`                               | `meetings_meetingaction`                                                                       | Yes (`apps/meetings/models.py:L180`)                     | No                                                           | **Project A only**                  | Fields=9, Constraints=0, Indexes=0 — Something to do after a session, by someone, by a date; it may become a task of                                                                                                                                                                                                |
| `members`         | `LoginOTP`                                    | `members_loginotp`                                                                             | Yes (`apps/members/models.py:L17`)                       | Yes (`apps/members/models.py:L14`)                           | **Equivalent (i18n metadata only)** | Fields A=7/B=7                                                                                                                                                                                                                                                                                                      |
| `members`         | `Member`                                      | `members_member`                                                                               | Yes (`apps/members/models.py:L167`)                      | Yes (`apps/members/models.py:L153`)                          | **Significantly diverged**          | Fields A=18/B=15; +A: `skill, study_level, study_field, race_number, language, muted_email_topics`; +B: `number, academic_year, skills`; Constraints A=2/B=0, Indexes A=1/B=1                                                                                                                                       |
| `members`         | `AlumniProfile`                               | `members_alumniprofile`                                                                        | Yes (`apps/members/models.py:L224`)                      | Yes (`apps/members/models.py:L189`)                          | **Equivalent (i18n metadata only)** | Fields A=8/B=8                                                                                                                                                                                                                                                                                                      |
| `members`         | `Role`                                        | `members_role`                                                                                 | Yes (`apps/members/models.py:L246`)                      | Yes (`apps/members/models.py:L207`)                          | **Significantly diverged**          | Fields A=7/B=12; +B: `project, permission_group, default_scope_level, grants_executive_bureau, is_system_seeded`; Δ: `scope`; Constraints A=1/B=2, Indexes A=0/B=2                                                                                                                                                  |
| `members`         | `OrgUnit`                                     | `members_orgunit`                                                                              | Yes (`apps/members/models.py:L266`)                      | Yes (`apps/members/models.py:L263`)                          | **Significantly diverged**          | Fields A=9/B=12; +B: `is_system_seeded, short_name, head_member`; Δ: `type`; Constraints A=1/B=3, Indexes A=1/B=1                                                                                                                                                                                                   |
| `members`         | `Membership`                                  | `members_membership`                                                                           | Yes (`apps/members/models.py:L305`)                      | Yes (`apps/members/models.py:L356`)                          | **Equivalent with differences**     | Fields A=10/B=9; +A: `charter_exception`; Constraints A=4/B=3, Indexes A=1/B=1                                                                                                                                                                                                                                      |
| `projects`        | `Project`                                     | `projects_project`                                                                             | Yes (`apps/projects/models.py:L20`)                      | Yes (`apps/projects/models.py:L30`)                          | **Significantly diverged**          | Fields A=14/B=15; +A: `key, departments`; +B: `project_kind, parent_project, progress`; Δ: `category, season`; Constraints A=2/B=2, Indexes A=2/B=5                                                                                                                                                                 |
| `projects`        | `ProjectMember`                               | `projects_projectmember`                                                                       | Yes (`apps/projects/models.py:L72`)                      | Yes (`apps/projects/models.py:L132`)                         | **Significantly diverged**          | Fields A=7/B=13; +B: `role_ref, scope_type, org_unit, is_project_manager, assigned_by, updated_at`; Constraints A=2/B=5, Indexes A=0/B=2                                                                                                                                                                            |
| `projects`        | `ProjectWizardDraft`                          | `projects_projectwizarddraft`                                                                  | No                                                       | Yes (`apps/projects/models.py:L228`)                         | **Project B only**                  | Fields=13, Constraints=0, Indexes=2 — Resumable JSONB staging draft for the dual-path Project Creation Wizard (Workflo                                                                                                                                                                                              |
| `purchasing`      | `Supplier`                                    | `purchasing_supplier`                                                                          | Yes (`apps/purchasing/models.py:L90`)                    | Yes (`apps/purchasing/models.py:L48`)                        | **Equivalent with differences**     | Fields A=16/B=18; +B: `partner_since, categories`                                                                                                                                                                                                                                                                   |
| `purchasing`      | `Part`                                        | `purchasing_part`                                                                              | Yes (`apps/purchasing/models.py:L135`)                   | Yes (`apps/purchasing/models.py:L91`)                        | **Equivalent (i18n metadata only)** | Fields A=11/B=11                                                                                                                                                                                                                                                                                                    |
| `purchasing`      | `PurchaseRequest`                             | `purchasing_purchaserequest`                                                                   | Yes (`apps/purchasing/models.py:L172`)                   | Yes (`apps/purchasing/models.py:L126`)                       | **Significantly diverged**          | Fields A=12/B=11; +A: `org_unit, subsystem, suggested_supplier`; +B: `bom_line, bom_cost_item`; Δ: `status`; Constraints A=1/B=2, Indexes A=1/B=3                                                                                                                                                                   |
| `purchasing`      | `PurchaseRequestEvent`                        | `purchasing_purchaserequestevent`                                                              | Yes (`apps/purchasing/models.py:L220`)                   | No                                                           | **Project A only**                  | Fields=7, Constraints=0, Indexes=0 — One step in the life of a purchase request: who did what, when, and why (the rea                                                                                                                                                                                               |
| `purchasing`      | `ShippingAddress`                             | `purchasing_shippingaddress`                                                                   | Yes (`apps/purchasing/models.py:L247`)                   | Yes (`apps/purchasing/models.py:L172`)                       | **Equivalent (i18n metadata only)** | Fields A=4/B=4                                                                                                                                                                                                                                                                                                      |
| `purchasing`      | `OrderBatch`                                  | `purchasing_orderbatch`                                                                        | Yes (`apps/purchasing/models.py:L264`)                   | No                                                           | **Project A only**                  | Fields=3, Constraints=0, Indexes=0 — Several requests ordered together from one supplier, as one order on its side (d                                                                                                                                                                                               |
| `purchasing`      | `PurchaseOrder`                               | `purchasing_purchaseorder`                                                                     | Yes (`apps/purchasing/models.py:L285`)                   | Yes (`apps/purchasing/models.py:L185`)                       | **Significantly diverged**          | Fields A=18/B=13; +A: `batch, quantity_received, currency, exchange_rate, total_price_dzd`; Δ: `status`; Constraints A=10/B=6, Indexes A=1/B=1                                                                                                                                                                      |
| `purchasing`      | `Invoice`                                     | `purchasing_invoice`                                                                           | Yes (`apps/purchasing/models.py:L391`)                   | Yes (`apps/purchasing/models.py:L244`)                       | **Equivalent (i18n metadata only)** | Fields A=5/B=5                                                                                                                                                                                                                                                                                                      |
| `purchasing`      | `InvoiceLineItem`                             | `purchasing_invoicelineitem`                                                                   | Yes (`apps/purchasing/models.py:L413`)                   | Yes (`apps/purchasing/models.py:L262`)                       | **Equivalent (i18n metadata only)** | Fields A=5/B=5                                                                                                                                                                                                                                                                                                      |
| `ranking`         | `ContributionPoint`                           | `ranking_contributionpoint`                                                                    | Yes (`apps/ranking/models.py:L22`)                       | No                                                           | **Project A only**                  | Fields=10, Constraints=1, Indexes=0 — Help, problem solving, knowledge sharing or an initiative beyond one's own tasks                                                                                                                                                                                              |
| `ranking`         | `MonthlyAssessment`                           | `ranking_monthlyassessment`                                                                    | Yes (`apps/ranking/models.py:L60`)                       | No                                                           | **Project A only**                  | Fields=15, Constraints=1, Indexes=0 — The department head's marks of a member for a month. A mark left empty with a re                                                                                                                                                                                              |
| `ranking`         | `RankingPublication`                          | `ranking_rankingpublication`                                                                   | Yes (`apps/ranking/models.py:L113`)                      | No                                                           | **Project A only**                  | Fields=3, Constraints=0, Indexes=0 — A month published by the Team Manager: the scores of that day are kept (MonthlyS                                                                                                                                                                                               |
| `ranking`         | `MonthlyScore`                                | `ranking_monthlyscore`                                                                         | Yes (`apps/ranking/models.py:L139`)                      | No                                                           | **Project A only**                  | Fields=14, Constraints=1, Indexes=0 — A member's score in a published month: its parts (out of 100, None when not calc                                                                                                                                                                                              |
| `reporting`       | `SavedReport`                                 | `reporting_savedreport`                                                                        | Yes (`apps/reporting/models.py:L5`)                      | Yes (`apps/reporting/models.py:L4`)                          | **Equivalent (i18n metadata only)** | Fields A=4/B=4                                                                                                                                                                                                                                                                                                      |
| `subsystems`      | `Subsystem`                                   | `subsystems_subsystem`                                                                         | Yes (`apps/subsystems/models.py:L22`)                    | Yes (`apps/subsystems/models.py:L27`)                        | **Equivalent with differences**     | Fields A=8/B=9; +B: `description`; Constraints A=1/B=1, Indexes A=0/B=1                                                                                                                                                                                                                                             |
| `subsystems`      | `LifecycleStep`                               | `subsystems_lifecyclestep`                                                                     | Yes (`apps/subsystems/models.py:L80`)                    | Yes (`apps/subsystems/models.py:L104`)                       | **Significantly diverged**          | Fields A=6/B=6; +A: `applies_to_ic, applies_to_ev, requires_validation`; +B: `project, is_validation_step, is_system_seeded`; Δ: `step_order`; Constraints A=0/B=2, Indexes A=0/B=1                                                                                                                                 |
| `subsystems`      | `SubsystemStepProgress`                       | `subsystems_subsystemstepprogress`                                                             | Yes (`apps/subsystems/models.py:L104`)                   | Yes (`apps/subsystems/models.py:L149`)                       | **Equivalent with differences**     | Fields A=7/B=10; +B: `step_order, is_validation_step_override, updated_at`; Constraints A=1/B=2, Indexes A=0/B=2                                                                                                                                                                                                    |
| `subsystems`      | `MemberSubsystem`                             | `subsystems_membersubsystem`                                                                   | Yes (`apps/subsystems/models.py:L133`)                   | Yes (`apps/subsystems/models.py:L201`)                       | **Equivalent with differences**     | Fields A=7/B=7; Constraints A=2/B=3, Indexes A=0/B=1                                                                                                                                                                                                                                                                |
| `subsystems`      | `SubsystemStatusHistory`                      | `subsystems_subsystemstatushistory`                                                            | No                                                       | Yes (`apps/subsystems/models.py:L62`)                        | **Project B only**                  | Fields=8, Constraints=0, Indexes=1 — Immutable audit log of every Subsystem status transition (manual, WO auto-activa                                                                                                                                                                                               |
| `task_management` | `Blocker`                                     | A: `task_management_blocker` / B: `blocker`                                                    | Yes (`apps/task_management/models/blockers.py:L16`)      | Yes (`apps/task_management/models/blocker.py:L37`)           | **Significantly diverged**          | Fields A=19/B=16; +A: `previous, impact, responsible_unit, resolver`; +B: `created_at`; Δ: `deliverable, work_order, milestone, dependency_link, origin, required_action` (+4); Constraints A=2/B=5, Indexes A=0/B=4                                                                                                |
| `task_management` | `BlockerInvolvement`                          | A: `task_management_blockerinvolvement` / B: `blocker_involvement`                             | Yes (`apps/task_management/models/blockers.py:L70`)      | Yes (`apps/task_management/models/blocker.py:L141`)          | **Significantly diverged**          | Fields A=5/B=5; Δ: `blocker, member, involvement_role, note`; Constraints A=1/B=2, Indexes A=0/B=1                                                                                                                                                                                                                  |
| `task_management` | `BlockerValidation`                           | A: `task_management_blockervalidation` / B: `blocker_validation`                               | Yes (`apps/task_management/models/blockers.py:L85`)      | Yes (`apps/task_management/models/blocker.py:L202`)          | **Significantly diverged**          | Fields A=5/B=7; +B: `relief_approved, relief_days`; Δ: `validated_by, impact_note`; Constraints A=0/B=1, Indexes A=0/B=0                                                                                                                                                                                            |
| `task_management` | `ActivityLog`                                 | A: `task_management_activitylog` / B: `activity_log`                                           | Yes (`apps/task_management/models/blockers.py:L100`)     | Yes (`apps/task_management/models/activity_log.py:L43`)      | **Significantly diverged**          | Fields A=10/B=8; +A: `deliverable, work_order`; Δ: `entity_type, action, actor, old_value, new_value, reason`; Constraints A=0/B=2, Indexes A=3/B=4                                                                                                                                                                 |
| `task_management` | `Deliverable`                                 | A: `task_management_deliverable` / B: `deliverable`                                            | Yes (`apps/task_management/models/deliverables.py:L18`)  | Yes (`apps/task_management/models/deliverable.py:L34`)       | **Significantly diverged**          | Fields A=24/B=24; +A: `progress_updated_at, relief_days`; +B: `subsystem, lifecycle_step`; Δ: `work_order, description, acceptance_criteria, weight, status, dep_state` (+6); Constraints A=7/B=7, Indexes A=4/B=7                                                                                                  |
| `task_management` | `DeliverableProgressLog`                      | A: `task_management_deliverableprogresslog` / B: `deliverable_progress_log`                    | Yes (`apps/task_management/models/deliverables.py:L109`) | Yes (`apps/task_management/models/deliverable.py:L185`)      | **Significantly diverged**          | Fields A=5/B=5; Δ: `deliverable, progress_pct, note, recorded_by`; Constraints A=1/B=1, Indexes A=0/B=2                                                                                                                                                                                                             |
| `task_management` | `DeliverableWeightSnapshot`                   | A: `task_management_deliverableweightsnapshot` / B: `deliverable_weight_snapshot`              | Yes (`apps/task_management/models/deliverables.py:L123`) | Yes (`apps/task_management/models/deliverable.py:L219`)      | **Significantly diverged**          | Fields A=7/B=6; +A: `budget_tier`; Δ: `work_order, snapshotted_by`; Constraints A=1/B=2, Indexes A=0/B=1                                                                                                                                                                                                            |
| `task_management` | `DeliverableProposal`                         | A: `task_management_deliverableproposal` / B: `deliverable_proposal`                           | Yes (`apps/task_management/models/deliverables.py:L140`) | Yes (`apps/task_management/models/deliverable.py:L257`)      | **Significantly diverged**          | Fields A=12/B=13; +B: `proposed_weight`; Δ: `deliverable, proposed_by, status, proposed_title, proposed_desc, proposed_criteria` (+3); Constraints A=0/B=2, Indexes A=0/B=2                                                                                                                                         |
| `task_management` | `Milestone`                                   | A: `task_management_milestone` / B: `milestone`                                                | Yes (`apps/task_management/models/deliverables.py:L162`) | Yes (`apps/task_management/models/milestone.py:L8`)          | **Significantly diverged**          | Fields A=13/B=13; Δ: `deliverable, description, completed_by, cancelled_by, created_by`; Constraints A=1/B=2, Indexes A=0/B=3                                                                                                                                                                                       |
| `task_management` | `MilestoneHistory`                            | A: `task_management_milestonehistory` / B: `milestone_history`                                 | Yes (`apps/task_management/models/deliverables.py:L196`) | Yes (`apps/task_management/models/milestone.py:L76`)         | **Significantly diverged**          | Fields A=7/B=7; Δ: `milestone, old_value, new_value, changed_by, note`; Constraints A=0/B=0, Indexes A=0/B=2                                                                                                                                                                                                        |
| `task_management` | `Assignment`                                  | A: `task_management_assignment` / B: `assignment`                                              | Yes (`apps/task_management/models/deliverables.py:L211`) | Yes (`apps/task_management/models/assignment.py:L13`)        | **Significantly diverged**          | Fields A=8/B=8; Δ: `deliverable, member, assigned_by`; Constraints A=1/B=2, Indexes A=1/B=3                                                                                                                                                                                                                         |
| `task_management` | `AssignmentHistory`                           | A: `task_management_assignmenthistory` / B: `assignment_history`                               | Yes (`apps/task_management/models/deliverables.py:L232`) | Yes (`apps/task_management/models/assignment.py:L63`)        | **Significantly diverged**          | Fields A=8/B=8; Δ: `deliverable, member, previous_role, new_role, changed_by, reason`; Constraints A=1/B=3, Indexes A=0/B=2                                                                                                                                                                                         |
| `task_management` | `DependencyLink`                              | A: `task_management_dependencylink` / B: `dependency_link`                                     | Yes (`apps/task_management/models/dependencies.py:L14`)  | Yes (`apps/task_management/models/dependency.py:L38`)        | **Significantly diverged**          | Fields A=20/B=15; +A: `released_at, reason, cancelled_by, cancelled_at, cancel_reason`; Δ: `prerequisite, dependent, link_type, release_condition, release_milestone, link_status` (+4); Constraints A=4/B=7, Indexes A=0/B=4                                                                                       |
| `task_management` | `DependencyProposal`                          | A: `task_management_dependencyproposal` / B: `dependency_proposal`                             | Yes (`apps/task_management/models/dependencies.py:L76`)  | Yes (`apps/task_management/models/dependency.py:L164`)       | **Significantly diverged**          | Fields A=13/B=14; +B: `action`; Δ: `proposed_prerequisite, proposed_dependent, proposed_link_type, proposed_release_condition, proposed_milestone, justification` (+4); Constraints A=1/B=5, Indexes A=0/B=2                                                                                                        |
| `task_management` | `ManualDependencyReleaseAudit`                | A: `task_management_manualdependencyreleaseaudit` / B: `manual_dependency_release_audit`       | Yes (`apps/task_management/models/dependencies.py:L111`) | Yes (`apps/task_management/models/dependency.py:L371`)       | **Significantly diverged**          | Fields A=5/B=5; Δ: `dependency_link, released_by, unmet_condition`; Constraints A=0/B=1, Indexes A=0/B=1                                                                                                                                                                                                            |
| `task_management` | `ReliefInterval` ↔ `DependencyReliefInterval` | A: `task_management_reliefinterval` / B: `dependency_relief_interval`                          | Yes (`apps/task_management/models/dependencies.py:L124`) | Yes (`apps/task_management/models/dependency.py:L263`)       | **Renamed equivalent (diverged)**   | Fields A=18/B=15; +A: `blocker, team_ready, directly_prevented, status, claimed_by, claimed_at` (+4); +B: `approved_relief_days, approved_period, validated_by, validated_at, approved_by, approved_at` (+1); Δ: `deliverable, dependency_link, approved_start, approved_end`; Constraints A=3/B=3, Indexes A=0/B=2 |
| `task_management` | `Season`                                      | A: `task_management_season` / B: `season`                                                      | Yes (`apps/task_management/models/hierarchy.py:L13`)     | Yes (`apps/task_management/models/season.py:L8`)             | **Significantly diverged**          | Fields A=7/B=7; Δ: `year`; Constraints A=2/B=2, Indexes A=0/B=1                                                                                                                                                                                                                                                     |
| `task_management` | `ProjectDepartment`                           | A: `task_management_projectdepartment` / B: `project_department`                               | Yes (`apps/task_management/models/hierarchy.py:L36`)     | Yes (`apps/task_management/models/project_department.py:L9`) | **Significantly diverged**          | Fields A=3/B=3; Δ: `project, org_unit`; Constraints A=1/B=1, Indexes A=0/B=2                                                                                                                                                                                                                                        |
| `task_management` | `WorkOrder`                                   | A: `task_management_workorder` / B: `work_order`                                               | Yes (`apps/task_management/models/hierarchy.py:L56`)     | Yes (`apps/task_management/models/work_order.py:L25`)        | **Significantly diverged**          | Fields A=23/B=21; +A: `justification, estimated_effort_units, proposal_original`; +B: `subsystem`; Δ: `season, department, project, description, objectives, budget_tier` (+8); Constraints A=4/B=4, Indexes A=3/B=6                                                                                                |
| `task_management` | `WorkOrderStatusHistory`                      | A: `task_management_workorderstatushistory` / B: `work_order_status_history`                   | Yes (`apps/task_management/models/hierarchy.py:L146`)    | Yes (`apps/task_management/models/work_order.py:L157`)       | **Significantly diverged**          | Fields A=6/B=6; Δ: `work_order, from_status, changed_by, reason`; Constraints A=0/B=2, Indexes A=0/B=2                                                                                                                                                                                                              |
| `task_management` | `FormulaVersion`                              | A: `ranking_table('formula_version')` / B: `ranking"."formula_version`                         | Yes (`apps/task_management/models/ranking.py:L24`)       | Yes (`apps/task_management/models/ranking.py:L11`)           | **Significantly diverged**          | Fields A=5/B=21; +B: `penalty_minor, penalty_moderate, penalty_major, penalty_critical, escalation_base, revision_cap` (+10); Δ: `description, created_by`                                                                                                                                                          |
| `task_management` | `WoBudgetRubric`                              | A: `ranking_table('wo_budget_rubric')` / B: `ranking"."wo_budget_rubric`                       | Yes (`apps/task_management/models/ranking.py:L64`)       | Yes (`apps/task_management/models/ranking.py:L63`)           | **Significantly diverged**          | Fields A=9/B=8; +A: `suggested_tier`; Δ: `effort_rating, complexity_rating, uncertainty_rating, responsibility_rating, entered_by, entered_at`; Constraints A=1/B=4, Indexes A=0/B=1                                                                                                                                |
| `task_management` | `QualityInput`                                | A: `ranking_table('quality_input')` / B: `ranking"."quality_input`                             | Yes (`apps/task_management/models/ranking.py:L102`)      | Yes (`apps/task_management/models/ranking.py:L110`)          | **Significantly diverged**          | Fields A=7/B=6; +A: `note`; Δ: `raw_quality, entered_by, last_modified_at, data_status`; Constraints A=2/B=2, Indexes A=0/B=2                                                                                                                                                                                       |
| `task_management` | `TimeInput`                                   | A: `ranking_table('time_input')` / B: `ranking"."time_input`                                   | Yes (`apps/task_management/models/ranking.py:L130`)      | Yes (`apps/task_management/models/ranking.py:L155`)          | **Significantly diverged**          | Fields A=10/B=11; +B: `snapshot`; Δ: `total_relief_days, formula_version, calculated_at`                                                                                                                                                                                                                            |
| `task_management` | `CalculationRun`                              | A: `ranking_table('calculation_run')` / B: `ranking"."calculation_run`                         | Yes (`apps/task_management/models/ranking.py:L158`)      | Yes (`apps/task_management/models/ranking.py:L189`)          | **Significantly diverged**          | Fields A=14/B=11; +A: `issues, is_published, published_at, published_by`; +B: `error_detail`; Δ: `season, formula_version, triggered_by, status, records_processed, warnings_count` (+2); Constraints A=1/B=1, Indexes A=0/B=2                                                                                      |
| `task_management` | `ScoreSnapshot`                               | A: `ranking_table('score_snapshot')` / B: `ranking"."score_snapshot`                           | Yes (`apps/task_management/models/ranking.py:L183`)      | Yes (`apps/task_management/models/ranking.py:L231`)          | **Significantly diverged**          | Fields A=23/B=18; +A: `department, revision_rounds, delay_ratio, effective_deadline, first_submission_at`; Δ: `deliverable, member, formula_version, calculation_run, budget_tier, member_count` (+3); Constraints A=1/B=1, Indexes A=0/B=4                                                                         |
| `task_management` | `RankingAuditLog`                             | A: `ranking_table('ranking_audit_log')` / B: `ranking"."ranking_audit_log`                     | Yes (`apps/task_management/models/ranking.py:L225`)      | Yes (`apps/task_management/models/ranking.py:L301`)          | **Significantly diverged**          | Fields A=8/B=8; Δ: `actor, old_value, new_value, reason`; Constraints A=0/B=0, Indexes A=0/B=3                                                                                                                                                                                                                      |
| `task_management` | `Submission`                                  | A: `task_management_submission` / B: `submission`                                              | Yes (`apps/task_management/models/reviews.py:L15`)       | Yes (`apps/task_management/models/submission.py:L24`)        | **Significantly diverged**          | Fields A=6/B=6; Δ: `deliverable, submission_number, submitted_by, submission_note`; Constraints A=2/B=2, Indexes A=0/B=2                                                                                                                                                                                            |
| `task_management` | `SubmissionEvidence`                          | A: `task_management_submissionevidence` / B: `submission_evidence`                             | Yes (`apps/task_management/models/reviews.py:L36`)       | Yes (`apps/task_management/models/submission.py:L65`)        | **Significantly diverged**          | Fields A=6/B=6; Δ: `submission, label, link_type, uploaded_by`; Constraints A=0/B=1, Indexes A=0/B=1                                                                                                                                                                                                                |
| `task_management` | `Review`                                      | A: `task_management_review` / B: `review`                                                      | Yes (`apps/task_management/models/reviews.py:L50`)       | Yes (`apps/task_management/models/submission.py:L101`)       | **Significantly diverged**          | Fields A=5/B=5; Δ: `submission, reviewer, decision, review_note`; Constraints A=1/B=2, Indexes A=0/B=2                                                                                                                                                                                                              |
| `task_management` | `ReviewRevisionRequest`                       | A: `task_management_reviewrevisionrequest` / B: `review_revision_request`                      | Yes (`apps/task_management/models/reviews.py:L66`)       | Yes (`apps/task_management/models/submission.py:L134`)       | **Significantly diverged**          | Fields A=6/B=6; Δ: `review, attribution_reason`; Constraints A=2/B=3, Indexes A=0/B=1                                                                                                                                                                                                                               |
| `task_management` | `FirstCompleteSubmissionSnapshot`             | A: `task_management_firstcompletesubmissionsnapshot` / B: `first_complete_submission_snapshot` | Yes (`apps/task_management/models/reviews.py:L87`)       | Yes (`apps/task_management/models/submission.py:L168`)       | **Significantly diverged**          | Fields A=5/B=5; Δ: `deliverable, submission, member_count`                                                                                                                                                                                                                                                          |
| `task_management` | `FcssMember`                                  | A: `task_management_fcssmember` / B: `fcss_member`                                             | Yes (`apps/task_management/models/reviews.py:L101`)      | Yes (`apps/task_management/models/submission.py:L187`)       | **Significantly diverged**          | Fields A=2/B=2; Δ: `snapshot, member`; Constraints A=1/B=1, Indexes A=0/B=1                                                                                                                                                                                                                                         |
| `task_management` | `BlockerResolution`                           | `blocker_resolution`                                                                           | No                                                       | Yes (`apps/task_management/models/blocker.py:L175`)          | **Project B only**                  | Fields=5, Constraints=0, Indexes=0                                                                                                                                                                                                                                                                                  |
| `task_management` | `DependencyMilestoneRelease`                  | `dependency_milestone_release`                                                                 | No                                                       | Yes (`apps/task_management/models/dependency.py:L346`)       | **Project B only**                  | Fields=4, Constraints=0, Indexes=0                                                                                                                                                                                                                                                                                  |
| `tasks`           | `Task`                                        | `tasks_task`                                                                                   | Yes (`apps/tasks/models.py:L49`)                         | Yes (`apps/tasks/models.py:L25`)                             | **Significantly diverged**          | Fields A=29/B=12; +A: `department, number, progress, current_phase, next_step, points` (+11); Δ: `status`; Constraints A=5/B=0, Indexes A=2/B=2                                                                                                                                                                     |
| `tasks`           | `TaskAssignee`                                | `tasks_taskassignee`                                                                           | Yes (`apps/tasks/models.py:L162`)                        | Yes (`apps/tasks/models.py:L73`)                             | **Equivalent (i18n metadata only)** | Fields A=4/B=4                                                                                                                                                                                                                                                                                                      |
| `tasks`           | `TaskComment`                                 | `tasks_taskcomment`                                                                            | Yes (`apps/tasks/models.py:L186`)                        | Yes (`apps/tasks/models.py:L95`)                             | **Equivalent (i18n metadata only)** | Fields A=4/B=4                                                                                                                                                                                                                                                                                                      |
| `tasks`           | `TaskLink`                                    | `tasks_tasklink`                                                                               | Yes (`apps/tasks/models.py:L203`)                        | Yes (`apps/tasks/models.py:L110`)                            | **Equivalent (i18n metadata only)** | Fields A=6/B=6                                                                                                                                                                                                                                                                                                      |
| `tasks`           | `Blocker`                                     | `tasks_blocker`                                                                                | Yes (`apps/tasks/models.py:L258`)                        | No                                                           | **Project A only**                  | Fields=18, Constraints=0, Indexes=1                                                                                                                                                                                                                                                                                 |
| `tasks`           | `TaskEvent`                                   | `tasks_taskevent`                                                                              | Yes (`apps/tasks/models.py:L322`)                        | No                                                           | **Project A only**                  | Fields=5, Constraints=0, Indexes=1                                                                                                                                                                                                                                                                                  |
| `telemetry`       | `CompetitionEdition`                          | `telemetry_competitionedition`                                                                 | Yes (`apps/telemetry/models.py:L6`)                      | Yes (`apps/telemetry/models.py:L4`)                          | **Identical**                       | Fields A=4/B=4                                                                                                                                                                                                                                                                                                      |
| `telemetry`       | `TelemetrySession`                            | `telemetry_telemetrysession`                                                                   | Yes (`apps/telemetry/models.py:L23`)                     | Yes (`apps/telemetry/models.py:L19`)                         | **Equivalent (i18n metadata only)** | Fields A=6/B=6                                                                                                                                                                                                                                                                                                      |
| `telemetry`       | `TelemetryDataPoint`                          | `telemetry_telemetrydatapoint`                                                                 | Yes (`apps/telemetry/models.py:L49`)                     | Yes (`apps/telemetry/models.py:L43`)                         | **Equivalent (i18n metadata only)** | Fields A=6/B=6                                                                                                                                                                                                                                                                                                      |

## 3. Exclusive Models Breakdown

### Models Exclusive to Project B (15 tables)

1. **`bom` (8 models):** `BomTemplate`, `BomRateCatalogItem`, `BomDocument`, `BomSection`, `BomAssembly`, `BomLine`, `BomCostItem`, `BomApprovalLog`
2. **`task_management` (2 models):** `BlockerResolution`, `DependencyMilestoneRelease` _(plus `DependencyReliefInterval` which maps to A's `ReliefInterval`)_
3. **`finance` (2 models):** `BudgetBlock`, `BudgetItem`
4. **`projects` (1 model):** `ProjectWizardDraft`
5. **`subsystems` (1 model):** `SubsystemStatusHistory`
6. **`communication` (1 model):** `NotificationLog`

### Models Exclusive to Project A (26 tables)

1. **`assistant` (4 models):** `AssistantSource`, `SourcePassage`, `Conversation`, `AssistantMessage`
2. **`meetings` (4 models):** `Meeting`, `Attendance`, `MeetingDecision`, `MeetingAction`
3. **`ranking` (4 models):** `ContributionPoint`, `MonthlyAssessment`, `RankingPublication`, `MonthlyScore`
4. **`discipline` (3 models):** `Report`, `MemberWarning`, `Exclusion`
5. **`engagement` (3 models):** `Objective`, `Training`, `VolunteeringActivity`
6. **`documents` (2 models):** `DocumentVersion`, `LessonLearned`
7. **`equipment` (2 models):** `EquipmentCertification`, `EquipmentLoan`
8. **`purchasing` (2 models):** `PurchaseRequestEvent`, `OrderBatch`
9. **`tasks` (2 models):** `Blocker`, `TaskEvent`
