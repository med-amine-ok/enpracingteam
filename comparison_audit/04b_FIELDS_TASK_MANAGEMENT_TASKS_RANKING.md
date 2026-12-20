# 04B — Field-Level Database Comparison: Task Management, Tasks & Ranking

> **Apps covered:** `task_management`, `tasks`, `ranking`.
> **Convention:** Every explicit field on every model is listed with all applicable attributes (`type`, `null`, `blank`, `default`, `unique`, `PK`, `choices`, `max_length`, `precision`, `target`, `on_delete`, `related_name`, `index`, `help_text`, `validators`, `db_column`, `upload_to`, `editable`, `GENERATED`, `verbose_name`). Implicit `id` (`BigAutoField`, PK) is noted whenever no custom `primary_key=True` field is declared. On `members.Member`, inherited fields from `AbstractBaseUser` (`password`, `last_login`) and `PermissionsMixin` (`is_superuser`, `groups`, `user_permissions`) are also documented.

## App: `task_management`

### task_management.`Blocker`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/blockers.py:L16-L67` | DB Table: `task_management_blocker` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/task_management/models/blocker.py:L37-L138` | DB Table: `blocker` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `deliverable` | **`ForeignKey`** (L20); target=`Deliverable`; on_delete=`SET_NULL`; related_name=`'blockers'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L38); target=`'task_management.Deliverable'`; on_delete=`SET_NULL`; related_name=`'blockers'`; null=`True`, blank=`True`, default=`None`; index=Meta index (1) | `target`: A=deliverable vs B=task_management.deliverable; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `work_order` | **`ForeignKey`** (L23); target=`WorkOrder`; on_delete=`SET_NULL`; related_name=`'blockers'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L46); target=`'task_management.WorkOrder'`; on_delete=`SET_NULL`; related_name=`'blockers'`; null=`True`, blank=`True`, default=`None`; index=Meta index (1) | `target`: A=workorder vs B=task_management.workorder; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `milestone` | **`ForeignKey`** (L24); target=`Milestone`; on_delete=`SET_NULL`; related_name=`'blockers'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L54); target=`'task_management.Milestone'`; on_delete=`SET_NULL`; related_name=`'blockers'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | `target`: A=milestone vs B=task_management.milestone | Relationship / ORM reverse accessor / deletion impact |
| `dependency_link` | **`ForeignKey`** (L25); target=`DependencyLink`; on_delete=`SET_NULL`; related_name=`'blockers'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L61); target=`'task_management.DependencyLink'`; on_delete=`SET_NULL`; related_name=`'blockers'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | `target`: A=dependencylink vs B=task_management.dependencylink | Relationship / ORM reverse accessor / deletion impact |
| `previous` | **`ForeignKey`** (L28); target=`'self'`; on_delete=`SET_NULL`; related_name=`'recurrences'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('earlier blocker') | *(missing)* | Project A only | Field absent from Project B schema |
| `origin` | **`CharField`** (L32); max_length=`12`; null=`False`, blank=`False`, default=`BlockerOrigin.OTHER`; choices=[`technical` (TECHNICAL), `resource` (RESOURCE), `external` (EXTERNAL), `dependency` (DEPENDENCY), `decision` (DECISION), `other` (OTHER)] | **`CharField`** (L68); max_length=`15`; null=`False`, blank=`False`, default=`BlockerOrigin.OTHER`; choices=[`technical` (TECHNICAL), `resource` (RESOURCE), `external` (EXTERNAL), `dependency` (DEPENDENCY), `decision` (DECISION), `other` (OTHER)] | `max_length`: A=12 vs B=15 | Storage size / precision difference |
| `severity` | **`CharField`** (L33); max_length=`10`; null=`False`, blank=`False`, default=`None`; choices=[`low` (LOW), `medium` (MEDIUM), `high` (HIGH), `critical` (CRITICAL)] | **`CharField`** (L71); max_length=`10`; null=`False`, blank=`False`, default=`None`; choices=[`low` (LOW), `medium` (MEDIUM), `high` (HIGH), `critical` (CRITICAL)]; index=Meta index (1) | Identical | None |
| `impact` | **`CharField`** (L34); max_length=`10`; null=`False`, blank=`False`, default=`BlockerImpact.PARTIAL`; choices=[`none` (NONE), `partial` (PARTIAL), `full` (FULL)] | *(missing)* | Project A only | Field absent from Project B schema |
| `description` | **`TextField`** (L35); null=`False`, blank=`False`, default=`None` | **`TextField`** (L72); null=`False`, blank=`False`, default=`None` | Identical | None |
| `required_action` | **`TextField`** (L36); null=`False`, blank=`True`, default=`None` | **`TextField`** (L73); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `responsible_unit` | **`ForeignKey`** (L37); target=`'members.OrgUnit'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('responsible unit') | *(missing)* | Project A only | Field absent from Project B schema |
| `resolver` | **`ForeignKey`** (L41); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'blockers_to_resolve'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('resolver') | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L45); max_length=`10`; null=`False`, blank=`False`, default=`BlockerStatus.OPEN`; choices=[`open` (OPEN), `resolved` (RESOLVED), `cancelled` (CANCELLED)] | **`CharField`** (L74); max_length=`15`; null=`False`, blank=`False`, default=`BlockerStatus.OPEN`; choices=[`open` (OPEN), `resolved` (RESOLVED), `cancelled` (CANCELLED)]; index=Meta index (1) | `max_length`: A=10 vs B=15 | Storage size / precision difference |
| `resolution_note` | **`TextField`** (L46); null=`False`, blank=`True`, default=`None` | **`TextField`** (L77); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `reported_by` | **`ForeignKey`** (L47); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L78); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'reported_blockers'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'reported_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=reported_blockers; `db_column`: A=None vs B='reported_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `reported_at` | **`DateTimeField`** (L48); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L86); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `resolved_by` | **`ForeignKey`** (L49); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L87); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'resolved_blockers'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'resolved_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=resolved_blockers; `db_column`: A=None vs B='resolved_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `resolved_at` | **`DateTimeField`** (L50); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L95); null=`True`, blank=`True`, default=`None` | Identical | None |
| `updated_at` | **`DateTimeField`** (L51); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L97); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |
| `created_at` | *(missing)* | **`DateTimeField`** (L96); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=['-reported_at', '-id']`, `db_table=default`, `constraints=2`, `indexes=0`
- **Meta B:** `ordering=['-reported_at']`, `db_table='blocker'`, `constraints=5`, `indexes=4`

### task_management.`BlockerInvolvement`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/blockers.py:L70-L82` | DB Table: `task_management_blockerinvolvement` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/blocker.py:L141-L172` | DB Table: `blocker_involvement` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `blocker` | **`ForeignKey`** (L71); target=`Blocker`; on_delete=`CASCADE`; related_name=`'involvements'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L142); target=`Blocker`; on_delete=`CASCADE`; related_name=`'involvements'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `db_index`: A=None vs B=False | Schema constraint / indexing / column naming impact |
| `member` | **`ForeignKey`** (L72); target=`MEMBER`; on_delete=`PROTECT`; related_name=`'+'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L148); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'blocker_involvements'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=blocker_involvements | Relationship / ORM reverse accessor / deletion impact |
| `involvement_role` | **`CharField`** (L73); max_length=`10`; null=`False`, blank=`False`, default=`InvolvementRole.INFORMED`; choices=[`reporter` (REPORTER), `resolver` (RESOLVER), `validator` (VALIDATOR), `informed` (INFORMED)] | **`CharField`** (L151); max_length=`15`; null=`False`, blank=`False`, default=`BlockerInvolvementRole.INFORMED`; choices=[`reporter` (REPORTER), `resolver` (RESOLVER), `validator` (VALIDATOR), `informed` (INFORMED)] | `default`: A=InvolvementRole.INFORMED vs B=BlockerInvolvementRole.INFORMED; `max_length`: A=10 vs B=15 | Nullability/default migration & serializer impact; Storage size / precision difference |
| `joined_at` | **`DateTimeField`** (L76); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L156); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `note` | **`TextField`** (L77); null=`False`, blank=`True`, default=`None` | **`TextField`** (L157); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='blocker_involvement'`, `constraints=2`, `indexes=1`

### task_management.`BlockerValidation`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/blockers.py:L85-L97` | DB Table: `task_management_blockervalidation` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/blocker.py:L202-L230` | DB Table: `blocker_validation` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `blocker` | **`OneToOneField`** (L89); target=`Blocker`; on_delete=`CASCADE`; related_name=`'validation'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | **`OneToOneField`** (L203); target=`Blocker`; on_delete=`CASCADE`; related_name=`'validation'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | Identical | None |
| `validated_by` | **`ForeignKey`** (L90); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L206); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'blocker_validations'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'validated_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=blocker_validations; `db_column`: A=None vs B='validated_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `validated_at` | **`DateTimeField`** (L91); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L214); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `impact_confirmed` | **`BooleanField`** (L92); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L215); null=`False`, blank=`True`, default=`False` | Identical | None |
| `impact_note` | **`TextField`** (L93); null=`False`, blank=`True`, default=`None` | **`TextField`** (L216); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `relief_approved` | *(missing)* | **`BooleanField`** (L217); null=`False`, blank=`True`, default=`False` | Project B only | Field absent from Project A schema |
| `relief_days` | *(missing)* | **`IntegerField`** (L218); null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='blocker_validation'`, `constraints=1`, `indexes=0`

### task_management.`ActivityLog`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/blockers.py:L100-L126` | DB Table: `task_management_activitylog` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/activity_log.py:L43-L82` | DB Table: `activity_log` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `entity_type` | **`CharField`** (L104); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`season` (SEASON), `project` (PROJECT), `work_order` (WORK_ORDER), `deliverable` (DELIVERABLE), `milestone` (MILESTONE), `submission` (SUBMISSION), `review` (REVIEW), `dependency_link` (DEPENDENCY_LINK), `blocker` (BLOCKER), `assignment` (ASSIGNMENT), `relief_interval` (RELIEF)]; index=Meta index (1) | **`CharField`** (L44); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`season` (SEASON), `project` (PROJECT), `work_order` (WORK_ORDER), `deliverable` (DELIVERABLE), `milestone` (MILESTONE), `submission` (SUBMISSION), `review` (REVIEW), `dependency_link` (DEPENDENCY_LINK), `blocker` (BLOCKER), `assignment` (ASSIGNMENT)]; index=Meta index (1) | `choices`: A=`season` (SEASON), `project` (PROJECT), `work_order` (WORK_ORDER), `deliverable` (DELIVERABLE), `milestone` (MILESTONE), `submission` (SUBMISSION), `review` (REVIEW), `dependency_link` (DEPENDENCY_LINK), `blocker` (BLOCKER), `assignment` (ASSIGNMENT), `relief_interval` (RELIEF) vs B=`season` (SEASON), `project` (PROJECT), `work_order` (WORK_ORDER), `deliverable` (DELIVERABLE), `milestone` (MILESTONE), `submission` (SUBMISSION), `review` (REVIEW), `dependency_link` (DEPENDENCY_LINK), `blocker` (BLOCKER), `assignment` (ASSIGNMENT) | Enum/state machine divergence |
| `entity_id` | **`BigIntegerField`** (L105); null=`False`, blank=`False`, default=`None`; index=Meta index (1) | **`BigIntegerField`** (L45); null=`False`, blank=`False`, default=`None`; index=Meta index (1) | Identical | None |
| `deliverable` | **`ForeignKey`** (L107); target=`Deliverable`; on_delete=`SET_NULL`; related_name=`'activity'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | *(missing)* | Project A only | Field absent from Project B schema |
| `work_order` | **`ForeignKey`** (L110); target=`WorkOrder`; on_delete=`SET_NULL`; related_name=`'activity'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | *(missing)* | Project A only | Field absent from Project B schema |
| `action` | **`CharField`** (L111); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`created` (CREATED), `updated` (UPDATED), `status_changed` (STATUS_CHANGED), `cancelled` (CANCELLED), `proposed` (PROPOSED), `approved` (APPROVED), `rejected` (REJECTED), `submitted` (SUBMITTED), `validated` (VALIDATED), `revision_requested` (REVISION_REQUESTED), `completed` (COMPLETED), `uncompleted` (UNCOMPLETED), `reopened` (REOPENED), `assigned` (ASSIGNED), `unassigned` (UNASSIGNED), `weight_changed` (WEIGHT_CHANGED), `budget_changed` (BUDGET_CHANGED), `deadline_changed` (DEADLINE_CHANGED), `progress_updated` (PROGRESS_UPDATED), `released` (RELEASED), `manual_released` (MANUAL_RELEASED), `relief_claimed` (RELIEF_CLAIMED), `relief_approved` (RELIEF_APPROVED), `relief_rejected` (RELIEF_REJECTED), `resolved` (RESOLVED), `impact_validated` (IMPACT_VALIDATED)] | **`CharField`** (L46); max_length=`25`; null=`False`, blank=`False`, default=`None`; choices=[`created` (CREATED), `updated` (UPDATED), `status_changed` (STATUS_CHANGED), `cancelled` (CANCELLED), `approved` (APPROVED), `rejected` (REJECTED), `submitted` (SUBMITTED), `validated` (VALIDATED), `revision_requested` (REVISION_REQUESTED), `completed` (COMPLETED), `reopened` (REOPENED), `assigned` (ASSIGNED), `unassigned` (UNASSIGNED), `weight_changed` (WEIGHT_CHANGED), `deadline_changed` (DEADLINE_CHANGED), `relief_approved` (RELIEF_APPROVED), `manual_released` (MANUAL_RELEASED), `score_calculated` (SCORE_CALCULATED), `snapshot_taken` (SNAPSHOT_TAKEN)]; index=Meta index (1) | `max_length`: A=20 vs B=25; `choices`: A=`created` (CREATED), `updated` (UPDATED), `status_changed` (STATUS_CHANGED), `cancelled` (CANCELLED), `proposed` (PROPOSED), `approved` (APPROVED), `rejected` (REJECTED), `submitted` (SUBMITTED), `validated` (VALIDATED), `revision_requested` (REVISION_REQUESTED), `completed` (COMPLETED), `uncompleted` (UNCOMPLETED), `reopened` (REOPENED), `assigned` (ASSIGNED), `unassigned` (UNASSIGNED), `weight_changed` (WEIGHT_CHANGED), `budget_changed` (BUDGET_CHANGED), `deadline_changed` (DEADLINE_CHANGED), `progress_updated` (PROGRESS_UPDATED), `released` (RELEASED), `manual_released` (MANUAL_RELEASED), `relief_claimed` (RELIEF_CLAIMED), `relief_approved` (RELIEF_APPROVED), `relief_rejected` (RELIEF_REJECTED), `resolved` (RESOLVED), `impact_validated` (IMPACT_VALIDATED) vs B=`created` (CREATED), `updated` (UPDATED), `status_changed` (STATUS_CHANGED), `cancelled` (CANCELLED), `approved` (APPROVED), `rejected` (REJECTED), `submitted` (SUBMITTED), `validated` (VALIDATED), `revision_requested` (REVISION_REQUESTED), `completed` (COMPLETED), `reopened` (REOPENED), `assigned` (ASSIGNED), `unassigned` (UNASSIGNED), `weight_changed` (WEIGHT_CHANGED), `deadline_changed` (DEADLINE_CHANGED), `relief_approved` (RELIEF_APPROVED), `manual_released` (MANUAL_RELEASED), `score_calculated` (SCORE_CALCULATED), `snapshot_taken` (SNAPSHOT_TAKEN) | Storage size / precision difference; Enum/state machine divergence |
| `actor` | **`ForeignKey`** (L112); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L47); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'activity_logs'`; null=`True`, blank=`True`, default=`None`; index=Meta index (1); db_column=`'actor_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=activity_logs; `db_index`: A=None vs B=False; `db_column`: A=None vs B='actor_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `old_value` | **`JSONField`** (L113); null=`False`, blank=`True`, default=`dict` | **`JSONField`** (L56); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True; `default`: A=dict vs B=None | Nullability/default migration & serializer impact |
| `new_value` | **`JSONField`** (L114); null=`False`, blank=`True`, default=`dict` | **`JSONField`** (L57); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True; `default`: A=dict vs B=None | Nullability/default migration & serializer impact |
| `reason` | **`TextField`** (L115); null=`False`, blank=`True`, default=`None` | **`TextField`** (L58); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `occurred_at` | **`DateTimeField`** (L116); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L59); null=`False`, blank=`True`, default=`auto_now_add=True`; index=Meta index (1) | Identical | None |

