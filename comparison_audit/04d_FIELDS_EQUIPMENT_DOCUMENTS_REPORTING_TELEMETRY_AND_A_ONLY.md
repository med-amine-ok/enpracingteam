# 04D — Field-Level Database Comparison: Equipment, Documents, Reporting, Telemetry & Project A Exclusive Apps

> **Apps covered:** `equipment`, `documents`, `reporting`, `telemetry`, `meetings`, `discipline`, `engagement`, `assistant`.
> **Convention:** Every explicit field on every model is listed with all applicable attributes (`type`, `null`, `blank`, `default`, `unique`, `PK`, `choices`, `max_length`, `precision`, `target`, `on_delete`, `related_name`, `index`, `help_text`, `validators`, `db_column`, `upload_to`, `editable`, `GENERATED`, `verbose_name`). Implicit `id` (`BigAutoField`, PK) is noted whenever no custom `primary_key=True` field is declared. On `members.Member`, inherited fields from `AbstractBaseUser` (`password`, `last_login`) and `PermissionsMixin` (`is_superuser`, `groups`, `user_permissions`) are also documented.

## App: `equipment`

### equipment.`Equipment`

- **Classification:** Significantly diverged
- **Project A:** `apps/equipment/models.py:L61-L94` | DB Table: `equipment_equipment` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/equipment/models.py:L22-L48` | DB Table: `equipment_equipment` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `name` | **`CharField`** (L62); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L23); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `category` | **`CharField`** (L63); max_length=`150`; null=`False`, blank=`False`, default=`EquipmentCategory.OTHER`; choices=[`machine` (MACHINE), `power_tool` (POWER_TOOL), `hand_tool` (HAND_TOOL), `measuring` (MEASURING), `electronics` (ELECTRONICS), `safety` (SAFETY), `other` (OTHER)]; index=Meta index (1) | **`CharField`** (L24); max_length=`150`; null=`False`, blank=`True`, default=`None`; index=Meta index (1) | `blank`: A=False vs B=True; `default`: A=EquipmentCategory.OTHER vs B=None; `choices`: A=`machine` (MACHINE), `power_tool` (POWER_TOOL), `hand_tool` (HAND_TOOL), `measuring` (MEASURING), `electronics` (ELECTRONICS), `safety` (SAFETY), `other` (OTHER) vs B=None | Nullability/default migration & serializer impact; Enum/state machine divergence |
| `status` | **`CharField`** (L66); max_length=`20`; null=`False`, blank=`False`, default=`EquipmentStatus.AVAILABLE`; choices=[`available` (AVAILABLE), `borrowed` (BORROWED), `maintenance` (MAINTENANCE), `out_of_service` (OUT_OF_SERVICE)]; index=Meta index (1) | **`CharField`** (L25); max_length=`20`; null=`False`, blank=`False`, default=`EquipmentStatus.AVAILABLE`; choices=[`available` (AVAILABLE), `borrowed` (BORROWED), `maintenance` (MAINTENANCE), `reserved` (RESERVED), `out_of_service` (OUT_OF_SERVICE)]; index=Meta index (1) | `choices`: A=`available` (AVAILABLE), `borrowed` (BORROWED), `maintenance` (MAINTENANCE), `out_of_service` (OUT_OF_SERVICE) vs B=`available` (AVAILABLE), `borrowed` (BORROWED), `maintenance` (MAINTENANCE), `reserved` (RESERVED), `out_of_service` (OUT_OF_SERVICE) | Enum/state machine divergence |
| `location` | **`CharField`** (L69); max_length=`255`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L26); max_length=`255`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `description` | **`TextField`** (L70); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `requires_certification` | **`BooleanField`** (L71); null=`False`, blank=`True`, default=`False`; help_text=_('Only the members certified by the workshop lead may reserve or borrow it.') | *(missing)* | Project A only | Field absent from Project B schema |
| `loanable` | **`BooleanField`** (L75); null=`False`, blank=`True`, default=`True`; help_text=_('Members may ask to borrow it.') | *(missing)* | Project A only | Field absent from Project B schema |
| `purchased_at` | **`DateField`** (L78); null=`True`, blank=`True`, default=`None` | **`DateField`** (L27); null=`True`, blank=`True`, default=`None` | Identical | None |
| `last_maintenance_at` | **`DateField`** (L79); null=`True`, blank=`True`, default=`None` | **`DateField`** (L37); null=`True`, blank=`True`, default=`None` | Identical | None |
| `created_at` | **`DateTimeField`** (L80); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L38); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L81); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L39); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |
| `reference` | *(missing)* | **`CharField`** (L28); max_length=`150`; null=`False`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `borrowed_by` | *(missing)* | **`ForeignKey`** (L29); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'borrowed_equipment'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `borrowed_until` | *(missing)* | **`DateField`** (L36); null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=['name']`, `db_table=default`, `constraints=0`, `indexes=2`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=2`

### equipment.`EquipmentCertification` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/equipment/models.py:L97-L131` | DB Table: `equipment_equipmentcertification` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `equipment` | **`ForeignKey`** (L100); target=`Equipment`; on_delete=`CASCADE`; related_name=`'certifications'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('equipment') | *(missing)* | Project A only | Field absent from Project B schema |
| `member` | **`ForeignKey`** (L103); target=`'members.Member'`; on_delete=`CASCADE`; related_name=`'equipment_certifications'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | *(missing)* | Project A only | Field absent from Project B schema |
| `granted_by` | **`ForeignKey`** (L107); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('granted by') | *(missing)* | Project A only | Field absent from Project B schema |
| `granted_at` | **`DateTimeField`** (L111); null=`False`, blank=`False`, default=`timezone.now` | *(missing)* | Project A only | Field absent from Project B schema |
| `note` | **`CharField`** (L112); max_length=`255`; null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `revoked_at` | **`DateTimeField`** (L113); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `revoked_by` | **`ForeignKey`** (L114); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('revoked by') | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['-granted_at']`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### equipment.`EquipmentReservation`

- **Classification:** Significantly diverged
- **Project A:** `apps/equipment/models.py:L134-L185` | DB Table: `equipment_equipmentreservation` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/equipment/models.py:L51-L87` | DB Table: `equipment_equipmentreservation` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `equipment` | **`ForeignKey`** (L135); target=`Equipment`; on_delete=`CASCADE`; related_name=`'reservations'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('equipment') | **`ForeignKey`** (L52); target=`Equipment`; on_delete=`CASCADE`; related_name=`'reservations'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `reserved_by` | **`ForeignKey`** (L138); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'equipment_reservations'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('reserved by') | **`ForeignKey`** (L53); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'equipment_reservations'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `reserved_from` | **`DateTimeField`** (L142); null=`False`, blank=`False`, default=`None` | **`DateTimeField`** (L56); null=`False`, blank=`False`, default=`None` | Identical | None |
| `reserved_to` | **`DateTimeField`** (L143); null=`False`, blank=`False`, default=`None` | **`DateTimeField`** (L57); null=`False`, blank=`False`, default=`None` | Identical | None |
| `purpose` | **`CharField`** (L144); max_length=`255`; null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L146); max_length=`20`; null=`False`, blank=`False`, default=`ReservationStatus.CONFIRMED`; choices=[`pending` (PENDING), `confirmed` (CONFIRMED), `cancelled` (CANCELLED), `completed` (COMPLETED)] | **`CharField`** (L58); max_length=`20`; null=`False`, blank=`False`, default=`ReservationStatus.PENDING`; choices=[`pending` (PENDING), `confirmed` (CONFIRMED), `cancelled` (CANCELLED), `completed` (COMPLETED)] | `default`: A=ReservationStatus.CONFIRMED vs B=ReservationStatus.PENDING | Nullability/default migration & serializer impact |
| `cancelled_by` | **`ForeignKey`** (L149); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('cancelled by') | *(missing)* | Project A only | Field absent from Project B schema |
| `cancelled_at` | **`DateTimeField`** (L153); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L154); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L59); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=['reserved_from']`, `db_table=default`, `constraints=2`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=0`