- **Meta A:** `ordering=['-occurred_at', '-id']`, `db_table=default`, `constraints=0`, `indexes=3`
- **Meta B:** `ordering=['-occurred_at']`, `db_table='activity_log'`, `constraints=2`, `indexes=4`

### task_management.`Deliverable`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/deliverables.py:L18-L106` | DB Table: `task_management_deliverable` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__, is_official, is_active`
- **Project B:** `apps/task_management/models/deliverable.py:L34-L182` | DB Table: `deliverable` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `is_active, is_official_active, allocated_points, __str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `code` | **`CharField`** (L22); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | **`CharField`** (L35); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | Identical | None |
| `work_order` | **`ForeignKey`** (L23); target=`WorkOrder`; on_delete=`PROTECT`; related_name=`'deliverables'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('work order') | **`ForeignKey`** (L36); target=`'task_management.WorkOrder'`; on_delete=`PROTECT`; related_name=`'deliverables'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `target`: A=workorder vs B=task_management.workorder; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `title` | **`CharField`** (L26); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L58); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `description` | **`TextField`** (L27); null=`False`, blank=`True`, default=`None` | **`TextField`** (L59); null=`False`, blank=`True`, default=`''` | `default`: A=None vs B='' | Nullability/default migration & serializer impact |
| `acceptance_criteria` | **`TextField`** (L28); null=`False`, blank=`True`, default=`None` | **`TextField`** (L60); null=`False`, blank=`True`, default=`''` | `default`: A=None vs B='' | Nullability/default migration & serializer impact |
| `weight` | **`DecimalField`** (L30); precision=`(6, 3)`; null=`False`, blank=`False`, default=`Decimal('0')` | **`DecimalField`** (L61); precision=`(6, 3)`; null=`False`, blank=`False`, default=`Decimal('0.000')` | `default`: A=Decimal('0') vs B=Decimal('0.000') | Nullability/default migration & serializer impact |
| `status` | **`CharField`** (L31); max_length=`20`; null=`False`, blank=`False`, default=`DeliverableStatus.DRAFT`; choices=[`draft` (DRAFT), `ready` (READY), `in_progress` (IN_PROGRESS), `submitted` (SUBMITTED), `revision_requested` (REVISION_REQUESTED), `validated` (VALIDATED), `cancelled` (CANCELLED)]; index=Meta index (1) | **`CharField`** (L62); max_length=`25`; null=`False`, blank=`False`, default=`DeliverableStatus.DRAFT`; choices=[`draft` (DRAFT), `ready` (READY), `in_progress` (IN_PROGRESS), `submitted` (SUBMITTED), `revision_requested` (REVISION_REQUESTED), `validated` (VALIDATED), `cancelled` (CANCELLED)]; index=Meta index (1) | `max_length`: A=20 vs B=25 | Storage size / precision difference |
| `dep_state` | **`CharField`** (L34); max_length=`30`; null=`False`, blank=`False`, default=`DependencyState.NONE`; choices=[`no_blocking_dependencies` (NONE), `waiting` (WAITING), `released` (RELEASED)]; index=Meta index (1) | **`CharField`** (L65); max_length=`30`; null=`False`, blank=`False`, default=`DepState.NO_BLOCKING`; choices=[`no_blocking_dependencies` (NO_BLOCKING), `waiting` (WAITING), `released` (RELEASED)]; index=Meta index (1) | `default`: A=DependencyState.NONE vs B=DepState.NO_BLOCKING | Nullability/default migration & serializer impact |
| `execution_state` | **`CharField`** (L37); max_length=`20`; null=`False`, blank=`False`, default=`ExecutionState.NORMAL`; choices=[`normal` (NORMAL), `partially_blocked` (PARTIALLY_BLOCKED), `fully_blocked` (FULLY_BLOCKED)] | **`CharField`** (L68); max_length=`20`; null=`False`, blank=`False`, default=`ExecutionState.NORMAL`; choices=[`normal` (NORMAL), `partially_blocked` (PARTIALLY_BLOCKED), `fully_blocked` (FULLY_BLOCKED)] | Identical | None |
| `progress` | **`PositiveSmallIntegerField`** (L41); null=`False`, blank=`False`, default=`0` | **`SmallIntegerField`** (L71); null=`False`, blank=`False`, default=`0` | `type`: A=PositiveSmallIntegerField vs B=SmallIntegerField | Column type / validation mismatch |
| `progress_updated_at` | **`DateTimeField`** (L42); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `start_date` | **`DateField`** (L43); null=`True`, blank=`True`, default=`None` | **`DateField`** (L72); null=`True`, blank=`True`, default=`None` | Identical | None |
| `original_deadline` | **`DateField`** (L44); null=`True`, blank=`True`, default=`None`; index=Meta index (1) | **`DateField`** (L73); null=`True`, blank=`True`, default=`None`; index=Meta index (1) | Identical | None |
| `effective_deadline` | **`DateField`** (L46); null=`True`, blank=`True`, default=`None` | **`DateField`** (L74); null=`True`, blank=`True`, default=`None` | Identical | None |
| `relief_days` | **`PositiveIntegerField`** (L47); null=`False`, blank=`False`, default=`0` | *(missing)* | Project A only | Field absent from Project B schema |
| `proposed_by` | **`ForeignKey`** (L48); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'proposed_deliverables'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('proposed by') | **`ForeignKey`** (L77); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'proposed_deliverables'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'proposed_by_id'` | `target`: A=member vs B=members.member; `db_column`: A=None vs B='proposed_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `proposal_status` | **`CharField`** (L52); max_length=`20`; null=`True`, blank=`True`, default=`None`; choices=[`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED)]; index=Meta index (1) | **`CharField`** (L95); max_length=`20`; null=`True`, blank=`True`, default=`None`; choices=[`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED), `cancelled` (CANCELLED)]; index=Meta index (1) | `choices`: A=`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED) vs B=`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED), `cancelled` (CANCELLED) | Enum/state machine divergence |
| `proposal_submitted_at` | **`DateTimeField`** (L55); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L85); null=`True`, blank=`True`, default=`None` | Identical | None |
| `proposal_decided_at` | **`DateTimeField`** (L56); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L86); null=`True`, blank=`True`, default=`None` | Identical | None |
| `proposal_decided_by` | **`ForeignKey`** (L57); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('decided by') | **`ForeignKey`** (L87); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'decided_deliverable_inline_proposals'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'proposal_decided_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=decided_deliverable_inline_proposals; `db_column`: A=None vs B='proposal_decided_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `proposal_note` | **`TextField`** (L60); null=`False`, blank=`True`, default=`None` | **`TextField`** (L98); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `created_by` | **`ForeignKey`** (L61); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('created by') | **`ForeignKey`** (L99); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'created_deliverables'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'created_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=created_deliverables; `db_column`: A=None vs B='created_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `created_at` | **`DateTimeField`** (L64); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L107); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L65); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L108); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |
| `subsystem` | *(missing)* | **`ForeignKey`** (L42); target=`'subsystems.Subsystem'`; on_delete=`SET_NULL`; related_name=`'deliverables'`; null=`True`, blank=`True`, default=`None`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `lifecycle_step` | *(missing)* | **`ForeignKey`** (L50); target=`'subsystems.LifecycleStep'`; on_delete=`SET_NULL`; related_name=`'deliverables'`; null=`True`, blank=`True`, default=`None`; index=Meta index (1) | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=['work_order_id', 'id']`, `db_table=default`, `constraints=7`, `indexes=4`
- **Meta B:** `ordering=['work_order', '-created_at']`, `db_table='deliverable'`, `constraints=7`, `indexes=7`

### task_management.`DeliverableProgressLog`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/deliverables.py:L109-L120` | DB Table: `task_management_deliverableprogresslog` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/deliverable.py:L185-L216` | DB Table: `deliverable_progress_log` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `deliverable` | **`ForeignKey`** (L110); target=`Deliverable`; on_delete=`CASCADE`; related_name=`'progress_log'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L186); target=`Deliverable`; on_delete=`CASCADE`; related_name=`'progress_logs'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `related_name`: A=progress_log vs B=progress_logs; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `progress_pct` | **`PositiveSmallIntegerField`** (L111); null=`False`, blank=`False`, default=`None` | **`SmallIntegerField`** (L192); null=`False`, blank=`False`, default=`None` | `type`: A=PositiveSmallIntegerField vs B=SmallIntegerField | Column type / validation mismatch |
| `note` | **`TextField`** (L112); null=`False`, blank=`True`, default=`None` | **`TextField`** (L193); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `recorded_by` | **`ForeignKey`** (L113); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L194); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'progress_log_entries'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'recorded_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=progress_log_entries; `db_column`: A=None vs B='recorded_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `recorded_at` | **`DateTimeField`** (L114); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L202); null=`False`, blank=`True`, default=`auto_now_add=True`; index=Meta index (1) | Identical | None |

- **Meta A:** `ordering=['-recorded_at', '-id']`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=['-recorded_at']`, `db_table='deliverable_progress_log'`, `constraints=1`, `indexes=2`

### task_management.`DeliverableWeightSnapshot`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/deliverables.py:L123-L137` | DB Table: `task_management_deliverableweightsnapshot` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/deliverable.py:L219-L254` | DB Table: `deliverable_weight_snapshot` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `work_order` | **`ForeignKey`** (L126); target=`WorkOrder`; on_delete=`CASCADE`; related_name=`'weight_snapshots'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L220); target=`'task_management.WorkOrder'`; on_delete=`CASCADE`; related_name=`'weight_snapshots'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `target`: A=workorder vs B=task_management.workorder; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `deliverable` | **`ForeignKey`** (L127); target=`Deliverable`; on_delete=`CASCADE`; related_name=`'weight_snapshots'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L226); target=`Deliverable`; on_delete=`CASCADE`; related_name=`'weight_snapshots'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Identical | None |
| `budget_tier` | **`PositiveSmallIntegerField`** (L128); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `weight` | **`DecimalField`** (L129); precision=`(6, 3)`; null=`False`, blank=`False`, default=`None` | **`DecimalField`** (L229); precision=`(6, 3)`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `allocated_points` | **`DecimalField`** (L130); precision=`(8, 4)`; null=`False`, blank=`False`, default=`None` | **`DecimalField`** (L230); precision=`(8, 4)`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `snapshotted_at` | **`DateTimeField`** (L131); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L231); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `snapshotted_by` | **`ForeignKey`** (L132); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L232); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'weight_snapshots'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'snapshotted_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=weight_snapshots; `db_column`: A=None vs B='snapshotted_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='deliverable_weight_snapshot'`, `constraints=2`, `indexes=1`

### task_management.`DeliverableProposal`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/deliverables.py:L140-L159` | DB Table: `task_management_deliverableproposal` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/deliverable.py:L257-L317` | DB Table: `deliverable_proposal` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `deliverable` | **`ForeignKey`** (L143); target=`Deliverable`; on_delete=`CASCADE`; related_name=`'proposals'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L258); target=`Deliverable`; on_delete=`CASCADE`; related_name=`'proposals'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `db_index`: A=None vs B=False | Schema constraint / indexing / column naming impact |
| `proposed_by` | **`ForeignKey`** (L144); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L264); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'deliverable_proposals'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'proposed_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=deliverable_proposals; `db_column`: A=None vs B='proposed_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `status` | **`CharField`** (L145); max_length=`20`; null=`False`, blank=`False`, default=`ProposalStatus.PENDING_REVIEW`; choices=[`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED)] | **`CharField`** (L272); max_length=`20`; null=`False`, blank=`False`, default=`ProposalStatus.PENDING_REVIEW`; choices=[`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED), `cancelled` (CANCELLED)]; index=Meta index (1) | `choices`: A=`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED) vs B=`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED), `cancelled` (CANCELLED) | Enum/state machine divergence |
| `proposed_title` | **`CharField`** (L146); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L275); max_length=`255`; null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True; `blank`: A=False vs B=True | Nullability/default migration & serializer impact |
| `proposed_desc` | **`TextField`** (L147); null=`False`, blank=`True`, default=`None` | **`TextField`** (L276); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `proposed_criteria` | **`TextField`** (L148); null=`False`, blank=`True`, default=`None` | **`TextField`** (L277); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `proposed_deadline` | **`DateField`** (L149); null=`True`, blank=`True`, default=`None` | **`DateField`** (L281); null=`True`, blank=`True`, default=`None` | Identical | None |
| `justification` | **`TextField`** (L150); null=`False`, blank=`True`, default=`None` | **`TextField`** (L282); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `decided_by` | **`ForeignKey`** (L151); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L283); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'decided_deliverable_proposals'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'decided_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=decided_deliverable_proposals; `db_column`: A=None vs B='decided_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `decided_at` | **`DateTimeField`** (L152); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L291); null=`True`, blank=`True`, default=`None` | Identical | None |
| `decision_note` | **`TextField`** (L153); null=`False`, blank=`True`, default=`None` | **`TextField`** (L292); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `created_at` | **`DateTimeField`** (L154); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L293); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `proposed_weight` | *(missing)* | **`DecimalField`** (L278); precision=`(6, 3)`; null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=['-created_at', '-id']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['-created_at']`, `db_table='deliverable_proposal'`, `constraints=2`, `indexes=2`