### equipment.`EquipmentLoan` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/equipment/models.py:L188-L232` | DB Table: `equipment_equipmentloan` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__, is_overdue`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `equipment` | **`ForeignKey`** (L191); target=`Equipment`; on_delete=`CASCADE`; related_name=`'loans'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('equipment') | *(missing)* | Project A only | Field absent from Project B schema |
| `borrower` | **`ForeignKey`** (L194); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'equipment_loans'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('borrower') | *(missing)* | Project A only | Field absent from Project B schema |
| `reason` | **`TextField`** (L197); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `due_date` | **`DateField`** (L198); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L199); max_length=`20`; null=`False`, blank=`False`, default=`LoanStatus.REQUESTED`; choices=[`requested` (REQUESTED), `refused` (REFUSED), `cancelled` (CANCELLED), `out` (OUT), `returned` (RETURNED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `requested_at` | **`DateTimeField`** (L200); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `decided_by` | **`ForeignKey`** (L201); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('decided by') | *(missing)* | Project A only | Field absent from Project B schema |
| `decided_at` | **`DateTimeField`** (L205); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `decision_note` | **`TextField`** (L206); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `returned_at` | **`DateTimeField`** (L207); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `received_by` | **`ForeignKey`** (L208); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('received by') | *(missing)* | Project A only | Field absent from Project B schema |
| `return_condition` | **`CharField`** (L212); max_length=`20`; null=`False`, blank=`True`, default=`None`; choices=[`good` (GOOD), `damaged` (DAMAGED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `return_note` | **`TextField`** (L215); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['-requested_at']`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### equipment.`EquipmentMaintenance`

- **Classification:** Equivalent with differences
- **Project A:** `apps/equipment/models.py:L235-L260` | DB Table: `equipment_equipmentmaintenance` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/equipment/models.py:L90-L108` | DB Table: `equipment_equipmentmaintenance` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `equipment` | **`ForeignKey`** (L236); target=`Equipment`; on_delete=`CASCADE`; related_name=`'maintenance_logs'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('equipment') | **`ForeignKey`** (L91); target=`Equipment`; on_delete=`CASCADE`; related_name=`'maintenance_logs'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `performed_by` | **`ForeignKey`** (L239); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'equipment_maintenance_performed'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('performed by') | **`ForeignKey`** (L92); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'equipment_maintenance_performed'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `performed_at` | **`DateTimeField`** (L244); null=`False`, blank=`False`, default=`timezone.now` | **`DateTimeField`** (L95); null=`False`, blank=`True`, default=`auto_now_add=True` | `default`: A=timezone.now vs B=None; `auto_now_add`: A=None vs B=True | Nullability/default migration & serializer impact |
| `description` | **`TextField`** (L245); null=`False`, blank=`True`, default=`None` | **`TextField`** (L96); null=`False`, blank=`True`, default=`None` | Identical | None |
| `cost` | **`DecimalField`** (L246); precision=`(12, 2)`; null=`True`, blank=`True`, default=`None` | **`DecimalField`** (L97); precision=`(12, 2)`; null=`True`, blank=`True`, default=`None` | Identical | None |
| `created_at` | **`DateTimeField`** (L247); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L98); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=['-performed_at']`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=0`

## App: `documents`

### documents.`Document`

- **Classification:** Significantly diverged
- **Project A:** `apps/documents/models.py:L68-L115` | DB Table: `documents_document` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/documents/models.py:L20-L47` | DB Table: `documents_document` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `title` | **`CharField`** (L69); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L21); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `description` | **`TextField`** (L70); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `type` | **`CharField`** (L71); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`cad` (CAD), `report` (REPORT), `technical_doc` (TECHNICAL_DOC), `drawing` (DRAWING), `admin` (ADMIN), `faq` (FAQ), `procedure` (PROCEDURE), `tutorial` (TUTORIAL), `media` (MEDIA), `other` (OTHER)]; index=Meta index (1) | **`CharField`** (L22); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`cad` (CAD), `report` (REPORT), `technical_doc` (TECHNICAL_DOC), `drawing` (DRAWING), `admin` (ADMIN), `faq` (FAQ)]; index=Meta index (1) | `choices`: A=`cad` (CAD), `report` (REPORT), `technical_doc` (TECHNICAL_DOC), `drawing` (DRAWING), `admin` (ADMIN), `faq` (FAQ), `procedure` (PROCEDURE), `tutorial` (TUTORIAL), `media` (MEDIA), `other` (OTHER) vs B=`cad` (CAD), `report` (REPORT), `technical_doc` (TECHNICAL_DOC), `drawing` (DRAWING), `admin` (ADMIN), `faq` (FAQ) | Enum/state machine divergence |
| `category` | **`CharField`** (L72); max_length=`30`; null=`False`, blank=`True`, default=`None`; choices=[`team_management` (TEAM_MANAGEMENT), `mechanical` (MECHANICAL), `electronics` (ELECTRONICS), `circuit_pcb` (CIRCUIT_PCB), `aerodynamics` (AERODYNAMICS), `software` (SOFTWARE), `manufacturing` (MANUFACTURING), `sponsoring` (SPONSORING), `competition` (COMPETITION), `administration` (ADMINISTRATION), `previous_projects` (PREVIOUS_PROJECTS)] | *(missing)* | Project A only | Field absent from Project B schema |
| `org_unit` | **`ForeignKey`** (L73); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'documents'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('organisational unit') | **`ForeignKey`** (L23); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'documents'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `project` | **`ForeignKey`** (L77); target=`'projects.Project'`; on_delete=`PROTECT`; related_name=`'documents'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('project') | *(missing)* | Project A only | Field absent from Project B schema |
| `subsystem` | **`ForeignKey`** (L81); target=`'subsystems.Subsystem'`; on_delete=`PROTECT`; related_name=`'documents'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('subsystem') | **`ForeignKey`** (L27); target=`'subsystems.Subsystem'`; on_delete=`PROTECT`; related_name=`'documents'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `season` | **`PositiveSmallIntegerField`** (L85); null=`False`, blank=`False`, default=`current_season`; index=Meta index (1); help_text=_('The year it starts: 2026 for 2026/2027.') | *(missing)* | Project A only | Field absent from Project B schema |
| `uploaded_by` | **`ForeignKey`** (L88); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'documents'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('uploaded by') | **`ForeignKey`** (L31); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'documents'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `status` | **`CharField`** (L92); max_length=`20`; null=`False`, blank=`False`, default=`DocumentStatus.DRAFT`; choices=[`draft` (DRAFT), `in_review` (IN_REVIEW), `approved` (APPROVED), `rejected` (REJECTED)]; index=Meta index (1) | **`CharField`** (L34); max_length=`20`; null=`False`, blank=`False`, default=`DocumentStatus.DRAFT`; choices=[`draft` (DRAFT), `in_review` (IN_REVIEW), `approved` (APPROVED), `rejected` (REJECTED)]; index=Meta index (1) | Identical | None |
| `current_version` | **`ForeignKey`** (L95); target=`'DocumentVersion'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; help_text=_('The latest approved version, which every member sees.'); verbose_name=_('current version') | *(missing)* | Project A only | Field absent from Project B schema |
| `drive_url` | **`URLField`** (L100); max_length=`500`; null=`False`, blank=`True`, default=`None` | **`URLField`** (L36); max_length=`500`; null=`False`, blank=`False`, default=`None` | `blank`: A=True vs B=False | Nullability/default migration & serializer impact |
| `created_at` | **`DateTimeField`** (L101); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L37); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L102); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L38); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |

- **Meta A:** `ordering=['title', 'id']`, `db_table=default`, `constraints=0`, `indexes=3`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=2`

### documents.`DocumentVersion` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/documents/models.py:L124-L163` | DB Table: `documents_documentversion` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `document` | **`ForeignKey`** (L128); target=`Document`; on_delete=`CASCADE`; related_name=`'versions'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('document') | *(missing)* | Project A only | Field absent from Project B schema |
| `number` | **`PositiveIntegerField`** (L130); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `link` | **`URLField`** (L131); max_length=`500`; null=`False`, blank=`True`, default=`None`; help_text=_('Its Google Drive folder or file.') | *(missing)* | Project A only | Field absent from Project B schema |
| `file` | **`FileField`** (L132); max_length=`300`; null=`False`, blank=`True`, default=`None`; upload_to=`version_path` | *(missing)* | Project A only | Field absent from Project B schema |
| `file_name` | **`CharField`** (L133); max_length=`255`; null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `size` | **`PositiveBigIntegerField`** (L134); null=`False`, blank=`False`, default=`0`; help_text=_('In bytes.') | *(missing)* | Project A only | Field absent from Project B schema |
| `content_type` | **`CharField`** (L135); max_length=`100`; null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `note` | **`TextField`** (L136); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `uploaded_by` | **`ForeignKey`** (L137); target=`settings.AUTH_USER_MODEL`; on_delete=`PROTECT`; related_name=`'document_versions'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('uploaded by') | *(missing)* | Project A only | Field absent from Project B schema |
| `uploaded_at` | **`DateTimeField`** (L141); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L142); max_length=`20`; null=`False`, blank=`False`, default=`DocumentStatus.DRAFT`; choices=[`draft` (DRAFT), `in_review` (IN_REVIEW), `approved` (APPROVED), `rejected` (REJECTED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `submitted_at` | **`DateTimeField`** (L144); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `reviewed_by` | **`ForeignKey`** (L145); target=`settings.AUTH_USER_MODEL`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('reviewed by') | *(missing)* | Project A only | Field absent from Project B schema |
| `reviewed_at` | **`DateTimeField`** (L149); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `review_note` | **`TextField`** (L150); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['document', '-number']`, `db_table=default`, `constraints=2`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### documents.`LessonLearned` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/documents/models.py:L166-L197` | DB Table: `documents_lessonlearned` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `title` | **`CharField`** (L169); max_length=`255`; null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `problem` | **`TextField`** (L170); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `context` | **`TextField`** (L171); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `root_cause` | **`TextField`** (L172); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `solution` | **`TextField`** (L173); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `result` | **`TextField`** (L174); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `next_time` | **`TextField`** (L175); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `org_unit` | **`ForeignKey`** (L176); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'lessons'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('responsible unit') | *(missing)* | Project A only | Field absent from Project B schema |
| `project` | **`ForeignKey`** (L180); target=`'projects.Project'`; on_delete=`SET_NULL`; related_name=`'lessons'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('project') | *(missing)* | Project A only | Field absent from Project B schema |
| `category` | **`CharField`** (L184); max_length=`30`; null=`False`, blank=`True`, default=`None`; choices=[`team_management` (TEAM_MANAGEMENT), `mechanical` (MECHANICAL), `electronics` (ELECTRONICS), `circuit_pcb` (CIRCUIT_PCB), `aerodynamics` (AERODYNAMICS), `software` (SOFTWARE), `manufacturing` (MANUFACTURING), `sponsoring` (SPONSORING), `competition` (COMPETITION), `administration` (ADMINISTRATION), `previous_projects` (PREVIOUS_PROJECTS)] | *(missing)* | Project A only | Field absent from Project B schema |
| `author` | **`ForeignKey`** (L185); target=`settings.AUTH_USER_MODEL`; on_delete=`PROTECT`; related_name=`'lessons'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('author') | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L188); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `updated_at` | **`DateTimeField`** (L189); null=`False`, blank=`True`, default=`auto_now=True` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['-created_at', '-id']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

## App: `reporting`

### reporting.`SavedReport`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/reporting/models.py:L5-L18` | DB Table: `reporting_savedreport` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/reporting/models.py:L4-L13` | DB Table: `reporting_savedreport` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `name` | **`CharField`** (L6); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L5); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `created_by` | **`ForeignKey`** (L7); target=`'members.Member'`; on_delete=`CASCADE`; related_name=`'saved_reports'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('created by') | **`ForeignKey`** (L6); target=`'members.Member'`; on_delete=`CASCADE`; related_name=`'saved_reports'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `config_json` | **`JSONField`** (L10); null=`False`, blank=`False`, default=`dict` | **`JSONField`** (L9); null=`False`, blank=`False`, default=`dict` | Identical | None |
| `created_at` | **`DateTimeField`** (L11); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L10); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

## App: `telemetry`

### telemetry.`CompetitionEdition`

- **Classification:** Identical
- **Project A:** `apps/telemetry/models.py:L6-L20` | DB Table: `telemetry_competitionedition` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/telemetry/models.py:L4-L16` | DB Table: `telemetry_competitionedition` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `name` | **`CharField`** (L7); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L5); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `year` | **`IntegerField`** (L8); null=`False`, blank=`False`, default=`None` | **`IntegerField`** (L6); null=`False`, blank=`False`, default=`None` | Identical | None |
| `location` | **`CharField`** (L9); max_length=`255`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L7); max_length=`255`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `created_at` | **`DateTimeField`** (L10); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L8); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=0`

### telemetry.`TelemetrySession`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/telemetry/models.py:L23-L46` | DB Table: `telemetry_telemetrysession` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/telemetry/models.py:L19-L40` | DB Table: `telemetry_telemetrysession` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `competition_edition` | **`ForeignKey`** (L25); target=`CompetitionEdition`; on_delete=`PROTECT`; related_name=`'sessions'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('competition edition') | **`ForeignKey`** (L21); target=`CompetitionEdition`; on_delete=`PROTECT`; related_name=`'sessions'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `subsystem` | **`ForeignKey`** (L29); target=`'subsystems.Subsystem'`; on_delete=`PROTECT`; related_name=`'telemetry_sessions'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('subsystem') | **`ForeignKey`** (L25); target=`'subsystems.Subsystem'`; on_delete=`PROTECT`; related_name=`'telemetry_sessions'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `session_date` | **`DateField`** (L33); null=`False`, blank=`False`, default=`None`; index=Meta index (1) | **`DateField`** (L29); null=`False`, blank=`False`, default=`None`; index=Meta index (1) | Identical | None |
| `session_type` | **`CharField`** (L34); max_length=`150`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L30); max_length=`150`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `recorded_by` | **`ForeignKey`** (L35); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'telemetry_sessions'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('recorded by') | **`ForeignKey`** (L31); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'telemetry_sessions'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `created_at` | **`DateTimeField`** (L38); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L34); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=1`

### telemetry.`TelemetryDataPoint`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/telemetry/models.py:L49-L71` | DB Table: `telemetry_telemetrydatapoint` | Bases: `models.Model` | PK: Explicit field
  - Methods/Properties: `__str__`