### task_management.`Milestone`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/deliverables.py:L162-L193` | DB Table: `task_management_milestone` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/task_management/models/milestone.py:L8-L73` | DB Table: `milestone` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `is_active, __str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `code` | **`CharField`** (L166); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | **`CharField`** (L9); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | Identical | None |
| `deliverable` | **`ForeignKey`** (L167); target=`Deliverable`; on_delete=`CASCADE`; related_name=`'milestones'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('deliverable') | **`ForeignKey`** (L10); target=`'task_management.Deliverable'`; on_delete=`CASCADE`; related_name=`'milestones'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `target`: A=deliverable vs B=task_management.deliverable; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `title` | **`CharField`** (L170); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L16); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `description` | **`TextField`** (L171); null=`False`, blank=`True`, default=`None` | **`TextField`** (L17); null=`False`, blank=`True`, default=`''` | `default`: A=None vs B='' | Nullability/default migration & serializer impact |
| `is_completed` | **`BooleanField`** (L172); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L18); null=`False`, blank=`True`, default=`False`; index=Meta index (1) | Identical | None |
| `completed_at` | **`DateTimeField`** (L173); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L19); null=`True`, blank=`True`, default=`None` | Identical | None |
| `completed_by` | **`ForeignKey`** (L174); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L20); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'completed_milestones'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'completed_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=completed_milestones; `db_column`: A=None vs B='completed_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `is_cancelled` | **`BooleanField`** (L175); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L28); null=`False`, blank=`True`, default=`False`; index=Meta index (1) | Identical | None |
| `cancelled_at` | **`DateTimeField`** (L176); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L29); null=`True`, blank=`True`, default=`None` | Identical | None |
| `cancelled_by` | **`ForeignKey`** (L177); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L30); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'cancelled_milestones'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'cancelled_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=cancelled_milestones; `db_column`: A=None vs B='cancelled_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `created_by` | **`ForeignKey`** (L178); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L38); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'created_milestones'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'created_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=created_milestones; `db_column`: A=None vs B='created_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `created_at` | **`DateTimeField`** (L179); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L46); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L180); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L47); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |

- **Meta A:** `ordering=['deliverable_id', 'created_at', 'id']`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=['deliverable', 'created_at']`, `db_table='milestone'`, `constraints=2`, `indexes=3`

### task_management.`MilestoneHistory`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/deliverables.py:L196-L208` | DB Table: `task_management_milestonehistory` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/milestone.py:L76-L103` | DB Table: `milestone_history` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `milestone` | **`ForeignKey`** (L197); target=`Milestone`; on_delete=`CASCADE`; related_name=`'history'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L77); target=`Milestone`; on_delete=`CASCADE`; related_name=`'history'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `db_index`: A=None vs B=False | Schema constraint / indexing / column naming impact |
| `field_changed` | **`CharField`** (L198); max_length=`50`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L83); max_length=`50`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `old_value` | **`TextField`** (L199); null=`False`, blank=`True`, default=`None` | **`TextField`** (L84); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `new_value` | **`TextField`** (L200); null=`False`, blank=`True`, default=`None` | **`TextField`** (L85); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `changed_by` | **`ForeignKey`** (L201); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L86); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'milestone_history_entries'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'changed_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=milestone_history_entries; `db_column`: A=None vs B='changed_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `changed_at` | **`DateTimeField`** (L202); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L94); null=`False`, blank=`True`, default=`auto_now_add=True`; index=Meta index (1) | Identical | None |
| `note` | **`TextField`** (L203); null=`False`, blank=`True`, default=`None` | **`TextField`** (L95); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |

- **Meta A:** `ordering=['-changed_at', '-id']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['-changed_at']`, `db_table='milestone_history'`, `constraints=0`, `indexes=2`

### task_management.`Assignment`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/deliverables.py:L211-L229` | DB Table: `task_management_assignment` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/assignment.py:L13-L60` | DB Table: `assignment` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `deliverable` | **`ForeignKey`** (L215); target=`Deliverable`; on_delete=`CASCADE`; related_name=`'assignments'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L14); target=`'task_management.Deliverable'`; on_delete=`CASCADE`; related_name=`'assignments'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `target`: A=deliverable vs B=task_management.deliverable; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `member` | **`ForeignKey`** (L216); target=`MEMBER`; on_delete=`PROTECT`; related_name=`'work_assignments'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | **`ForeignKey`** (L20); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'assignments'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `target`: A=member vs B=members.member; `related_name`: A=work_assignments vs B=assignments; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `role` | **`CharField`** (L217); max_length=`10`; null=`False`, blank=`False`, default=`AssignmentRole.MEMBER`; choices=[`member` (MEMBER), `lead` (LEAD)] | **`CharField`** (L26); max_length=`10`; null=`False`, blank=`False`, default=`AssignmentRole.MEMBER`; choices=[`member` (MEMBER), `lead` (LEAD)] | Identical | None |
| `is_active` | **`BooleanField`** (L218); null=`False`, blank=`True`, default=`True`; index=Meta index (1) | **`BooleanField`** (L29); null=`False`, blank=`True`, default=`True`; index=Meta index (1) | Identical | None |
| `is_contributor` | **`BooleanField`** (L219); null=`False`, blank=`True`, default=`True` | **`BooleanField`** (L30); null=`False`, blank=`True`, default=`True` | Identical | None |
| `assigned_at` | **`DateTimeField`** (L220); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L31); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `unassigned_at` | **`DateTimeField`** (L221); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L32); null=`True`, blank=`True`, default=`None` | Identical | None |
| `assigned_by` | **`ForeignKey`** (L222); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L33); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'assigned_deliverables'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'assigned_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=assigned_deliverables; `db_column`: A=None vs B='assigned_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |

- **Meta A:** `ordering=['deliverable_id', '-role', 'member__last_name', 'member__first_name']`, `db_table=default`, `constraints=1`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table='assignment'`, `constraints=2`, `indexes=3`

### task_management.`AssignmentHistory`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/deliverables.py:L232-L250` | DB Table: `task_management_assignmenthistory` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/assignment.py:L63-L117` | DB Table: `assignment_history` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `deliverable` | **`ForeignKey`** (L233); target=`Deliverable`; on_delete=`CASCADE`; related_name=`'assignment_history'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L64); target=`'task_management.Deliverable'`; on_delete=`CASCADE`; related_name=`'assignment_history'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `target`: A=deliverable vs B=task_management.deliverable; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `member` | **`ForeignKey`** (L234); target=`MEMBER`; on_delete=`PROTECT`; related_name=`'+'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L70); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'assignment_history'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=assignment_history | Relationship / ORM reverse accessor / deletion impact |
| `action` | **`CharField`** (L235); max_length=`20`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L73); max_length=`20`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `previous_role` | **`CharField`** (L236); max_length=`10`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L74); max_length=`10`; null=`True`, blank=`True`, default=`None`; choices=[`member` (MEMBER), `lead` (LEAD)] | `null`: A=False vs B=True; `choices`: A=None vs B=`member` (MEMBER), `lead` (LEAD) | Nullability/default migration & serializer impact; Enum/state machine divergence |
| `new_role` | **`CharField`** (L237); max_length=`10`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L77); max_length=`10`; null=`True`, blank=`True`, default=`None`; choices=[`member` (MEMBER), `lead` (LEAD)] | `null`: A=False vs B=True; `choices`: A=None vs B=`member` (MEMBER), `lead` (LEAD) | Nullability/default migration & serializer impact; Enum/state machine divergence |
| `changed_by` | **`ForeignKey`** (L238); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L80); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'assignment_history_changes'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'changed_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=assignment_history_changes; `db_column`: A=None vs B='changed_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `changed_at` | **`DateTimeField`** (L239); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L88); null=`False`, blank=`True`, default=`auto_now_add=True`; index=Meta index (1) | Identical | None |
| `reason` | **`TextField`** (L240); null=`False`, blank=`True`, default=`None` | **`TextField`** (L89); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |

- **Meta A:** `ordering=['-changed_at', '-id']`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=['-changed_at']`, `db_table='assignment_history'`, `constraints=3`, `indexes=2`

### task_management.`DependencyLink`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/dependencies.py:L14-L73` | DB Table: `task_management_dependencylink` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__, is_blocking`
- **Project B:** `apps/task_management/models/dependency.py:L38-L161` | DB Table: `dependency_link` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `is_blocking, __str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `prerequisite` | **`ForeignKey`** (L21); target=`Deliverable`; on_delete=`PROTECT`; related_name=`'dependents_links'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L39); target=`'task_management.Deliverable'`; on_delete=`PROTECT`; related_name=`'prerequisite_links'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `target`: A=deliverable vs B=task_management.deliverable; `related_name`: A=dependents_links vs B=prerequisite_links; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `dependent` | **`ForeignKey`** (L22); target=`Deliverable`; on_delete=`PROTECT`; related_name=`'prerequisite_links'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L45); target=`'task_management.Deliverable'`; on_delete=`PROTECT`; related_name=`'dependent_links'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `target`: A=deliverable vs B=task_management.deliverable; `related_name`: A=prerequisite_links vs B=dependent_links; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `link_type` | **`CharField`** (L23); max_length=`12`; null=`False`, blank=`False`, default=`LinkType.BLOCKS`; choices=[`blocks` (BLOCKS), `follows` (FOLLOWS), `relates_to` (RELATES_TO), `duplicates` (DUPLICATES)] | **`CharField`** (L51); max_length=`15`; null=`False`, blank=`False`, default=`DepLinkType.BLOCKS`; choices=[`blocks` (BLOCKS), `follows` (FOLLOWS), `relates_to` (RELATES_TO), `duplicates` (DUPLICATES)] | `default`: A=LinkType.BLOCKS vs B=DepLinkType.BLOCKS; `max_length`: A=12 vs B=15 | Nullability/default migration & serializer impact; Storage size / precision difference |
| `release_condition` | **`CharField`** (L24); max_length=`20`; null=`False`, blank=`False`, default=`ReleaseCondition.VALIDATED`; choices=[`submitted` (SUBMITTED), `validated` (VALIDATED), `milestone_completed` (MILESTONE_COMPLETED)] | **`CharField`** (L54); max_length=`25`; null=`False`, blank=`False`, default=`DepReleaseCondition.VALIDATED`; choices=[`submitted` (SUBMITTED), `validated` (VALIDATED), `milestone_completed` (MILESTONE_COMPLETED)] | `default`: A=ReleaseCondition.VALIDATED vs B=DepReleaseCondition.VALIDATED; `max_length`: A=20 vs B=25 | Nullability/default migration & serializer impact; Storage size / precision difference |
| `release_milestone` | **`ForeignKey`** (L27); target=`Milestone`; on_delete=`PROTECT`; related_name=`'dependency_links'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L59); target=`'task_management.Milestone'`; on_delete=`SET_NULL`; related_name=`'dependency_links'`; null=`True`, blank=`True`, default=`None`; index=Meta index (1); db_column=`'release_milestone_id'` | `target`: A=milestone vs B=task_management.milestone; `on_delete`: A=PROTECT vs B=SET_NULL; `db_index`: A=None vs B=False; `db_column`: A=None vs B='release_milestone_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `link_status` | **`CharField`** (L30); max_length=`10`; null=`False`, blank=`False`, default=`LinkStatus.ACTIVE`; choices=[`active` (ACTIVE), `cancelled` (CANCELLED)] | **`CharField`** (L68); max_length=`15`; null=`False`, blank=`False`, default=`DepLinkStatus.ACTIVE`; choices=[`active` (ACTIVE), `cancelled` (CANCELLED)]; index=Meta index (1) | `default`: A=LinkStatus.ACTIVE vs B=DepLinkStatus.ACTIVE; `max_length`: A=10 vs B=15 | Nullability/default migration & serializer impact; Storage size / precision difference |
| `released_at` | **`DateTimeField`** (L31); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `manually_released` | **`BooleanField`** (L32); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L71); null=`False`, blank=`True`, default=`False` | Identical | None |
| `manual_release_by` | **`ForeignKey`** (L33); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L72); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'manually_released_links'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'manual_release_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=manually_released_links; `db_column`: A=None vs B='manual_release_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `manual_release_at` | **`DateTimeField`** (L34); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L80); null=`True`, blank=`True`, default=`None` | Identical | None |
| `manual_release_reason` | **`TextField`** (L35); null=`False`, blank=`True`, default=`None` | **`TextField`** (L81); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `reason` | **`TextField`** (L36); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_by` | **`ForeignKey`** (L37); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L82); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'created_dependency_links'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'created_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=created_dependency_links; `db_column`: A=None vs B='created_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `approved_by` | **`ForeignKey`** (L38); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L90); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'approved_dependency_links'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'approved_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=approved_dependency_links; `db_column`: A=None vs B='approved_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `approved_at` | **`DateTimeField`** (L39); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L98); null=`True`, blank=`True`, default=`None` | Identical | None |
| `cancelled_by` | **`ForeignKey`** (L40); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | *(missing)* | Project A only | Field absent from Project B schema |
| `cancelled_at` | **`DateTimeField`** (L41); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `cancel_reason` | **`TextField`** (L42); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L43); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L99); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L44); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L100); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |

- **Meta A:** `ordering=['-created_at', '-id']`, `db_table=default`, `constraints=4`, `indexes=0`
- **Meta B:** `ordering=['-created_at']`, `db_table='dependency_link'`, `constraints=7`, `indexes=4`

### task_management.`DependencyProposal`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/dependencies.py:L76-L108` | DB Table: `task_management_dependencyproposal` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/dependency.py:L164-L260` | DB Table: `dependency_proposal` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `dependency_link` | **`ForeignKey`** (L80); target=`DependencyLink`; on_delete=`SET_NULL`; related_name=`'proposals'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L165); target=`DependencyLink`; on_delete=`SET_NULL`; related_name=`'proposals'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Identical | None |
| `proposed_prerequisite` | **`ForeignKey`** (L83); target=`Deliverable`; on_delete=`CASCADE`; related_name=`'+'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L175); target=`'task_management.Deliverable'`; on_delete=`CASCADE`; related_name=`'proposed_as_prerequisite'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1); db_column=`'proposed_prerequisite_id'` | `target`: A=deliverable vs B=task_management.deliverable; `related_name`: A=+ vs B=proposed_as_prerequisite; `db_index`: A=None vs B=False; `db_column`: A=None vs B='proposed_prerequisite_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `proposed_dependent` | **`ForeignKey`** (L84); target=`Deliverable`; on_delete=`CASCADE`; related_name=`'+'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L182); target=`'task_management.Deliverable'`; on_delete=`CASCADE`; related_name=`'proposed_as_dependent'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; db_column=`'proposed_dependent_id'` | `target`: A=deliverable vs B=task_management.deliverable; `related_name`: A=+ vs B=proposed_as_dependent; `db_column`: A=None vs B='proposed_dependent_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `proposed_link_type` | **`CharField`** (L85); max_length=`12`; null=`False`, blank=`False`, default=`LinkType.BLOCKS`; choices=[`blocks` (BLOCKS), `follows` (FOLLOWS), `relates_to` (RELATES_TO), `duplicates` (DUPLICATES)] | **`CharField`** (L188); max_length=`15`; null=`False`, blank=`False`, default=`DepLinkType.BLOCKS`; choices=[`blocks` (BLOCKS), `follows` (FOLLOWS), `relates_to` (RELATES_TO), `duplicates` (DUPLICATES)] | `default`: A=LinkType.BLOCKS vs B=DepLinkType.BLOCKS; `max_length`: A=12 vs B=15 | Nullability/default migration & serializer impact; Storage size / precision difference |
| `proposed_release_condition` | **`CharField`** (L86); max_length=`20`; null=`False`, blank=`False`, default=`ReleaseCondition.VALIDATED`; choices=[`submitted` (SUBMITTED), `validated` (VALIDATED), `milestone_completed` (MILESTONE_COMPLETED)] | **`CharField`** (L191); max_length=`25`; null=`False`, blank=`False`, default=`DepReleaseCondition.VALIDATED`; choices=[`submitted` (SUBMITTED), `validated` (VALIDATED), `milestone_completed` (MILESTONE_COMPLETED)] | `default`: A=ReleaseCondition.VALIDATED vs B=DepReleaseCondition.VALIDATED; `max_length`: A=20 vs B=25 | Nullability/default migration & serializer impact; Storage size / precision difference |
| `proposed_milestone` | **`ForeignKey`** (L89); target=`Milestone`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L196); target=`'task_management.Milestone'`; on_delete=`SET_NULL`; related_name=`'dependency_proposals'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'proposed_milestone_id'` | `target`: A=milestone vs B=task_management.milestone; `related_name`: A=+ vs B=dependency_proposals; `db_column`: A=None vs B='proposed_milestone_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `justification` | **`TextField`** (L92); null=`False`, blank=`True`, default=`None` | **`TextField`** (L204); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `status` | **`CharField`** (L93); max_length=`20`; null=`False`, blank=`False`, default=`ProposalStatus.PENDING_REVIEW`; choices=[`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED)] | **`CharField`** (L205); max_length=`20`; null=`False`, blank=`False`, default=`ProposalStatus.PENDING_REVIEW`; choices=[`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED), `cancelled` (CANCELLED)]; index=Meta index (1) | `choices`: A=`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED) vs B=`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED), `cancelled` (CANCELLED) | Enum/state machine divergence |
| `proposed_by` | **`ForeignKey`** (L94); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L210); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'dependency_proposals'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'proposed_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=dependency_proposals; `db_column`: A=None vs B='proposed_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `decided_by` | **`ForeignKey`** (L95); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L218); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'decided_dependency_proposals'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'decided_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=decided_dependency_proposals; `db_column`: A=None vs B='decided_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `decided_at` | **`DateTimeField`** (L96); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L226); null=`True`, blank=`True`, default=`None` | Identical | None |
| `decision_note` | **`TextField`** (L97); null=`False`, blank=`True`, default=`None` | **`TextField`** (L227); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `created_at` | **`DateTimeField`** (L98); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L228); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `action` | *(missing)* | **`CharField`** (L172); max_length=`10`; null=`False`, blank=`False`, default=`DepProposalAction.ADD`; choices=[`add` (ADD), `remove` (REMOVE), `change` (CHANGE)] | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=['-created_at', '-id']`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=['-created_at']`, `db_table='dependency_proposal'`, `constraints=5`, `indexes=2`

### task_management.`ManualDependencyReleaseAudit`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/dependencies.py:L111-L121` | DB Table: `task_management_manualdependencyreleaseaudit` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/dependency.py:L371-L401` | DB Table: `manual_dependency_release_audit` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `dependency_link` | **`ForeignKey`** (L112); target=`DependencyLink`; on_delete=`PROTECT`; related_name=`'manual_releases'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L372); target=`DependencyLink`; on_delete=`PROTECT`; related_name=`'manual_release_audits'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `related_name`: A=manual_releases vs B=manual_release_audits; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `released_by` | **`ForeignKey`** (L113); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L378); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'manual_release_audits'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'released_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=manual_release_audits; `db_column`: A=None vs B='released_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `released_at` | **`DateTimeField`** (L114); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L386); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `reason` | **`TextField`** (L115); null=`False`, blank=`False`, default=`None` | **`TextField`** (L387); null=`False`, blank=`False`, default=`None` | Identical | None |
| `unmet_condition` | **`CharField`** (L116); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`submitted` (SUBMITTED), `validated` (VALIDATED), `milestone_completed` (MILESTONE_COMPLETED)] | **`CharField`** (L388); max_length=`25`; null=`False`, blank=`False`, default=`None`; choices=[`submitted` (SUBMITTED), `validated` (VALIDATED), `milestone_completed` (MILESTONE_COMPLETED)] | `max_length`: A=20 vs B=25 | Storage size / precision difference |

- **Meta A:** `ordering=['-released_at', '-id']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['-released_at']`, `db_table='manual_dependency_release_audit'`, `constraints=1`, `indexes=1`

### task_management.`ReliefInterval` (Project A) ↔ `DependencyReliefInterval` (Project B)

- **Classification:** Renamed equivalent (diverged)
- **Project A:** `apps/task_management/models/dependencies.py:L124-L172` | DB Table: `task_management_reliefinterval` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/dependency.py:L263-L343` | DB Table: `dependency_relief_interval` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `deliverable` | **`ForeignKey`** (L132); target=`Deliverable`; on_delete=`PROTECT`; related_name=`'relief_intervals'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L270); target=`'task_management.Deliverable'`; on_delete=`PROTECT`; related_name=`'relief_intervals'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `target`: A=deliverable vs B=task_management.deliverable; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `dependency_link` | **`ForeignKey`** (L133); target=`DependencyLink`; on_delete=`PROTECT`; related_name=`'relief_intervals'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L264); target=`DependencyLink`; on_delete=`PROTECT`; related_name=`'relief_intervals'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `null`: A=True vs B=False; `blank`: A=True vs B=False; `db_index`: A=None vs B=False | Nullability/default migration & serializer impact; Schema constraint / indexing / column naming impact |
| `blocker` | **`ForeignKey`** (L136); target=`'task_management.Blocker'`; on_delete=`PROTECT`; related_name=`'relief_intervals'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | *(missing)* | Project A only | Field absent from Project B schema |
| `needed_at` | **`DateField`** (L139); null=`False`, blank=`False`, default=`None` | **`DateField`** (L276); null=`False`, blank=`False`, default=`None` | Identical | None |
| `waiting_started_at` | **`DateField`** (L140); null=`False`, blank=`False`, default=`None` | **`DateField`** (L277); null=`False`, blank=`False`, default=`None` | Identical | None |
| `released_at` | **`DateField`** (L141); null=`True`, blank=`True`, default=`None` | **`DateField`** (L278); null=`True`, blank=`True`, default=`None` | Identical | None |
| `impact_description` | **`TextField`** (L142); null=`False`, blank=`False`, default=`None` | **`TextField`** (L279); null=`False`, blank=`False`, default=`None` | Identical | None |
| `team_ready` | **`BooleanField`** (L143); null=`False`, blank=`True`, default=`False` | *(missing)* | Project A only | Field absent from Project B schema |
| `directly_prevented` | **`BooleanField`** (L144); null=`False`, blank=`True`, default=`False` | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L145); max_length=`10`; null=`False`, blank=`False`, default=`ReliefStatus.CLAIMED`; choices=[`claimed` (CLAIMED), `approved` (APPROVED), `rejected` (REJECTED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `claimed_by` | **`ForeignKey`** (L146); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | *(missing)* | Project A only | Field absent from Project B schema |
| `claimed_at` | **`DateTimeField`** (L147); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `approved_start` | **`DateField`** (L148); null=`True`, blank=`True`, default=`None` | **`DateField`** (L280); null=`False`, blank=`False`, default=`None` | `null`: A=True vs B=False; `blank`: A=True vs B=False | Nullability/default migration & serializer impact |
| `approved_end` | **`DateField`** (L149); null=`True`, blank=`True`, default=`None` | **`DateField`** (L281); null=`False`, blank=`False`, default=`None` | `null`: A=True vs B=False; `blank`: A=True vs B=False | Nullability/default migration & serializer impact |
| `approved_days` | **`PositiveIntegerField`** (L150); null=`False`, blank=`False`, default=`0` | *(missing)* | Project A only | Field absent from Project B schema |
| `decided_by` | **`ForeignKey`** (L151); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | *(missing)* | Project A only | Field absent from Project B schema |
| `decided_at` | **`DateTimeField`** (L152); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `decision_note` | **`TextField`** (L153); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `approved_relief_days` | *(missing)* | **`IntegerField`** (L282); null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `approved_period` | *(missing)* | **`GeneratedField`** (L285); GENERATED expr=`Func('approved_start', 'approved_end', Value('[)'), function='daterange')` output=`DateRangeField()` persist=`True`; null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `validated_by` | *(missing)* | **`ForeignKey`** (L295); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'validated_relief_intervals'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'validated_by_id'` | Project B only | Field absent from Project A schema |
| `validated_at` | *(missing)* | **`DateTimeField`** (L303); null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `approved_by` | *(missing)* | **`ForeignKey`** (L304); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'approved_relief_intervals'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'approved_by_id'` | Project B only | Field absent from Project A schema |
| `approved_at` | *(missing)* | **`DateTimeField`** (L312); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |
| `created_at` | *(missing)* | **`DateTimeField`** (L313); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=['deliverable_id', 'needed_at', 'id']`, `db_table=default`, `constraints=3`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='dependency_relief_interval'`, `constraints=3`, `indexes=2`

### task_management.`Season`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/hierarchy.py:L13-L33` | DB Table: `task_management_season` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/task_management/models/season.py:L8-L40` | DB Table: `season` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `is_scored_season, __str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `code` | **`SlugField`** (L14); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | **`SlugField`** (L9); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | Identical | None |
| `year` | **`PositiveSmallIntegerField`** (L15); null=`False`, blank=`False`, default=`None` | **`SmallIntegerField`** (L10); null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `type`: A=PositiveSmallIntegerField vs B=SmallIntegerField | Column type / validation mismatch |
| `label` | **`CharField`** (L16); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L11); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `is_active` | **`BooleanField`** (L17); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L12); null=`False`, blank=`True`, default=`False` | Identical | None |
| `scoring_cutoff_at` | **`DateTimeField`** (L19); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L13); null=`True`, blank=`True`, default=`None` | Identical | None |
| `created_at` | **`DateTimeField`** (L20); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L14); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L21); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L15); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |

- **Meta A:** `ordering=['-year', '-id']`, `db_table=default`, `constraints=2`, `indexes=0`
- **Meta B:** `ordering=['-year']`, `db_table='season'`, `constraints=2`, `indexes=1`