- **Project B:** `apps/telemetry/models.py:L43-L63` | DB Table: `telemetry_telemetrydatapoint` | Bases: `models.Model` | PK: Explicit field
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `id` | **`BigAutoField`** (L51); null=`False`, blank=`False`, default=`None`; unique=`True`; PK=`True` | **`BigAutoField`** (L45); null=`False`, blank=`False`, default=`None`; unique=`True`; PK=`True` | Identical | None |
| `telemetry_session` | **`ForeignKey`** (L52); target=`TelemetrySession`; on_delete=`CASCADE`; related_name=`'data_points'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1); verbose_name=_('telemetry session') | **`ForeignKey`** (L46); target=`TelemetrySession`; on_delete=`CASCADE`; related_name=`'data_points'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `timestamp_ms` | **`BigIntegerField`** (L55); null=`False`, blank=`False`, default=`None`; index=Meta index (1) | **`BigIntegerField`** (L49); null=`False`, blank=`False`, default=`None`; index=Meta index (1) | Identical | None |
| `sensor_name` | **`CharField`** (L56); max_length=`150`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | **`CharField`** (L50); max_length=`150`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | Identical | None |
| `value` | **`FloatField`** (L57); null=`False`, blank=`False`, default=`None` | **`FloatField`** (L51); null=`False`, blank=`False`, default=`None` | Identical | None |
| `unit` | **`CharField`** (L58); max_length=`50`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L52); max_length=`50`; null=`False`, blank=`True`, default=`None` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=1`

## App: `meetings`

### meetings.`Meeting` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/meetings/models.py:L31-L97` | DB Table: `meetings_meeting` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__, weight`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `title` | **`CharField`** (L35); max_length=`200`; null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `kind` | **`CharField`** (L36); max_length=`20`; null=`False`, blank=`False`, default=`MeetingKind.DEPARTMENT`; choices=[`department` (DEPARTMENT), `general` (GENERAL), `workshop` (WORKSHOP), `training` (TRAINING), `event` (EVENT), `council` (COUNCIL)] | *(missing)* | Project A only | Field absent from Project B schema |
| `org_unit` | **`ForeignKey`** (L37); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'meetings'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; help_text=_('Empty: the whole team.'); verbose_name=_('invited unit') | *(missing)* | Project A only | Field absent from Project B schema |
| `starts_at` | **`DateTimeField`** (L41); null=`False`, blank=`False`, default=`None`; index=Meta index (1) | *(missing)* | Project A only | Field absent from Project B schema |
| `ends_at` | **`DateTimeField`** (L42); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `location` | **`CharField`** (L43); max_length=`200`; null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `meeting_link` | **`URLField`** (L45); max_length=`500`; null=`False`, blank=`True`, default=`None`; validators=`[URLValidator(schemes=['http', 'https'])]`; help_text=_('Google Meet or any online meeting link.') | *(missing)* | Project A only | Field absent from Project B schema |
| `invited_units` | **`ManyToManyField`** (L50); target=`'members.OrgUnit'`; related_name=`'invited_meetings'`; null=`False`, blank=`True`, default=`None`; verbose_name=_('other invited units') | *(missing)* | Project A only | Field absent from Project B schema |
| `agenda` | **`TextField`** (L53); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `is_mandatory` | **`BooleanField`** (L54); null=`False`, blank=`True`, default=`False`; help_text=_('Counts in the presence score; set before it starts, never after.') | *(missing)* | Project A only | Field absent from Project B schema |
| `is_critical` | **`BooleanField`** (L57); null=`False`, blank=`True`, default=`False`; help_text=_('Test day, competition preparation, event: counts twice.') | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L60); max_length=`20`; null=`False`, blank=`False`, default=`MeetingStatus.PLANNED`; choices=[`planned` (PLANNED), `cancelled` (CANCELLED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `cancel_reason` | **`TextField`** (L63); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `organiser` | **`ForeignKey`** (L64); target=`settings.AUTH_USER_MODEL`; on_delete=`PROTECT`; related_name=`'organised_meetings'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('organiser') | *(missing)* | Project A only | Field absent from Project B schema |
| `created_by` | **`ForeignKey`** (L68); target=`settings.AUTH_USER_MODEL`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('created by') | *(missing)* | Project A only | Field absent from Project B schema |
| `attendance_confirmed_at` | **`DateTimeField`** (L72); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `attendance_confirmed_by` | **`ForeignKey`** (L73); target=`settings.AUTH_USER_MODEL`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('attendance confirmed by') | *(missing)* | Project A only | Field absent from Project B schema |
| `minutes` | **`TextField`** (L77); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `minutes_published_at` | **`DateTimeField`** (L78); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L79); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `updated_at` | **`DateTimeField`** (L80); null=`False`, blank=`True`, default=`auto_now=True` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['starts_at', 'id']`, `db_table=default`, `constraints=1`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### meetings.`Attendance` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/meetings/models.py:L121-L159` | DB Table: `meetings_attendance` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `meeting` | **`ForeignKey`** (L124); target=`Meeting`; on_delete=`CASCADE`; related_name=`'attendances'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('session') | *(missing)* | Project A only | Field absent from Project B schema |
| `member` | **`ForeignKey`** (L125); target=`settings.AUTH_USER_MODEL`; on_delete=`CASCADE`; related_name=`'attendances'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L128); max_length=`20`; null=`False`, blank=`False`, default=`AttendanceStatus.PENDING`; choices=[`pending` (PENDING), `present` (PRESENT), `late` (LATE), `absent` (ABSENT)] | *(missing)* | Project A only | Field absent from Project B schema |
| `checked_in_at` | **`DateTimeField`** (L131); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `marked_by` | **`ForeignKey`** (L132); target=`settings.AUTH_USER_MODEL`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('marked by') | *(missing)* | Project A only | Field absent from Project B schema |
| `marked_at` | **`DateTimeField`** (L136); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `excuse_status` | **`CharField`** (L137); max_length=`20`; null=`False`, blank=`False`, default=`ExcuseStatus.NONE`; choices=[`none` (NONE), `requested` (REQUESTED), `accepted` (ACCEPTED), `refused` (REFUSED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `excuse_reason` | **`CharField`** (L140); max_length=`20`; null=`False`, blank=`True`, default=`None`; choices=[`exam` (EXAM), `illness` (ILLNESS), `family` (FAMILY), `mission` (MISSION)] | *(missing)* | Project A only | Field absent from Project B schema |
| `excuse_note` | **`TextField`** (L141); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `excuse_requested_at` | **`DateTimeField`** (L142); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `excuse_decided_by` | **`ForeignKey`** (L143); target=`settings.AUTH_USER_MODEL`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('excuse decided by') | *(missing)* | Project A only | Field absent from Project B schema |
| `excuse_decided_at` | **`DateTimeField`** (L147); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `excuse_decision_note` | **`TextField`** (L148); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['meeting__starts_at', 'member__first_name', 'member__last_name', 'id']`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### meetings.`MeetingDecision` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/meetings/models.py:L162-L177` | DB Table: `meetings_meetingdecision` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `meeting` | **`ForeignKey`** (L163); target=`Meeting`; on_delete=`CASCADE`; related_name=`'decisions'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('session') | *(missing)* | Project A only | Field absent from Project B schema |
| `text` | **`TextField`** (L164); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_by` | **`ForeignKey`** (L165); target=`settings.AUTH_USER_MODEL`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('created by') | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L169); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['created_at', 'id']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### meetings.`MeetingAction` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/meetings/models.py:L180-L208` | DB Table: `meetings_meetingaction` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `meeting` | **`ForeignKey`** (L183); target=`Meeting`; on_delete=`CASCADE`; related_name=`'actions'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('session') | *(missing)* | Project A only | Field absent from Project B schema |
| `description` | **`TextField`** (L184); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `responsible` | **`ForeignKey`** (L185); target=`settings.AUTH_USER_MODEL`; on_delete=`SET_NULL`; related_name=`'meeting_actions'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('responsible') | *(missing)* | Project A only | Field absent from Project B schema |
| `due_date` | **`DateField`** (L189); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `is_done` | **`BooleanField`** (L190); null=`False`, blank=`True`, default=`False` | *(missing)* | Project A only | Field absent from Project B schema |
| `done_at` | **`DateTimeField`** (L191); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `task` | **`ForeignKey`** (L192); target=`'tasks.Task'`; on_delete=`SET_NULL`; related_name=`'meeting_actions'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('task') | *(missing)* | Project A only | Field absent from Project B schema |
| `created_by` | **`ForeignKey`** (L196); target=`settings.AUTH_USER_MODEL`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('created by') | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L200); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['created_at', 'id']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

## App: `discipline`

### discipline.`Report` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/discipline/models.py:L51-L77` | DB Table: `discipline_report` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `member` | **`ForeignKey`** (L54); target=`'members.Member'`; on_delete=`CASCADE`; related_name=`'discipline_reports'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | *(missing)* | Project A only | Field absent from Project B schema |
| `ground` | **`CharField`** (L57); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`work_not_done` (WORK_NOT_DONE), `commitments` (COMMITMENTS), `communication` (COMMUNICATION), `team_rules` (TEAM_RULES), `other` (OTHER)] | *(missing)* | Project A only | Field absent from Project B schema |
| `facts` | **`TextField`** (L58); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `reported_by` | **`ForeignKey`** (L59); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('reported by') | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L62); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L63); max_length=`20`; null=`False`, blank=`False`, default=`ReportStatus.OPEN`; choices=[`open` (OPEN), `warned` (WARNED), `dismissed` (DISMISSED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `handled_by` | **`ForeignKey`** (L64); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('handled by') | *(missing)* | Project A only | Field absent from Project B schema |
| `handled_at` | **`DateTimeField`** (L68); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `handling_note` | **`TextField`** (L69); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['-created_at']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### discipline.`MemberWarning` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/discipline/models.py:L86-L135` | DB Table: `discipline_memberwarning` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `member` | **`ForeignKey`** (L89); target=`'members.Member'`; on_delete=`CASCADE`; related_name=`'warnings'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | *(missing)* | Project A only | Field absent from Project B schema |
| `level` | **`PositiveSmallIntegerField`** (L92); null=`False`, blank=`False`, default=`None`; help_text=_('1, 2 or 3 in the season.') | *(missing)* | Project A only | Field absent from Project B schema |
| `season` | **`PositiveSmallIntegerField`** (L93); null=`False`, blank=`False`, default=`None`; help_text=_('The year it starts: 2026 for 2026/2027.') | *(missing)* | Project A only | Field absent from Project B schema |
| `ground` | **`CharField`** (L94); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`work_not_done` (WORK_NOT_DONE), `commitments` (COMMITMENTS), `communication` (COMMUNICATION), `team_rules` (TEAM_RULES), `other` (OTHER)] | *(missing)* | Project A only | Field absent from Project B schema |
| `rule` | **`CharField`** (L95); max_length=`255`; null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `facts` | **`TextField`** (L96); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `expected` | **`TextField`** (L97); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `project` | **`ForeignKey`** (L98); target=`'projects.Project'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('project') | *(missing)* | Project A only | Field absent from Project B schema |
| `report` | **`ForeignKey`** (L102); target=`Report`; on_delete=`SET_NULL`; related_name=`'warnings'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('report') | *(missing)* | Project A only | Field absent from Project B schema |
| `issued_by` | **`ForeignKey`** (L105); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('given by') | *(missing)* | Project A only | Field absent from Project B schema |
| `issued_at` | **`DateTimeField`** (L108); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L109); max_length=`20`; null=`False`, blank=`False`, default=`WarningStatus.ACTIVE`; choices=[`active` (ACTIVE), `cancelled` (CANCELLED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `member_response` | **`TextField`** (L110); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `responded_at` | **`DateTimeField`** (L111); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `council` | **`ForeignKey`** (L112); target=`'meetings.Meeting'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('council') | *(missing)* | Project A only | Field absent from Project B schema |
| `council_decision` | **`TextField`** (L116); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `council_decided_by` | **`ForeignKey`** (L117); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('decision recorded by') | *(missing)* | Project A only | Field absent from Project B schema |
| `council_decided_at` | **`DateTimeField`** (L121); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `cancelled_by` | **`ForeignKey`** (L122); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('cancelled by') | *(missing)* | Project A only | Field absent from Project B schema |
| `cancelled_at` | **`DateTimeField`** (L126); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `cancel_reason` | **`TextField`** (L127); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['-issued_at']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### discipline.`Exclusion` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/discipline/models.py:L150-L189` | DB Table: `discipline_exclusion` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `member` | **`ForeignKey`** (L154); target=`'members.Member'`; on_delete=`CASCADE`; related_name=`'exclusions'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | *(missing)* | Project A only | Field absent from Project B schema |
| `cause` | **`CharField`** (L157); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`third_warning` (THIRD_WARNING), `immediate` (IMMEDIATE)] | *(missing)* | Project A only | Field absent from Project B schema |
| `warning` | **`ForeignKey`** (L158); target=`MemberWarning`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('warning') | *(missing)* | Project A only | Field absent from Project B schema |
| `serious_ground` | **`CharField`** (L162); max_length=`20`; null=`False`, blank=`True`, default=`None`; choices=[`violence` (VIOLENCE), `harassment` (HARASSMENT), `threats` (THREATS), `sabotage` (SABOTAGE), `theft` (THEFT), `endangering` (ENDANGERING), `damage` (DAMAGE), `disclosure` (DISCLOSURE), `image` (IMAGE)] | *(missing)* | Project A only | Field absent from Project B schema |
| `facts` | **`TextField`** (L163); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `proposed_by` | **`ForeignKey`** (L164); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('proposed by') | *(missing)* | Project A only | Field absent from Project B schema |
| `proposed_at` | **`DateTimeField`** (L167); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L168); max_length=`20`; null=`False`, blank=`False`, default=`ExclusionStatus.PENDING`; choices=[`pending` (PENDING), `confirmed` (CONFIRMED), `abandoned` (ABANDONED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `decided_by` | **`ForeignKey`** (L171); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('decided by') | *(missing)* | Project A only | Field absent from Project B schema |
| `decided_at` | **`DateTimeField`** (L175); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `decision_note` | **`TextField`** (L176); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['-proposed_at']`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

## App: `engagement`

### engagement.`Objective` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/engagement/models.py:L22-L56` | DB Table: `engagement_objective` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `member` | **`ForeignKey`** (L25); target=`'members.Member'`; on_delete=`CASCADE`; related_name=`'objectives'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | *(missing)* | Project A only | Field absent from Project B schema |
| `season` | **`PositiveSmallIntegerField`** (L28); null=`False`, blank=`False`, default=`None`; help_text=_('The year it starts: 2026 for 2026/2027.') | *(missing)* | Project A only | Field absent from Project B schema |
| `title` | **`CharField`** (L29); max_length=`255`; null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `description` | **`TextField`** (L30); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `measure` | **`TextField`** (L31); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `due_date` | **`DateField`** (L32); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `progress` | **`PositiveSmallIntegerField`** (L33); null=`False`, blank=`False`, default=`0`; validators=`[MaxValueValidator(100)]` | *(missing)* | Project A only | Field absent from Project B schema |
| `member_note` | **`TextField`** (L34); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L35); max_length=`20`; null=`False`, blank=`False`, default=`ObjectiveStatus.IN_PROGRESS`; choices=[`in_progress` (IN_PROGRESS), `achieved` (ACHIEVED), `not_achieved` (NOT_ACHIEVED), `dropped` (DROPPED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `set_by` | **`ForeignKey`** (L38); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('set by') | *(missing)* | Project A only | Field absent from Project B schema |
| `assessment_note` | **`TextField`** (L41); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `assessed_by` | **`ForeignKey`** (L42); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('assessed by') | *(missing)* | Project A only | Field absent from Project B schema |
| `assessed_at` | **`DateTimeField`** (L46); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L47); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `updated_at` | **`DateTimeField`** (L48); null=`False`, blank=`True`, default=`auto_now=True` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['status', 'due_date', '-created_at']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### engagement.`Training` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/engagement/models.py:L67-L95` | DB Table: `engagement_training` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `member` | **`ForeignKey`** (L70); target=`'members.Member'`; on_delete=`CASCADE`; related_name=`'trainings'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | *(missing)* | Project A only | Field absent from Project B schema |
| `topic` | **`CharField`** (L73); max_length=`255`; null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `reason` | **`TextField`** (L74); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L75); max_length=`20`; null=`False`, blank=`False`, default=`TrainingStatus.WISHED`; choices=[`wished` (WISHED), `planned` (PLANNED), `followed` (FOLLOWED), `dropped` (DROPPED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `session` | **`ForeignKey`** (L76); target=`'meetings.Meeting'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('training session') | *(missing)* | Project A only | Field absent from Project B schema |
| `followed_on` | **`DateField`** (L80); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `note` | **`TextField`** (L81); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `updated_by` | **`ForeignKey`** (L82); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('updated by') | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L86); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `updated_at` | **`DateTimeField`** (L87); null=`False`, blank=`True`, default=`auto_now=True` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['topic', '-created_at']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### engagement.`VolunteeringActivity` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/engagement/models.py:L118-L150` | DB Table: `engagement_volunteeringactivity` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `title` | **`CharField`** (L122); max_length=`255`; null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `kind` | **`CharField`** (L123); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`workshop` (WORKSHOP), `equipment` (EQUIPMENT), `team_works` (TEAM_WORKS), `event` (EVENT), `other_department` (OTHER_DEPARTMENT), `logistics` (LOGISTICS), `documentation` (DOCUMENTATION), `other` (OTHER)] | *(missing)* | Project A only | Field absent from Project B schema |
| `description` | **`TextField`** (L124); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `date` | **`DateField`** (L125); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `organiser` | **`ForeignKey`** (L126); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'organised_volunteering'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('organiser') | *(missing)* | Project A only | Field absent from Project B schema |
| `participants` | **`ManyToManyField`** (L130); target=`'members.Member'`; related_name=`'volunteering'`; null=`False`, blank=`False`, default=`None`; verbose_name=_('participants') | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L133); max_length=`20`; null=`False`, blank=`False`, default=`VolunteeringStatus.PROPOSED`; choices=[`proposed` (PROPOSED), `validated` (VALIDATED), `refused` (REFUSED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `decided_by` | **`ForeignKey`** (L136); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('decided by') | *(missing)* | Project A only | Field absent from Project B schema |
| `decided_at` | **`DateTimeField`** (L140); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `decision_note` | **`TextField`** (L141); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L142); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['-date', '-created_at']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

## App: `assistant`

### assistant.`AssistantSource` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/assistant/models.py:L36-L62` | DB Table: `assistant_assistantsource` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `title` | **`CharField`** (L39); max_length=`255`; null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `season` | **`PositiveSmallIntegerField`** (L40); null=`False`, blank=`False`, default=`current_season`; help_text=_('The year it starts: 2026 for 2026/2027.') | *(missing)* | Project A only | Field absent from Project B schema |
| `file` | **`FileField`** (L43); max_length=`300`; null=`False`, blank=`False`, default=`None`; upload_to=`source_path` | *(missing)* | Project A only | Field absent from Project B schema |
| `file_name` | **`CharField`** (L44); max_length=`255`; null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `size` | **`PositiveBigIntegerField`** (L45); null=`False`, blank=`False`, default=`None`; help_text=_('In bytes.') | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L46); max_length=`20`; null=`False`, blank=`False`, default=`SourceStatus.READING`; choices=[`reading` (READING), `ready` (READY), `failed` (FAILED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `error` | **`TextField`** (L47); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `pages` | **`PositiveIntegerField`** (L48); null=`False`, blank=`False`, default=`0` | *(missing)* | Project A only | Field absent from Project B schema |
| `uploaded_by` | **`ForeignKey`** (L49); target=`settings.AUTH_USER_MODEL`; on_delete=`PROTECT`; related_name=`'assistant_sources'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('uploaded by') | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L53); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `read_at` | **`DateTimeField`** (L54); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['-season', 'title', 'id']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### assistant.`SourcePassage` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/assistant/models.py:L65-L81` | DB Table: `assistant_sourcepassage` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `source` | **`ForeignKey`** (L68); target=`AssistantSource`; on_delete=`CASCADE`; related_name=`'passages'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('source') | *(missing)* | Project A only | Field absent from Project B schema |
| `page` | **`PositiveIntegerField`** (L70); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `position` | **`PositiveIntegerField`** (L71); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `text` | **`TextField`** (L72); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `embedding` | **`VectorField`** (L73); dimensions=`DIMENSIONS`; null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['source', 'position']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### assistant.`Conversation` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/assistant/models.py:L84-L99` | DB Table: `assistant_conversation` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `member` | **`ForeignKey`** (L87); target=`settings.AUTH_USER_MODEL`; on_delete=`CASCADE`; related_name=`'assistant_conversations'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | *(missing)* | Project A only | Field absent from Project B schema |
| `title` | **`CharField`** (L89); max_length=`255`; null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L90); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `updated_at` | **`DateTimeField`** (L91); null=`False`, blank=`True`, default=`auto_now=True` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['-updated_at', '-id']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### assistant.`AssistantMessage` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/assistant/models.py:L107-L122` | DB Table: `assistant_assistantmessage` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `conversation` | **`ForeignKey`** (L108); target=`Conversation`; on_delete=`CASCADE`; related_name=`'messages'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('conversation') | *(missing)* | Project A only | Field absent from Project B schema |
| `role` | **`CharField`** (L110); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`user` (USER), `assistant` (ASSISTANT)] | *(missing)* | Project A only | Field absent from Project B schema |
| `content` | **`TextField`** (L111); null=`False`, blank=`False`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `citations` | **`JSONField`** (L113); null=`False`, blank=`True`, default=`list` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L114); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['created_at', 'id']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