### task_management.`ProjectDepartment`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/hierarchy.py:L36-L53` | DB Table: `task_management_projectdepartment` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/task_management/models/project_department.py:L9-L37` | DB Table: `project_department` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `project` | **`ForeignKey`** (L39); target=`'projects.Project'`; on_delete=`CASCADE`; related_name=`'department_participations'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('project') | **`ForeignKey`** (L10); target=`'projects.Project'`; on_delete=`CASCADE`; related_name=`'department_participations'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `db_index`: A=None vs B=False | Schema constraint / indexing / column naming impact |
| `org_unit` | **`ForeignKey`** (L42); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'project_participations'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('department') | **`ForeignKey`** (L16); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'project_participations'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `db_index`: A=None vs B=False | Schema constraint / indexing / column naming impact |
| `created_at` | **`DateTimeField`** (L45); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L22); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='project_department'`, `constraints=1`, `indexes=2`

### task_management.`WorkOrder`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/hierarchy.py:L56-L143` | DB Table: `task_management_workorder` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__, is_official, is_locked`
- **Project B:** `apps/task_management/models/work_order.py:L25-L154` | DB Table: `work_order` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `is_locked, allocated_points, __str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `code` | **`CharField`** (L62); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | **`CharField`** (L26); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | Identical | None |
| `season` | **`ForeignKey`** (L63); target=`Season`; on_delete=`PROTECT`; related_name=`'work_orders'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1); verbose_name=_('season') | **`ForeignKey`** (L27); target=`'task_management.Season'`; on_delete=`PROTECT`; related_name=`'work_orders'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `target`: A=season vs B=task_management.season; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `department` | **`ForeignKey`** (L64); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'work_orders'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1); verbose_name=_('department') | **`ForeignKey`** (L33); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'work_orders'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1); db_column=`'department_id'` | `db_index`: A=None vs B=False; `db_column`: A=None vs B='department_id' | Schema constraint / indexing / column naming impact |
| `project` | **`ForeignKey`** (L67); target=`'projects.Project'`; on_delete=`SET_NULL`; related_name=`'work_orders'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('project') | **`ForeignKey`** (L40); target=`'projects.Project'`; on_delete=`SET_NULL`; related_name=`'work_orders'`; null=`True`, blank=`True`, default=`None`; index=Meta index (1) | `db_index`: A=None vs B=False | Schema constraint / indexing / column naming impact |
| `title` | **`CharField`** (L71); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L56); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `description` | **`TextField`** (L72); null=`False`, blank=`True`, default=`None` | **`TextField`** (L57); null=`False`, blank=`True`, default=`''` | `default`: A=None vs B='' | Nullability/default migration & serializer impact |
| `objectives` | **`TextField`** (L73); null=`False`, blank=`True`, default=`None` | **`TextField`** (L58); null=`False`, blank=`True`, default=`''` | `default`: A=None vs B='' | Nullability/default migration & serializer impact |
| `justification` | **`TextField`** (L74); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `estimated_effort_units` | **`DecimalField`** (L75); precision=`(6, 1)`; null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `budget_tier` | **`PositiveSmallIntegerField`** (L79); null=`True`, blank=`True`, default=`None` | **`SmallIntegerField`** (L59); null=`True`, blank=`True`, default=`None` | `type`: A=PositiveSmallIntegerField vs B=SmallIntegerField | Column type / validation mismatch |
| `status` | **`CharField`** (L80); max_length=`20`; null=`False`, blank=`False`, default=`WorkOrderStatus.DRAFT`; choices=[`draft` (DRAFT), `planning` (PLANNING), `active` (ACTIVE), `in_progress` (IN_PROGRESS), `completed` (COMPLETED), `cancelled` (CANCELLED)]; index=Meta index (1) | **`CharField`** (L60); max_length=`20`; null=`False`, blank=`False`, default=`WoStatus.DRAFT`; choices=[`draft` (DRAFT), `planning` (PLANNING), `active` (ACTIVE), `in_progress` (IN_PROGRESS), `completed` (COMPLETED), `cancelled` (CANCELLED)]; index=Meta index (1) | `default`: A=WorkOrderStatus.DRAFT vs B=WoStatus.DRAFT | Nullability/default migration & serializer impact |
| `priority` | **`CharField`** (L81); max_length=`10`; null=`False`, blank=`True`, default=`None`; choices=[`low` (LOW), `medium` (MEDIUM), `high` (HIGH)] | **`CharField`** (L94); max_length=`10`; null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True; `choices`: A=`low` (LOW), `medium` (MEDIUM), `high` (HIGH) vs B=None | Nullability/default migration & serializer impact; Enum/state machine divergence |
| `coordinator` | **`ForeignKey`** (L82); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'coordinated_work_orders'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('coordinator') | **`ForeignKey`** (L86); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'coordinated_work_orders'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'coordinator_id'` | `target`: A=member vs B=members.member; `db_column`: A=None vs B='coordinator_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `proposed_by` | **`ForeignKey`** (L86); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'proposed_work_orders'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('proposed by') | **`ForeignKey`** (L63); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'proposed_work_orders'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'proposed_by_id'` | `target`: A=member vs B=members.member; `db_column`: A=None vs B='proposed_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `proposal_status` | **`CharField`** (L90); max_length=`20`; null=`True`, blank=`True`, default=`None`; choices=[`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED)]; index=Meta index (1) | **`CharField`** (L81); max_length=`20`; null=`True`, blank=`True`, default=`None`; choices=[`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED), `cancelled` (CANCELLED)]; index=Meta index (1) | `choices`: A=`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED) vs B=`draft` (DRAFT), `pending_review` (PENDING_REVIEW), `approved` (APPROVED), `rejected` (REJECTED), `cancelled` (CANCELLED) | Enum/state machine divergence |
| `proposal_submitted_at` | **`DateTimeField`** (L93); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L71); null=`True`, blank=`True`, default=`None` | Identical | None |
| `proposal_decided_at` | **`DateTimeField`** (L94); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L72); null=`True`, blank=`True`, default=`None` | Identical | None |
| `proposal_decided_by` | **`ForeignKey`** (L95); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('decided by') | **`ForeignKey`** (L73); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'decided_work_order_proposals'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'proposal_decided_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=decided_work_order_proposals; `db_column`: A=None vs B='proposal_decided_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `proposal_note` | **`TextField`** (L98); null=`False`, blank=`True`, default=`None` | **`TextField`** (L84); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `proposal_original` | **`JSONField`** (L99); null=`False`, blank=`True`, default=`dict` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_by` | **`ForeignKey`** (L100); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('created by') | **`ForeignKey`** (L95); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'created_work_orders'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'created_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=created_work_orders; `db_column`: A=None vs B='created_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `created_at` | **`DateTimeField`** (L103); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L103); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L104); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L104); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |
| `subsystem` | *(missing)* | **`ForeignKey`** (L48); target=`'subsystems.Subsystem'`; on_delete=`SET_NULL`; related_name=`'work_orders'`; null=`True`, blank=`True`, default=`None`; index=Meta index (1) | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=['-created_at', '-id']`, `db_table=default`, `constraints=4`, `indexes=3`
- **Meta B:** `ordering=['-created_at']`, `db_table='work_order'`, `constraints=4`, `indexes=6`

### task_management.`WorkOrderStatusHistory`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/hierarchy.py:L146-L157` | DB Table: `task_management_workorderstatushistory` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/work_order.py:L157-L199` | DB Table: `work_order_status_history` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `work_order` | **`ForeignKey`** (L147); target=`WorkOrder`; on_delete=`CASCADE`; related_name=`'status_history'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L158); target=`WorkOrder`; on_delete=`CASCADE`; related_name=`'status_history'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `db_index`: A=None vs B=False | Schema constraint / indexing / column naming impact |
| `from_status` | **`CharField`** (L148); max_length=`20`; null=`False`, blank=`True`, default=`None`; choices=[`draft` (DRAFT), `planning` (PLANNING), `active` (ACTIVE), `in_progress` (IN_PROGRESS), `completed` (COMPLETED), `cancelled` (CANCELLED)] | **`CharField`** (L164); max_length=`20`; null=`True`, blank=`True`, default=`None`; choices=[`draft` (DRAFT), `planning` (PLANNING), `active` (ACTIVE), `in_progress` (IN_PROGRESS), `completed` (COMPLETED), `cancelled` (CANCELLED)] | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `to_status` | **`CharField`** (L149); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`draft` (DRAFT), `planning` (PLANNING), `active` (ACTIVE), `in_progress` (IN_PROGRESS), `completed` (COMPLETED), `cancelled` (CANCELLED)] | **`CharField`** (L165); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`draft` (DRAFT), `planning` (PLANNING), `active` (ACTIVE), `in_progress` (IN_PROGRESS), `completed` (COMPLETED), `cancelled` (CANCELLED)] | Identical | None |
| `changed_by` | **`ForeignKey`** (L150); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L166); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'work_order_status_changes'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'changed_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=work_order_status_changes; `db_column`: A=None vs B='changed_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `reason` | **`TextField`** (L151); null=`False`, blank=`True`, default=`None` | **`TextField`** (L174); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `changed_at` | **`DateTimeField`** (L152); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L175); null=`False`, blank=`True`, default=`auto_now_add=True`; index=Meta index (1) | Identical | None |

- **Meta A:** `ordering=['-changed_at', '-id']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['-changed_at']`, `db_table='work_order_status_history'`, `constraints=2`, `indexes=2`

### task_management.`FormulaVersion`

- **Classification:** Equivalent with differences
- **Project A:** `apps/task_management/models/ranking.py:L24-L61` | DB Table: `"ranking"."formula_version"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/task_management/models/ranking.py:L11-L60` | DB Table: `"ranking"."formula_version"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `code` | **`CharField`** (L28); max_length=`100`; null=`False`, blank=`False`, default=`None`; unique=`True` | **`CharField`** (L13); max_length=`100`; null=`False`, blank=`False`, default=`None`; unique=`True` | Identical | None |
| `description` | **`TextField`** (L29); null=`False`, blank=`True`, default=`None` | **`TextField`** (L14); null=`False`, blank=`True`, default=`''` | `default`: A=None vs B='' | Nullability/default migration & serializer impact |
| `penalty_minor` | **`DecimalField`** (L30); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.020')` | **`DecimalField`** (L17); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.020')` | Identical | None |
| `penalty_moderate` | **`DecimalField`** (L31); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.050')` | **`DecimalField`** (L18); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.050')` | Identical | None |
| `penalty_major` | **`DecimalField`** (L32); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.100')` | **`DecimalField`** (L19); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.100')` | Identical | None |
| `penalty_critical` | **`DecimalField`** (L33); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.150')` | **`DecimalField`** (L20); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.150')` | Identical | None |
| `escalation_base` | **`DecimalField`** (L34); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.250')` | **`DecimalField`** (L21); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.250')` | Identical | None |
| `penalty_round_cap` | **`DecimalField`** (L35); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.300')` | *(missing)* | Project A only | Field absent from Project B schema |
| `revision_cap` | **`DecimalField`** (L36); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.600')` | **`DecimalField`** (L22); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.600')` | Identical | None |
| `tf_early` | **`DecimalField`** (L37); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('1.100')` | **`DecimalField`** (L25); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('1.100')` | Identical | None |
| `tf_on_time` | **`DecimalField`** (L38); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('1.000')` | **`DecimalField`** (L26); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('1.000')` | Identical | None |
| `tf_late_25` | **`DecimalField`** (L39); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.800')` | **`DecimalField`** (L27); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.800')` | Identical | None |
| `tf_late_50` | **`DecimalField`** (L40); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.500')` | **`DecimalField`** (L28); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.500')` | Identical | None |
| `tf_late_over50` | **`DecimalField`** (L41); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.200')` | **`DecimalField`** (L29); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.200')` | Identical | None |
| `tf_no_submit` | **`DecimalField`** (L42); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.000')` | **`DecimalField`** (L30); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.000')` | Identical | None |
| `weight_effort` | **`DecimalField`** (L43); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.350')` | **`DecimalField`** (L33); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.350')` | Identical | None |
| `weight_complexity` | **`DecimalField`** (L44); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.300')` | **`DecimalField`** (L34); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.300')` | Identical | None |
| `weight_uncertainty` | **`DecimalField`** (L45); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.200')` | **`DecimalField`** (L35); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.200')` | Identical | None |
| `weight_responsibility` | **`DecimalField`** (L46); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.150')` | **`DecimalField`** (L36); precision=`(4, 3)`; null=`False`, blank=`False`, default=`Decimal('0.150')` | Identical | None |
| `is_current` | **`BooleanField`** (L47); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L38); null=`False`, blank=`True`, default=`False` | Identical | None |
| `created_at` | **`DateTimeField`** (L48); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L39); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `created_by` | **`ForeignKey`** (L49); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L40); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'created_formula_versions'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'created_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=created_formula_versions; `db_column`: A=None vs B='created_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |

- **Meta A:** `ordering=['-created_at', '-id']`, `db_table=ranking_table('formula_version')`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='"ranking"."formula_version"'`, `constraints=1`, `indexes=0`

### task_management.`WoBudgetRubric`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/ranking.py:L64-L92` | DB Table: `"ranking"."wo_budget_rubric"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/ranking.py:L63-L107` | DB Table: `"ranking"."wo_budget_rubric"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `work_order` | **`OneToOneField`** (L67); target=`'task_management.WorkOrder'`; on_delete=`CASCADE`; related_name=`'budget_rubric'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | **`OneToOneField`** (L65); target=`'task_management.WorkOrder'`; on_delete=`CASCADE`; related_name=`'budget_rubric'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index+Meta index (1) | Identical | None |
| `effort_rating` | **`PositiveSmallIntegerField`** (L70); null=`False`, blank=`False`, default=`None` | **`SmallIntegerField`** (L70); null=`False`, blank=`False`, default=`None` | `type`: A=PositiveSmallIntegerField vs B=SmallIntegerField | Column type / validation mismatch |
| `complexity_rating` | **`PositiveSmallIntegerField`** (L71); null=`False`, blank=`False`, default=`None` | **`SmallIntegerField`** (L71); null=`False`, blank=`False`, default=`None` | `type`: A=PositiveSmallIntegerField vs B=SmallIntegerField | Column type / validation mismatch |
| `uncertainty_rating` | **`PositiveSmallIntegerField`** (L72); null=`False`, blank=`False`, default=`None` | **`SmallIntegerField`** (L72); null=`False`, blank=`False`, default=`None` | `type`: A=PositiveSmallIntegerField vs B=SmallIntegerField | Column type / validation mismatch |
| `responsibility_rating` | **`PositiveSmallIntegerField`** (L73); null=`False`, blank=`False`, default=`None` | **`SmallIntegerField`** (L73); null=`False`, blank=`False`, default=`None` | `type`: A=PositiveSmallIntegerField vs B=SmallIntegerField | Column type / validation mismatch |
| `budget_score` | **`DecimalField`** (L74); precision=`(4, 2)`; null=`False`, blank=`False`, default=`None` | **`DecimalField`** (L74); precision=`(4, 2)`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `suggested_tier` | **`PositiveSmallIntegerField`** (L75); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `entered_by` | **`ForeignKey`** (L76); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L75); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'entered_rubrics'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'entered_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=entered_rubrics; `db_column`: A=None vs B='entered_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `entered_at` | **`DateTimeField`** (L77); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L83); null=`False`, blank=`True`, default=`auto_now_add=True` | `auto_now`: A=True vs B=None; `auto_now_add`: A=None vs B=True | Schema/behavior difference |

- **Meta A:** `ordering=None`, `db_table=ranking_table('wo_budget_rubric')`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='"ranking"."wo_budget_rubric"'`, `constraints=4`, `indexes=1`

### task_management.`QualityInput`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/ranking.py:L102-L127` | DB Table: `"ranking"."quality_input"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/ranking.py:L110-L152` | DB Table: `"ranking"."quality_input"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `deliverable` | **`OneToOneField`** (L105); target=`'task_management.Deliverable'`; on_delete=`PROTECT`; related_name=`'quality_input'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | **`OneToOneField`** (L112); target=`'task_management.Deliverable'`; on_delete=`PROTECT`; related_name=`'quality_input'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index+Meta index (1) | Identical | None |
| `raw_quality` | **`DecimalField`** (L108); precision=`(3, 1)`; null=`True`, blank=`True`, default=`None` | **`DecimalField`** (L117); precision=`(3, 1)`; null=`False`, blank=`False`, default=`None` | `null`: A=True vs B=False; `blank`: A=True vs B=False | Nullability/default migration & serializer impact |
| `note` | **`TextField`** (L109); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `entered_by` | **`ForeignKey`** (L110); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L118); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'entered_quality_inputs'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'entered_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=entered_quality_inputs; `db_column`: A=None vs B='entered_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `entered_at` | **`DateTimeField`** (L111); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L126); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `last_modified_at` | **`DateTimeField`** (L112); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L127); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True; `blank`: A=False vs B=True; `auto_now`: A=True vs B=None | Nullability/default migration & serializer impact |
| `data_status` | **`CharField`** (L113); max_length=`30`; null=`False`, blank=`False`, default=`QualityDataStatus.INCOMPLETE`; choices=[`incomplete` (INCOMPLETE), `complete` (COMPLETE), `requires_correction` (REQUIRES_CORRECTION), `submitted` (SUBMITTED)] | **`CharField`** (L128); max_length=`30`; null=`False`, blank=`False`, default=`'incomplete'`; index=Meta index (1) | `default`: A=QualityDataStatus.INCOMPLETE vs B='incomplete'; `choices`: A=`incomplete` (INCOMPLETE), `complete` (COMPLETE), `requires_correction` (REQUIRES_CORRECTION), `submitted` (SUBMITTED) vs B=None | Nullability/default migration & serializer impact; Enum/state machine divergence |

- **Meta A:** `ordering=None`, `db_table=ranking_table('quality_input')`, `constraints=2`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='"ranking"."quality_input"'`, `constraints=2`, `indexes=2`

### task_management.`TimeInput`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/ranking.py:L130-L149` | DB Table: `"ranking"."time_input"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/ranking.py:L155-L186` | DB Table: `"ranking"."time_input"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `deliverable` | **`OneToOneField`** (L133); target=`'task_management.Deliverable'`; on_delete=`PROTECT`; related_name=`'time_input'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | **`OneToOneField`** (L157); target=`'task_management.Deliverable'`; on_delete=`PROTECT`; related_name=`'time_input'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | Identical | None |
| `start_date` | **`DateField`** (L136); null=`True`, blank=`True`, default=`None` | **`DateField`** (L169); null=`True`, blank=`True`, default=`None` | Identical | None |
| `original_deadline` | **`DateField`** (L137); null=`True`, blank=`True`, default=`None` | **`DateField`** (L170); null=`True`, blank=`True`, default=`None` | Identical | None |
| `effective_deadline` | **`DateField`** (L138); null=`True`, blank=`True`, default=`None` | **`DateField`** (L171); null=`True`, blank=`True`, default=`None` | Identical | None |
| `first_submission_at` | **`DateTimeField`** (L139); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L172); null=`True`, blank=`True`, default=`None` | Identical | None |
| `total_relief_days` | **`PositiveIntegerField`** (L140); null=`False`, blank=`False`, default=`0` | **`IntegerField`** (L173); null=`False`, blank=`False`, default=`0` | `type`: A=PositiveIntegerField vs B=IntegerField | Column type / validation mismatch |
| `delay_ratio` | **`DecimalField`** (L141); precision=`(8, 4)`; null=`True`, blank=`True`, default=`None` | **`DecimalField`** (L174); precision=`(8, 4)`; null=`True`, blank=`True`, default=`None` | Identical | None |
| `time_factor` | **`DecimalField`** (L142); precision=`(4, 3)`; null=`True`, blank=`True`, default=`None` | **`DecimalField`** (L175); precision=`(4, 3)`; null=`True`, blank=`True`, default=`None` | Identical | None |
| `formula_version` | **`ForeignKey`** (L143); target=`FormulaVersion`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L176); target=`FormulaVersion`; on_delete=`SET_NULL`; related_name=`'time_inputs'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | `related_name`: A=+ vs B=time_inputs | Relationship / ORM reverse accessor / deletion impact |
| `calculated_at` | **`DateTimeField`** (L144); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L183); null=`False`, blank=`True`, default=`auto_now_add=True` | `auto_now`: A=True vs B=None; `auto_now_add`: A=None vs B=True | Schema/behavior difference |
| `snapshot` | *(missing)* | **`ForeignKey`** (L162); target=`'task_management.FirstCompleteSubmissionSnapshot'`; on_delete=`SET_NULL`; related_name=`'time_inputs'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=ranking_table('time_input')`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='"ranking"."time_input"'`, `constraints=0`, `indexes=0`

### task_management.`CalculationRun`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/ranking.py:L158-L180` | DB Table: `"ranking"."calculation_run"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/ranking.py:L189-L228` | DB Table: `"ranking"."calculation_run"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `season` | **`ForeignKey`** (L159); target=`'task_management.Season'`; on_delete=`PROTECT`; related_name=`'+'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L191); target=`'task_management.Season'`; on_delete=`PROTECT`; related_name=`'calculation_runs'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `related_name`: A=+ vs B=calculation_runs; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `formula_version` | **`ForeignKey`** (L160); target=`FormulaVersion`; on_delete=`PROTECT`; related_name=`'runs'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L197); target=`FormulaVersion`; on_delete=`PROTECT`; related_name=`'calculation_runs'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | `related_name`: A=runs vs B=calculation_runs | Relationship / ORM reverse accessor / deletion impact |
| `triggered_by` | **`ForeignKey`** (L161); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L200); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'triggered_calculation_runs'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'triggered_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=triggered_calculation_runs; `db_column`: A=None vs B='triggered_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `triggered_at` | **`DateTimeField`** (L162); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L208); null=`False`, blank=`True`, default=`auto_now_add=True`; index=Meta index (1) | Identical | None |
| `completed_at` | **`DateTimeField`** (L163); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L209); null=`True`, blank=`True`, default=`None` | Identical | None |
| `status` | **`CharField`** (L164); max_length=`20`; null=`False`, blank=`False`, default=`RunStatus.RUNNING`; choices=[`running` (RUNNING), `completed` (COMPLETED), `failed` (FAILED)] | **`CharField`** (L210); max_length=`20`; null=`False`, blank=`False`, default=`'running'` | `default`: A=RunStatus.RUNNING vs B='running'; `choices`: A=`running` (RUNNING), `completed` (COMPLETED), `failed` (FAILED) vs B=None | Nullability/default migration & serializer impact; Enum/state machine divergence |
| `records_processed` | **`PositiveIntegerField`** (L165); null=`False`, blank=`False`, default=`0` | **`IntegerField`** (L211); null=`True`, blank=`True`, default=`None` | `type`: A=PositiveIntegerField vs B=IntegerField; `null`: A=False vs B=True; `blank`: A=False vs B=True; `default`: A=0 vs B=None | Column type / validation mismatch; Nullability/default migration & serializer impact |
| `warnings_count` | **`PositiveIntegerField`** (L166); null=`False`, blank=`False`, default=`0` | **`IntegerField`** (L212); null=`False`, blank=`False`, default=`0` | `type`: A=PositiveIntegerField vs B=IntegerField | Column type / validation mismatch |
| `errors_count` | **`PositiveIntegerField`** (L167); null=`False`, blank=`False`, default=`0` | **`IntegerField`** (L213); null=`False`, blank=`False`, default=`0` | `type`: A=PositiveIntegerField vs B=IntegerField | Column type / validation mismatch |
| `issues` | **`JSONField`** (L169); null=`False`, blank=`True`, default=`list` | *(missing)* | Project A only | Field absent from Project B schema |
| `notes` | **`TextField`** (L170); null=`False`, blank=`True`, default=`None` | **`TextField`** (L215); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `is_published` | **`BooleanField`** (L171); null=`False`, blank=`True`, default=`False` | *(missing)* | Project A only | Field absent from Project B schema |
| `published_at` | **`DateTimeField`** (L172); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `published_by` | **`ForeignKey`** (L173); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | *(missing)* | Project A only | Field absent from Project B schema |
| `error_detail` | *(missing)* | **`TextField`** (L214); null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=['-triggered_at', '-id']`, `db_table=ranking_table('calculation_run')`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='"ranking"."calculation_run"'`, `constraints=1`, `indexes=2`

### task_management.`ScoreSnapshot`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/ranking.py:L183-L222` | DB Table: `"ranking"."score_snapshot"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/ranking.py:L231-L298` | DB Table: `"ranking"."score_snapshot"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `deliverable` | **`ForeignKey`** (L187); target=`'task_management.Deliverable'`; on_delete=`PROTECT`; related_name=`'+'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L233); target=`'task_management.Deliverable'`; on_delete=`PROTECT`; related_name=`'score_snapshots'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `related_name`: A=+ vs B=score_snapshots; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `member` | **`ForeignKey`** (L188); target=`MEMBER`; on_delete=`PROTECT`; related_name=`'+'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L239); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'score_snapshots'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=score_snapshots; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `formula_version` | **`ForeignKey`** (L189); target=`FormulaVersion`; on_delete=`PROTECT`; related_name=`'+'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L245); target=`FormulaVersion`; on_delete=`PROTECT`; related_name=`'score_snapshots'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | `related_name`: A=+ vs B=score_snapshots | Relationship / ORM reverse accessor / deletion impact |
| `calculation_run` | **`ForeignKey`** (L190); target=`CalculationRun`; on_delete=`SET_NULL`; related_name=`'snapshots'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L248); target=`CalculationRun`; on_delete=`SET_NULL`; related_name=`'score_snapshots'`; null=`True`, blank=`True`, default=`None`; index=Meta index (1) | `related_name`: A=snapshots vs B=score_snapshots; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `department` | **`ForeignKey`** (L193); target=`'members.OrgUnit'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | *(missing)* | Project A only | Field absent from Project B schema |
| `budget_tier` | **`PositiveSmallIntegerField`** (L194); null=`False`, blank=`False`, default=`None` | **`SmallIntegerField`** (L256); null=`False`, blank=`False`, default=`None` | `type`: A=PositiveSmallIntegerField vs B=SmallIntegerField | Column type / validation mismatch |
| `weight` | **`DecimalField`** (L195); precision=`(6, 3)`; null=`False`, blank=`False`, default=`None` | **`DecimalField`** (L257); precision=`(6, 3)`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `allocated_points` | **`DecimalField`** (L196); precision=`(8, 4)`; null=`False`, blank=`False`, default=`None` | **`DecimalField`** (L258); precision=`(8, 4)`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `raw_quality` | **`DecimalField`** (L197); precision=`(3, 1)`; null=`True`, blank=`True`, default=`None` | **`DecimalField`** (L259); precision=`(3, 1)`; null=`True`, blank=`True`, default=`None` | Identical | None |
| `quality_factor` | **`DecimalField`** (L198); precision=`(6, 4)`; null=`True`, blank=`True`, default=`None` | **`DecimalField`** (L260); precision=`(6, 4)`; null=`True`, blank=`True`, default=`None` | Identical | None |
| `time_factor` | **`DecimalField`** (L199); precision=`(4, 3)`; null=`True`, blank=`True`, default=`None` | **`DecimalField`** (L261); precision=`(4, 3)`; null=`True`, blank=`True`, default=`None` | Identical | None |
| `revision_penalty` | **`DecimalField`** (L200); precision=`(6, 4)`; null=`True`, blank=`True`, default=`None` | **`DecimalField`** (L262); precision=`(6, 4)`; null=`True`, blank=`True`, default=`None` | Identical | None |
| `revision_rounds` | **`JSONField`** (L201); null=`False`, blank=`True`, default=`list` | *(missing)* | Project A only | Field absent from Project B schema |
| `delay_ratio` | **`DecimalField`** (L202); precision=`(8, 4)`; null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `effective_deadline` | **`DateField`** (L203); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `first_submission_at` | **`DateTimeField`** (L204); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `member_count` | **`PositiveSmallIntegerField`** (L205); null=`False`, blank=`False`, default=`None` | **`SmallIntegerField`** (L263); null=`False`, blank=`False`, default=`None` | `type`: A=PositiveSmallIntegerField vs B=SmallIntegerField | Column type / validation mismatch |
| `earned_points` | **`DecimalField`** (L206); precision=`(8, 4)`; null=`False`, blank=`False`, default=`None` | **`DecimalField`** (L264); precision=`(8, 4)`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `is_superseded` | **`BooleanField`** (L207); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L265); null=`False`, blank=`True`, default=`False`; index=Meta index (1) | Identical | None |
| `superseded_by` | **`ForeignKey`** (L208); target=`'self'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L266); target=`'self'`; on_delete=`SET_NULL`; related_name=`'supersedes'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'superseded_by_id'` | `related_name`: A=+ vs B=supersedes; `db_column`: A=None vs B='superseded_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `superseded_reason` | **`TextField`** (L209); null=`False`, blank=`True`, default=`None` | **`TextField`** (L274); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `created_at` | **`DateTimeField`** (L210); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L275); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `created_by` | **`ForeignKey`** (L211); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L276); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'created_score_snapshots'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'created_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=created_score_snapshots; `db_column`: A=None vs B='created_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |

- **Meta A:** `ordering=['-created_at', '-id']`, `db_table=ranking_table('score_snapshot')`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='"ranking"."score_snapshot"'`, `constraints=1`, `indexes=4`

### task_management.`RankingAuditLog`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/ranking.py:L225-L239` | DB Table: `"ranking"."ranking_audit_log"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/ranking.py:L301-L327` | DB Table: `"ranking"."ranking_audit_log"` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `action` | **`CharField`** (L226); max_length=`50`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L303); max_length=`50`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `entity_type` | **`CharField`** (L227); max_length=`50`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L304); max_length=`50`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | Identical | None |
| `entity_id` | **`BigIntegerField`** (L228); null=`False`, blank=`False`, default=`None` | **`BigIntegerField`** (L305); null=`False`, blank=`False`, default=`None`; index=Meta index (1) | Identical | None |
| `actor` | **`ForeignKey`** (L229); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L306); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'ranking_audit_logs'`; null=`True`, blank=`True`, default=`None`; index=Meta index (1); db_column=`'actor_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=ranking_audit_logs; `db_index`: A=None vs B=False; `db_column`: A=None vs B='actor_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `old_value` | **`JSONField`** (L230); null=`False`, blank=`True`, default=`dict` | **`JSONField`** (L315); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True; `default`: A=dict vs B=None | Nullability/default migration & serializer impact |
| `new_value` | **`JSONField`** (L231); null=`False`, blank=`True`, default=`dict` | **`JSONField`** (L316); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True; `default`: A=dict vs B=None | Nullability/default migration & serializer impact |
| `reason` | **`TextField`** (L232); null=`False`, blank=`True`, default=`None` | **`TextField`** (L317); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `occurred_at` | **`DateTimeField`** (L233); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L318); null=`False`, blank=`True`, default=`auto_now_add=True`; index=Meta index (1) | Identical | None |

- **Meta A:** `ordering=['-occurred_at', '-id']`, `db_table=ranking_table('ranking_audit_log')`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['-occurred_at']`, `db_table='"ranking"."ranking_audit_log"'`, `constraints=0`, `indexes=3`

### task_management.`Submission`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/reviews.py:L15-L33` | DB Table: `task_management_submission` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/submission.py:L24-L62` | DB Table: `submission` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `deliverable` | **`ForeignKey`** (L19); target=`Deliverable`; on_delete=`PROTECT`; related_name=`'submissions'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L25); target=`'task_management.Deliverable'`; on_delete=`PROTECT`; related_name=`'submissions'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `target`: A=deliverable vs B=task_management.deliverable; `db_index`: A=None vs B=False | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `submission_number` | **`PositiveSmallIntegerField`** (L20); null=`False`, blank=`False`, default=`None` | **`SmallIntegerField`** (L31); null=`False`, blank=`False`, default=`None` | `type`: A=PositiveSmallIntegerField vs B=SmallIntegerField | Column type / validation mismatch |
| `is_complete` | **`BooleanField`** (L21); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L32); null=`False`, blank=`True`, default=`False` | Identical | None |
| `submitted_by` | **`ForeignKey`** (L22); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L33); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'submissions'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'submitted_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=submissions; `db_column`: A=None vs B='submitted_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `submitted_at` | **`DateTimeField`** (L23); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L41); null=`False`, blank=`True`, default=`auto_now_add=True`; index=Meta index (1) | Identical | None |
| `submission_note` | **`TextField`** (L24); null=`False`, blank=`True`, default=`None` | **`TextField`** (L42); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |

- **Meta A:** `ordering=['deliverable_id', 'submission_number']`, `db_table=default`, `constraints=2`, `indexes=0`
- **Meta B:** `ordering=['deliverable', 'submission_number']`, `db_table='submission'`, `constraints=2`, `indexes=2`

### task_management.`SubmissionEvidence`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/reviews.py:L36-L47` | DB Table: `task_management_submissionevidence` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/submission.py:L65-L98` | DB Table: `submission_evidence` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `submission` | **`ForeignKey`** (L37); target=`Submission`; on_delete=`CASCADE`; related_name=`'evidence'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L66); target=`Submission`; on_delete=`CASCADE`; related_name=`'evidence'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `db_index`: A=None vs B=False | Schema constraint / indexing / column naming impact |
| `url` | **`URLField`** (L38); max_length=`500`; null=`False`, blank=`False`, default=`None` | **`URLField`** (L72); max_length=`500`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `label` | **`CharField`** (L39); max_length=`255`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L73); max_length=`255`; null=`False`, blank=`True`, default=`''` | `default`: A=None vs B='' | Nullability/default migration & serializer impact |
| `link_type` | **`CharField`** (L40); max_length=`10`; null=`False`, blank=`False`, default=`EvidenceType.DRIVE`; choices=[`drive` (DRIVE), `github` (GITHUB), `cad` (CAD), `report` (REPORT), `other` (OTHER)] | **`CharField`** (L74); max_length=`20`; null=`False`, blank=`False`, default=`EvidenceLinkType.DRIVE`; choices=[`drive` (DRIVE), `github` (GITHUB), `cad` (CAD), `report` (REPORT), `other` (OTHER)] | `default`: A=EvidenceType.DRIVE vs B=EvidenceLinkType.DRIVE; `max_length`: A=10 vs B=20 | Nullability/default migration & serializer impact; Storage size / precision difference |
| `uploaded_by` | **`ForeignKey`** (L41); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L77); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'uploaded_evidence'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'uploaded_by_id'` | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=uploaded_evidence; `db_column`: A=None vs B='uploaded_by_id' | Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `created_at` | **`DateTimeField`** (L42); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L85); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=['submission_id', 'id']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['submission', 'created_at']`, `db_table='submission_evidence'`, `constraints=1`, `indexes=1`

### task_management.`Review`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/reviews.py:L50-L63` | DB Table: `task_management_review` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/submission.py:L101-L131` | DB Table: `review` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `submission` | **`OneToOneField`** (L53); target=`Submission`; on_delete=`PROTECT`; related_name=`'review'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | **`ForeignKey`** (L102); target=`Submission`; on_delete=`PROTECT`; related_name=`'reviews'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `type`: A=OneToOneField vs B=ForeignKey; `related_name`: A=review vs B=reviews; `db_index`: A=None vs B=False | Column type / validation mismatch; Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `reviewer` | **`ForeignKey`** (L54); target=`MEMBER`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | **`ForeignKey`** (L108); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'reviews'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=reviews | Relationship / ORM reverse accessor / deletion impact |
| `decision` | **`CharField`** (L55); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`validated` (VALIDATED), `revision_requested` (REVISION_REQUESTED)] | **`CharField`** (L115); max_length=`25`; null=`False`, blank=`False`, default=`None` | `max_length`: A=20 vs B=25; `choices`: A=`validated` (VALIDATED), `revision_requested` (REVISION_REQUESTED) vs B=None | Storage size / precision difference; Enum/state machine divergence |
| `reviewed_at` | **`DateTimeField`** (L56); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L116); null=`False`, blank=`True`, default=`auto_now_add=True`; index=Meta index (1) | Identical | None |
| `review_note` | **`TextField`** (L57); null=`False`, blank=`True`, default=`None` | **`TextField`** (L117); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |

- **Meta A:** `ordering=['-reviewed_at', '-id']`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='review'`, `constraints=2`, `indexes=2`

### task_management.`ReviewRevisionRequest`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/reviews.py:L66-L84` | DB Table: `task_management_reviewrevisionrequest` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/submission.py:L134-L165` | DB Table: `review_revision_request` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `review` | **`OneToOneField`** (L69); target=`Review`; on_delete=`CASCADE`; related_name=`'revision'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | **`ForeignKey`** (L135); target=`Review`; on_delete=`CASCADE`; related_name=`'revision_requests'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `type`: A=OneToOneField vs B=ForeignKey; `related_name`: A=revision vs B=revision_requests; `db_index`: A=None vs B=False | Column type / validation mismatch; Relationship / ORM reverse accessor / deletion impact; Schema constraint / indexing / column naming impact |
| `severity` | **`CharField`** (L70); max_length=`10`; null=`False`, blank=`False`, default=`None`; choices=[`minor` (MINOR), `moderate` (MODERATE), `major` (MAJOR), `critical` (CRITICAL)] | **`CharField`** (L141); max_length=`10`; null=`False`, blank=`False`, default=`None`; choices=[`minor` (MINOR), `moderate` (MODERATE), `major` (MAJOR), `critical` (CRITICAL)] | Identical | None |
| `issues_summary` | **`TextField`** (L71); null=`False`, blank=`False`, default=`None` | **`TextField`** (L142); null=`False`, blank=`False`, default=`None` | Identical | None |
| `is_attributable` | **`BooleanField`** (L72); null=`False`, blank=`True`, default=`True` | **`BooleanField`** (L143); null=`False`, blank=`True`, default=`True` | Identical | None |
| `attribution_reason` | **`TextField`** (L73); null=`False`, blank=`True`, default=`None` | **`TextField`** (L144); null=`True`, blank=`True`, default=`None` | `null`: A=False vs B=True | Nullability/default migration & serializer impact |
| `created_at` | **`DateTimeField`** (L74); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L145); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='review_revision_request'`, `constraints=3`, `indexes=1`

### task_management.`FirstCompleteSubmissionSnapshot`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/reviews.py:L87-L98` | DB Table: `task_management_firstcompletesubmissionsnapshot` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/submission.py:L168-L184` | DB Table: `first_complete_submission_snapshot` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `deliverable` | **`OneToOneField`** (L90); target=`Deliverable`; on_delete=`PROTECT`; related_name=`'first_complete'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | **`OneToOneField`** (L169); target=`'task_management.Deliverable'`; on_delete=`PROTECT`; related_name=`'fcss'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | `target`: A=deliverable vs B=task_management.deliverable; `related_name`: A=first_complete vs B=fcss | Relationship / ORM reverse accessor / deletion impact |
| `submission` | **`OneToOneField`** (L91); target=`Submission`; on_delete=`PROTECT`; related_name=`'+'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | **`OneToOneField`** (L174); target=`Submission`; on_delete=`PROTECT`; related_name=`'fcss'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | `related_name`: A=+ vs B=fcss | Relationship / ORM reverse accessor / deletion impact |
| `first_submitted_at` | **`DateTimeField`** (L92); null=`False`, blank=`False`, default=`None` | **`DateTimeField`** (L179); null=`False`, blank=`False`, default=`None` | Identical | None |
| `member_count` | **`PositiveSmallIntegerField`** (L93); null=`False`, blank=`False`, default=`None` | **`SmallIntegerField`** (L180); null=`False`, blank=`False`, default=`None` | `type`: A=PositiveSmallIntegerField vs B=SmallIntegerField | Column type / validation mismatch |
| `snapshotted_at` | **`DateTimeField`** (L94); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L181); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='first_complete_submission_snapshot'`, `constraints=0`, `indexes=0`

### task_management.`FcssMember`

- **Classification:** Significantly diverged
- **Project A:** `apps/task_management/models/reviews.py:L101-L108` | DB Table: `task_management_fcssmember` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
- **Project B:** `apps/task_management/models/submission.py:L187-L207` | DB Table: `fcss_member` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `snapshot` | **`ForeignKey`** (L102); target=`FirstCompleteSubmissionSnapshot`; on_delete=`CASCADE`; related_name=`'members'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L188); target=`FirstCompleteSubmissionSnapshot`; on_delete=`CASCADE`; related_name=`'members'`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | `db_index`: A=None vs B=False | Schema constraint / indexing / column naming impact |
| `member` | **`ForeignKey`** (L103); target=`MEMBER`; on_delete=`PROTECT`; related_name=`'+'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | **`ForeignKey`** (L194); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'fcss_entries'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | `target`: A=member vs B=members.member; `related_name`: A=+ vs B=fcss_entries | Relationship / ORM reverse accessor / deletion impact |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='fcss_member'`, `constraints=1`, `indexes=1`

### task_management.`BlockerResolution` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/task_management/models/blocker.py:L175-L199` | DB Table: `blocker_resolution` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `blocker` | *(missing)* | **`OneToOneField`** (L176); target=`Blocker`; on_delete=`CASCADE`; related_name=`'resolution'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `resolved_by` | *(missing)* | **`ForeignKey`** (L179); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'blocker_resolutions'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'resolved_by_id'` | Project B only | Field absent from Project A schema |
| `resolution_note` | *(missing)* | **`TextField`** (L187); null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `resolved_at` | *(missing)* | **`DateTimeField`** (L188); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |
| `related_blocker` | *(missing)* | **`ForeignKey`** (L189); target=`Blocker`; on_delete=`SET_NULL`; related_name=`'related_resolutions'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'related_blocker_id'` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='blocker_resolution'`, `constraints=0`, `indexes=0`

### task_management.`DependencyMilestoneRelease` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/task_management/models/dependency.py:L346-L368` | DB Table: `dependency_milestone_release` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `dependency_link` | *(missing)* | **`OneToOneField`** (L347); target=`DependencyLink`; on_delete=`CASCADE`; related_name=`'milestone_release'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `milestone` | *(missing)* | **`ForeignKey`** (L352); target=`'task_management.Milestone'`; on_delete=`PROTECT`; related_name=`'milestone_releases'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `verified_at` | *(missing)* | **`DateTimeField`** (L357); null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `verified_by` | *(missing)* | **`ForeignKey`** (L358); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'verified_milestone_releases'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; db_column=`'verified_by_id'` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table='dependency_milestone_release'`, `constraints=0`, `indexes=0`

## App: `tasks`

### tasks.`Task`

- **Classification:** Significantly diverged
- **Project A:** `apps/tasks/models.py:L49-L159` | DB Table: `tasks_task` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `clean, save, reference, __str__`
- **Project B:** `apps/tasks/models.py:L25-L70` | DB Table: `tasks_task` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `clean, __str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `project` | **`ForeignKey`** (L50); target=`'projects.Project'`; on_delete=`PROTECT`; related_name=`'tasks'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('project') | **`ForeignKey`** (L26); target=`'projects.Project'`; on_delete=`PROTECT`; related_name=`'tasks'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `parent_task` | **`ForeignKey`** (L54); target=`'self'`; on_delete=`CASCADE`; related_name=`'subtasks'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('parent task') | **`ForeignKey`** (L30); target=`'self'`; on_delete=`CASCADE`; related_name=`'subtasks'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `subsystem` | **`ForeignKey`** (L59); target=`'subsystems.Subsystem'`; on_delete=`PROTECT`; related_name=`'tasks'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('subsystem') | **`ForeignKey`** (L34); target=`'subsystems.Subsystem'`; on_delete=`PROTECT`; related_name=`'tasks'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `department` | **`ForeignKey`** (L65); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'department_tasks'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('department') | *(missing)* | Project A only | Field absent from Project B schema |
| `lifecycle_step` | **`ForeignKey`** (L69); target=`'subsystems.LifecycleStep'`; on_delete=`PROTECT`; related_name=`'tasks'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('lifecycle step') | **`ForeignKey`** (L39); target=`'subsystems.LifecycleStep'`; on_delete=`PROTECT`; related_name=`'tasks'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `number` | **`PositiveIntegerField`** (L74); null=`True`, blank=`True`, default=`None`; editable=`False` | *(missing)* | Project A only | Field absent from Project B schema |
| `title` | **`CharField`** (L75); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L43); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `description` | **`TextField`** (L76); null=`False`, blank=`True`, default=`None` | **`TextField`** (L44); null=`False`, blank=`True`, default=`None` | Identical | None |
| `status` | **`CharField`** (L77); max_length=`20`; null=`False`, blank=`False`, default=`TaskStatus.PLANNED`; choices=[`planned` (PLANNED), `in_progress` (IN_PROGRESS), `submitted` (SUBMITTED), `needs_revision` (NEEDS_REVISION), `validated` (VALIDATED)]; index=Meta index (1) | **`CharField`** (L45); max_length=`20`; null=`False`, blank=`False`, default=`TaskStatus.TODO`; choices=[`todo` (TODO), `in_progress` (IN_PROGRESS), `blocked` (BLOCKED), `done` (DONE)]; index=Meta index (1) | `default`: A=TaskStatus.PLANNED vs B=TaskStatus.TODO; `choices`: A=`planned` (PLANNED), `in_progress` (IN_PROGRESS), `submitted` (SUBMITTED), `needs_revision` (NEEDS_REVISION), `validated` (VALIDATED) vs B=`todo` (TODO), `in_progress` (IN_PROGRESS), `blocked` (BLOCKED), `done` (DONE) | Nullability/default migration & serializer impact; Enum/state machine divergence |
| `progress` | **`PositiveSmallIntegerField`** (L80); null=`False`, blank=`False`, default=`0` | *(missing)* | Project A only | Field absent from Project B schema |
| `current_phase` | **`CharField`** (L81); max_length=`150`; null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `next_step` | **`CharField`** (L82); max_length=`255`; null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `priority` | **`CharField`** (L83); max_length=`10`; null=`True`, blank=`True`, default=`None`; choices=[`low` (LOW), `medium` (MEDIUM), `high` (HIGH)] | **`CharField`** (L46); max_length=`10`; null=`True`, blank=`True`, default=`None`; choices=[`low` (LOW), `medium` (MEDIUM), `high` (HIGH)] | Identical | None |
| `points` | **`PositiveSmallIntegerField`** (L86); null=`True`, blank=`True`, default=`None`; choices=[ROUTINE=(1, _('Routine')), IMPORTANT=(2, pgettext_lazy('task points', 'Important')), COMPLEX=(3, pgettext_lazy('task points', 'Complex')), CRITICAL=(4, pgettext_lazy('task points', 'Critical')), PROJECT_CRITICAL=(5, pgettext_lazy('task points', 'Project-critical'))] | *(missing)* | Project A only | Field absent from Project B schema |
| `start_date` | **`DateField`** (L87); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `due_date` | **`DateField`** (L88); null=`True`, blank=`True`, default=`None`; index=Meta index (1) | **`DateField`** (L47); null=`True`, blank=`True`, default=`None`; index=Meta index (1) | Identical | None |
| `initial_due_date` | **`DateField`** (L90); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `deliverable` | **`TextField`** (L91); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `success_criteria` | **`TextField`** (L92); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `actual_deliverable` | **`TextField`** (L93); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `quality_mark` | **`PositiveSmallIntegerField`** (L94); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `started_at` | **`DateTimeField`** (L95); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `submitted_at` | **`DateTimeField`** (L96); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `validated_at` | **`DateTimeField`** (L97); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `validated_by` | **`ForeignKey`** (L98); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'validated_tasks'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('validated by') | *(missing)* | Project A only | Field absent from Project B schema |
| `scored` | **`BooleanField`** (L104); null=`False`, blank=`True`, default=`True` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_by` | **`ForeignKey`** (L105); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'created_tasks'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('created by') | **`ForeignKey`** (L48); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'created_tasks'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `created_at` | **`DateTimeField`** (L109); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L52); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L110); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L53); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=5`, `indexes=2`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=2`

### tasks.`TaskAssignee`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/tasks/models.py:L162-L183` | DB Table: `tasks_taskassignee` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/tasks/models.py:L73-L92` | DB Table: `tasks_taskassignee` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `task` | **`ForeignKey`** (L163); target=`Task`; on_delete=`CASCADE`; related_name=`'assignees'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('task') | **`ForeignKey`** (L74); target=`Task`; on_delete=`CASCADE`; related_name=`'assignees'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `member` | **`ForeignKey`** (L164); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'task_assignments'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | **`ForeignKey`** (L75); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'task_assignments'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `is_primary` | **`BooleanField`** (L168); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L79); null=`False`, blank=`True`, default=`False` | Identical | None |
| `created_at` | **`DateTimeField`** (L169); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L80); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=0`

### tasks.`TaskComment`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/tasks/models.py:L186-L200` | DB Table: `tasks_taskcomment` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/tasks/models.py:L95-L107` | DB Table: `tasks_taskcomment` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `task` | **`ForeignKey`** (L187); target=`Task`; on_delete=`CASCADE`; related_name=`'comments'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('task') | **`ForeignKey`** (L96); target=`Task`; on_delete=`CASCADE`; related_name=`'comments'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `author` | **`ForeignKey`** (L188); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'task_comments'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('author') | **`ForeignKey`** (L97); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'task_comments'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `content` | **`TextField`** (L191); null=`False`, blank=`False`, default=`None` | **`TextField`** (L100); null=`False`, blank=`False`, default=`None` | Identical | None |
| `created_at` | **`DateTimeField`** (L192); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L101); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=['created_at']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['created_at']`, `db_table=default`, `constraints=0`, `indexes=0`

### tasks.`TaskLink`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/tasks/models.py:L203-L223` | DB Table: `tasks_tasklink` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/tasks/models.py:L110-L126` | DB Table: `tasks_tasklink` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `task` | **`ForeignKey`** (L204); target=`Task`; on_delete=`CASCADE`; related_name=`'links'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1); verbose_name=_('task') | **`ForeignKey`** (L111); target=`Task`; on_delete=`CASCADE`; related_name=`'links'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `url` | **`URLField`** (L205); max_length=`500`; null=`False`, blank=`False`, default=`None` | **`URLField`** (L112); max_length=`500`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `label` | **`CharField`** (L206); max_length=`255`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L113); max_length=`255`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `link_type` | **`CharField`** (L207); max_length=`20`; null=`False`, blank=`False`, default=`TaskLinkType.OTHER`; choices=[`drive` (DRIVE), `github` (GITHUB), `cad` (CAD), `report` (REPORT), `other` (OTHER)] | **`CharField`** (L114); max_length=`20`; null=`False`, blank=`False`, default=`TaskLinkType.OTHER`; choices=[`drive` (DRIVE), `github` (GITHUB), `cad` (CAD), `report` (REPORT), `other` (OTHER)] | Identical | None |
| `added_by` | **`ForeignKey`** (L210); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'task_links'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('added by') | **`ForeignKey`** (L115); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'task_links'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `created_at` | **`DateTimeField`** (L213); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L118); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=1`

### tasks.`Blocker` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/tasks/models.py:L258-L299` | DB Table: `tasks_blocker` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `task` | **`ForeignKey`** (L259); target=`Task`; on_delete=`CASCADE`; related_name=`'blockers'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('task') | *(missing)* | Project A only | Field absent from Project B schema |
| `description` | **`TextField`** (L260); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `origin` | **`CharField`** (L261); max_length=`20`; null=`False`, blank=`False`, default=`BlockerOrigin.OTHER`; choices=[`technical` (TECHNICAL), `supplier` (SUPPLIER), `financial` (FINANCIAL), `organisation` (ORGANISATION), `other` (OTHER)] | *(missing)* | Project A only | Field absent from Project B schema |
| `severity` | **`CharField`** (L262); max_length=`10`; null=`False`, blank=`False`, default=`BlockerSeverity.MEDIUM`; choices=[`low` (LOW), `medium` (MEDIUM), `high` (HIGH), `critical` (CRITICAL)] | *(missing)* | Project A only | Field absent from Project B schema |
| `dependency` | **`TextField`** (L265); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `required_action` | **`TextField`** (L266); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `responsible` | **`ForeignKey`** (L267); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'blockers_to_solve'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('responsible for solving it') | *(missing)* | Project A only | Field absent from Project B schema |
| `responsible_unit` | **`ForeignKey`** (L271); target=`'members.OrgUnit'`; on_delete=`SET_NULL`; related_name=`'blockers'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('responsible unit') | *(missing)* | Project A only | Field absent from Project B schema |
| `known_since` | **`DateField`** (L276); null=`False`, blank=`False`, default=`timezone.localdate` | *(missing)* | Project A only | Field absent from Project B schema |
| `is_late` | **`BooleanField`** (L277); null=`False`, blank=`True`, default=`False` | *(missing)* | Project A only | Field absent from Project B schema |
| `reported_by` | **`ForeignKey`** (L278); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'reported_blockers'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('reported by') | *(missing)* | Project A only | Field absent from Project B schema |
| `reported_at` | **`DateTimeField`** (L282); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L283); max_length=`10`; null=`False`, blank=`False`, default=`BlockerStatus.OPEN`; choices=[`open` (OPEN), `validated` (VALIDATED), `rejected` (REJECTED), `resolved` (RESOLVED)]; index=Meta index (1) | *(missing)* | Project A only | Field absent from Project B schema |
| `decided_by` | **`ForeignKey`** (L284); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'decided_blockers'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('validated or rejected by') | *(missing)* | Project A only | Field absent from Project B schema |
| `decided_at` | **`DateTimeField`** (L288); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `decision_note` | **`TextField`** (L289); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `resolved_at` | **`DateTimeField`** (L290); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `resolution` | **`TextField`** (L291); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### tasks.`TaskEvent` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/tasks/models.py:L322-L339` | DB Table: `tasks_taskevent` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `task` | **`ForeignKey`** (L323); target=`Task`; on_delete=`CASCADE`; related_name=`'events'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1); verbose_name=_('task') | *(missing)* | Project A only | Field absent from Project B schema |
| `kind` | **`CharField`** (L324); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`created` (CREATED), `started` (STARTED), `submitted` (SUBMITTED), `validated` (VALIDATED), `revision` (REVISION), `estimated` (ESTIMATED), `deadline_moved` (DEADLINE_MOVED), `blocker_declared` (BLOCKER_DECLARED), `blocker_validated` (BLOCKER_VALIDATED), `blocker_rejected` (BLOCKER_REJECTED), `blocker_resolved` (BLOCKER_RESOLVED), `commented` (COMMENTED), `link_added` (LINK_ADDED), `progress` (PROGRESS)] | *(missing)* | Project A only | Field absent from Project B schema |
| `actor` | **`ForeignKey`** (L325); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'task_events'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('actor') | *(missing)* | Project A only | Field absent from Project B schema |
| `data` | **`JSONField`** (L329); null=`False`, blank=`True`, default=`dict` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L330); null=`False`, blank=`True`, default=`auto_now_add=True`; index=Meta index (1) | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['created_at', 'id']`, `db_table=default`, `constraints=0`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

## App: `ranking`

### ranking.`ContributionPoint` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/ranking/models.py:L22-L57` | DB Table: `ranking_contributionpoint` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `member` | **`ForeignKey`** (L25); target=`'members.Member'`; on_delete=`CASCADE`; related_name=`'contribution_points'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | *(missing)* | Project A only | Field absent from Project B schema |
| `points` | **`PositiveSmallIntegerField`** (L28); null=`False`, blank=`False`, default=`None`; validators=`[MinValueValidator(1), MaxValueValidator(3)]`; help_text=_('1: small help or idea; 2: significant help or knowledge shared; 3: major help or initiative.') | *(missing)* | Project A only | Field absent from Project B schema |
| `description` | **`TextField`** (L32); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `occurred_on` | **`DateField`** (L33); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `proposed_by` | **`ForeignKey`** (L34); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('proposed by') | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L37); max_length=`20`; null=`False`, blank=`False`, default=`ContributionStatus.PROPOSED`; choices=[`proposed` (PROPOSED), `validated` (VALIDATED), `rejected` (REJECTED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `decided_by` | **`ForeignKey`** (L40); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('decided by') | *(missing)* | Project A only | Field absent from Project B schema |
| `decided_at` | **`DateTimeField`** (L44); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `decision_note` | **`TextField`** (L45); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L46); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['-occurred_on', '-created_at']`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### ranking.`MonthlyAssessment` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/ranking/models.py:L60-L110` | DB Table: `ranking_monthlyassessment` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `member` | **`ForeignKey`** (L64); target=`'members.Member'`; on_delete=`CASCADE`; related_name=`'monthly_assessments'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | *(missing)* | Project A only | Field absent from Project B schema |
| `month` | **`DateField`** (L67); null=`False`, blank=`False`, default=`None`; help_text=_('Its first day.') | *(missing)* | Project A only | Field absent from Project B schema |
| `communication_mark` | **`PositiveSmallIntegerField`** (L68); null=`True`, blank=`True`, default=`None`; validators=`MARK` | *(missing)* | Project A only | Field absent from Project B schema |
| `workshop_mark` | **`PositiveSmallIntegerField`** (L71); null=`True`, blank=`True`, default=`None`; validators=`MARK` | *(missing)* | Project A only | Field absent from Project B schema |
| `workshop_na_reason` | **`CharField`** (L74); max_length=`255`; null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `events_mark` | **`PositiveSmallIntegerField`** (L75); null=`True`, blank=`True`, default=`None`; validators=`MARK` | *(missing)* | Project A only | Field absent from Project B schema |
| `events_na_reason` | **`CharField`** (L78); max_length=`255`; null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `logistics_mark` | **`PositiveSmallIntegerField`** (L79); null=`True`, blank=`True`, default=`None`; validators=`MARK` | *(missing)* | Project A only | Field absent from Project B schema |
| `effort_mark` | **`PositiveSmallIntegerField`** (L82); null=`True`, blank=`True`, default=`None`; validators=`MARK` | *(missing)* | Project A only | Field absent from Project B schema |
| `effort_evidence` | **`TextField`** (L85); null=`False`, blank=`True`, default=`None`; help_text=_('Dates and hours: without them, the mark is 2 at most.') | *(missing)* | Project A only | Field absent from Project B schema |
| `excused_weeks` | **`DecimalField`** (L88); precision=`(3, 1)`; null=`False`, blank=`False`, default=`0`; validators=`[MinValueValidator(0), MaxValueValidator(5)]`; help_text=_('Exams, illness, family emergency, official mission: they lower the expected load.') | *(missing)* | Project A only | Field absent from Project B schema |
| `no_work_available` | **`BooleanField`** (L93); null=`False`, blank=`True`, default=`False`; help_text=_('The member asked for more work and none was given: the expected load is what they were given.') | *(missing)* | Project A only | Field absent from Project B schema |
| `note` | **`TextField`** (L97); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `assessed_by` | **`ForeignKey`** (L98); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('assessed by') | *(missing)* | Project A only | Field absent from Project B schema |
| `updated_at` | **`DateTimeField`** (L101); null=`False`, blank=`True`, default=`auto_now=True` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['-month']`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### ranking.`RankingPublication` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/ranking/models.py:L113-L128` | DB Table: `ranking_rankingpublication` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `month` | **`DateField`** (L116); null=`False`, blank=`False`, default=`None`; unique=`True`; help_text=_('Its first day.') | *(missing)* | Project A only | Field absent from Project B schema |
| `published_by` | **`ForeignKey`** (L117); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('published by') | *(missing)* | Project A only | Field absent from Project B schema |
| `published_at` | **`DateTimeField`** (L120); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['-month']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### ranking.`MonthlyScore` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/ranking/models.py:L139-L169` | DB Table: `ranking_monthlyscore` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `publication` | **`ForeignKey`** (L142); target=`RankingPublication`; on_delete=`CASCADE`; related_name=`'scores'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('published ranking') | *(missing)* | Project A only | Field absent from Project B schema |
| `member` | **`ForeignKey`** (L145); target=`'members.Member'`; on_delete=`CASCADE`; related_name=`'monthly_scores'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | *(missing)* | Project A only | Field absent from Project B schema |
| `delivery` | **`FloatField`** (L148); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `performance` | **`FloatField`** (L149); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `load` | **`FloatField`** (L150); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `presence` | **`FloatField`** (L151); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `reliability` | **`FloatField`** (L152); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `team` | **`FloatField`** (L153); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `final` | **`FloatField`** (L154); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `provisional` | **`BooleanField`** (L155); null=`False`, blank=`True`, default=`False` | *(missing)* | Project A only | Field absent from Project B schema |
| `ranking_score` | **`FloatField`** (L156); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `category` | **`CharField`** (L157); max_length=`1`; null=`False`, blank=`True`, default=`None`; choices=[`A` (A), `B` (B), `C` (C), `D` (D), `E` (E)] | *(missing)* | Project A only | Field absent from Project B schema |
| `rank` | **`PositiveIntegerField`** (L158); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `details` | **`JSONField`** (L159); null=`False`, blank=`True`, default=`dict` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['rank', 'member__first_name']`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

