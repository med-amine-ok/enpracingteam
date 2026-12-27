# 04C — Field-Level Database Comparison: BOM, Finance, Purchasing & Inventory

> **Apps covered:** `bom`, `finance`, `purchasing`, `inventory`.
> **Convention:** Every explicit field on every model is listed with all applicable attributes (`type`, `null`, `blank`, `default`, `unique`, `PK`, `choices`, `max_length`, `precision`, `target`, `on_delete`, `related_name`, `index`, `help_text`, `validators`, `db_column`, `upload_to`, `editable`, `GENERATED`, `verbose_name`). Implicit `id` (`BigAutoField`, PK) is noted whenever no custom `primary_key=True` field is declared. On `members.Member`, inherited fields from `AbstractBaseUser` (`password`, `last_login`) and `PermissionsMixin` (`is_superuser`, `groups`, `user_permissions`) are also documented.

## App: `bom`

### bom.`BomTemplate` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/bom/models.py:L53-L91` | DB Table: `bom_bomtemplate` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `code` | *(missing)* | **`SlugField`** (L61); max_length=`100`; null=`False`, blank=`False`, default=`None`; unique=`True` | Project B only | Field absent from Project A schema |
| `name` | *(missing)* | **`CharField`** (L62); max_length=`150`; null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `description` | *(missing)* | **`TextField`** (L63); null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `export_renderer` | *(missing)* | **`CharField`** (L64); max_length=`50`; null=`False`, blank=`False`, default=`BomExportRenderer.GENERIC_PDF`; choices=[`fs_cost_pdf` (FS_COST_PDF), `generic_pdf` (GENERIC_PDF)] | Project B only | Field absent from Project A schema |
| `default_currency` | *(missing)* | **`CharField`** (L69); max_length=`10`; null=`False`, blank=`False`, default=`BomCurrency.EUR`; choices=[`EUR` (EUR), `GBP` (GBP), `USD` (USD), `DZD` (DZD)] | Project B only | Field absent from Project A schema |
| `enable_make_buy` | *(missing)* | **`BooleanField`** (L74); null=`False`, blank=`True`, default=`True` | Project B only | Field absent from Project A schema |
| `enable_pmft_breakdown` | *(missing)* | **`BooleanField`** (L75); null=`False`, blank=`True`, default=`True` | Project B only | Field absent from Project A schema |
| `enable_carbon_footprint` | *(missing)* | **`BooleanField`** (L76); null=`False`, blank=`True`, default=`False` | Project B only | Field absent from Project A schema |
| `enable_cover_page` | *(missing)* | **`BooleanField`** (L77); null=`False`, blank=`True`, default=`True` | Project B only | Field absent from Project A schema |
| `default_sections_json` | *(missing)* | **`JSONField`** (L78); null=`False`, blank=`True`, default=`list` | Project B only | Field absent from Project A schema |
| `is_system_seeded` | *(missing)* | **`BooleanField`** (L79); null=`False`, blank=`True`, default=`False` | Project B only | Field absent from Project A schema |
| `is_active` | *(missing)* | **`BooleanField`** (L80); null=`False`, blank=`True`, default=`True`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `created_at` | *(missing)* | **`DateTimeField`** (L81); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |
| `updated_at` | *(missing)* | **`DateTimeField`** (L82); null=`False`, blank=`True`, default=`auto_now=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['name', 'id']`, `db_table=default`, `constraints=0`, `indexes=1`

### bom.`BomRateCatalogItem` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/bom/models.py:L94-L159` | DB Table: `bom_bomratecatalogitem` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `code` | *(missing)* | **`SlugField`** (L100); max_length=`100`; null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `project` | *(missing)* | **`ForeignKey`** (L101); target=`'projects.Project'`; on_delete=`CASCADE`; related_name=`'bom_rate_catalog_items'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `item_type` | *(missing)* | **`CharField`** (L108); max_length=`1`; null=`False`, blank=`False`, default=`None`; choices=[`P` (PROCESS), `M` (MATERIAL), `F` (FASTENER), `T` (TOOLING)]; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `name` | *(missing)* | **`CharField`** (L109); max_length=`150`; null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `default_unit` | *(missing)* | **`CharField`** (L110); max_length=`20`; null=`False`, blank=`False`, default=`BomUnit.PCS`; choices=[`pcs` (PCS), `kg` (KG), `g` (G), `m` (M), `mm` (MM), `m2` (M2), `L` (L), `h` (H), `min` (MIN), `set` (SET)] | Project B only | Field absent from Project A schema |
| `default_unit_cost` | *(missing)* | **`DecimalField`** (L115); precision=`(16, 6)`; null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `currency` | *(missing)* | **`CharField`** (L118); max_length=`10`; null=`False`, blank=`False`, default=`BomCurrency.EUR`; choices=[`EUR` (EUR), `GBP` (GBP), `USD` (USD), `DZD` (DZD)] | Project B only | Field absent from Project A schema |
| `default_unit_carbon_kg` | *(missing)* | **`DecimalField`** (L123); precision=`(12, 6)`; null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `default_cost_comment` | *(missing)* | **`CharField`** (L126); max_length=`255`; null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `default_carbon_comment` | *(missing)* | **`CharField`** (L127); max_length=`255`; null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `is_active` | *(missing)* | **`BooleanField`** (L128); null=`False`, blank=`True`, default=`True`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `created_at` | *(missing)* | **`DateTimeField`** (L129); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |
| `updated_at` | *(missing)* | **`DateTimeField`** (L130); null=`False`, blank=`True`, default=`auto_now=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['item_type', 'name', 'id']`, `db_table=default`, `constraints=4`, `indexes=1`

### bom.`BomDocument` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/bom/models.py:L162-L271` | DB Table: `bom_bomdocument` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `revision_label, save, __str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `project` | *(missing)* | **`ForeignKey`** (L168); target=`'projects.Project'`; on_delete=`PROTECT`; related_name=`'boms'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (2) | Project B only | Field absent from Project A schema |
| `template` | *(missing)* | **`ForeignKey`** (L173); target=`BomTemplate`; on_delete=`PROTECT`; related_name=`'documents'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `code` | *(missing)* | **`SlugField`** (L178); max_length=`100`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `title` | *(missing)* | **`CharField`** (L179); max_length=`255`; null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `revision_number` | *(missing)* | **`PositiveIntegerField`** (L180); null=`False`, blank=`False`, default=`1`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `previous_revision` | *(missing)* | **`ForeignKey`** (L181); target=`'self'`; on_delete=`SET_NULL`; related_name=`'next_revisions'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `status` | *(missing)* | **`CharField`** (L188); max_length=`20`; null=`False`, blank=`False`, default=`BomStatus.DRAFT`; choices=[`draft` (DRAFT), `in_review` (IN_REVIEW), `approved` (APPROVED), `superseded` (SUPERSEDED), `archived` (ARCHIVED)]; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `currency` | *(missing)* | **`CharField`** (L193); max_length=`10`; null=`False`, blank=`False`, default=`BomCurrency.EUR`; choices=[`EUR` (EUR), `GBP` (GBP), `USD` (USD), `DZD` (DZD)] | Project B only | Field absent from Project A schema |
| `metadata` | *(missing)* | **`JSONField`** (L198); null=`False`, blank=`True`, default=`dict` | Project B only | Field absent from Project A schema |
| `cover_image` | *(missing)* | **`FileField`** (L199); null=`True`, blank=`True`, default=`None`; upload_to=`'bom/covers/'` | Project B only | Field absent from Project A schema |
| `competition_logo` | *(missing)* | **`FileField`** (L200); null=`True`, blank=`True`, default=`None`; upload_to=`'bom/logos/'` | Project B only | Field absent from Project A schema |
| `total_cost` | *(missing)* | **`DecimalField`** (L201); precision=`(18, 6)`; null=`False`, blank=`False`, default=`Decimal('0.000000')` | Project B only | Field absent from Project A schema |
| `total_carbon_kg` | *(missing)* | **`DecimalField`** (L204); precision=`(14, 6)`; null=`False`, blank=`False`, default=`Decimal('0.000000')` | Project B only | Field absent from Project A schema |
| `created_by` | *(missing)* | **`ForeignKey`** (L207); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'created_boms'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `submitted_by` | *(missing)* | **`ForeignKey`** (L212); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'submitted_boms'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `submitted_at` | *(missing)* | **`DateTimeField`** (L219); null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `approved_by` | *(missing)* | **`ForeignKey`** (L220); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'approved_boms'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `approved_at` | *(missing)* | **`DateTimeField`** (L227); null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `created_at` | *(missing)* | **`DateTimeField`** (L228); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |
| `updated_at` | *(missing)* | **`DateTimeField`** (L229); null=`False`, blank=`True`, default=`auto_now=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['-updated_at', '-id']`, `db_table=default`, `constraints=5`, `indexes=2`

### bom.`BomSection` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/bom/models.py:L274-L321` | DB Table: `bom_bomsection` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `bom` | *(missing)* | **`ForeignKey`** (L282); target=`BomDocument`; on_delete=`CASCADE`; related_name=`'sections'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `code` | *(missing)* | **`CharField`** (L287); max_length=`20`; null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `name` | *(missing)* | **`CharField`** (L288); max_length=`150`; null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `color_hex` | *(missing)* | **`CharField`** (L289); max_length=`7`; null=`False`, blank=`False`, default=`'#7FA6D6'` | Project B only | Field absent from Project A schema |
| `sort_order` | *(missing)* | **`PositiveIntegerField`** (L290); null=`False`, blank=`False`, default=`1`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `total_cost` | *(missing)* | **`DecimalField`** (L291); precision=`(18, 6)`; null=`False`, blank=`False`, default=`Decimal('0.000000')` | Project B only | Field absent from Project A schema |
| `total_carbon_kg` | *(missing)* | **`DecimalField`** (L294); precision=`(14, 6)`; null=`False`, blank=`False`, default=`Decimal('0.000000')` | Project B only | Field absent from Project A schema |
| `created_at` | *(missing)* | **`DateTimeField`** (L297); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |
| `updated_at` | *(missing)* | **`DateTimeField`** (L298); null=`False`, blank=`True`, default=`auto_now=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['sort_order', 'id']`, `db_table=default`, `constraints=3`, `indexes=1`

### bom.`BomAssembly` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/bom/models.py:L324-L384` | DB Table: `bom_bomassembly` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `section` | *(missing)* | **`ForeignKey`** (L330); target=`BomSection`; on_delete=`CASCADE`; related_name=`'assemblies'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `code` | *(missing)* | **`CharField`** (L335); max_length=`20`; null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `name` | *(missing)* | **`CharField`** (L336); max_length=`200`; null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `sort_order` | *(missing)* | **`PositiveIntegerField`** (L337); null=`False`, blank=`False`, default=`1`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `owner_org_unit` | *(missing)* | **`ForeignKey`** (L338); target=`'members.OrgUnit'`; on_delete=`SET_NULL`; related_name=`'bom_assemblies'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `subsystem` | *(missing)* | **`ForeignKey`** (L345); target=`'subsystems.Subsystem'`; on_delete=`SET_NULL`; related_name=`'bom_assemblies'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `total_cost` | *(missing)* | **`DecimalField`** (L352); precision=`(18, 6)`; null=`False`, blank=`False`, default=`Decimal('0.000000')` | Project B only | Field absent from Project A schema |
| `total_carbon_kg` | *(missing)* | **`DecimalField`** (L355); precision=`(14, 6)`; null=`False`, blank=`False`, default=`Decimal('0.000000')` | Project B only | Field absent from Project A schema |
| `created_at` | *(missing)* | **`DateTimeField`** (L358); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |
| `updated_at` | *(missing)* | **`DateTimeField`** (L359); null=`False`, blank=`True`, default=`auto_now=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['sort_order', 'id']`, `db_table=default`, `constraints=3`, `indexes=3`

### bom.`BomLine` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/bom/models.py:L387-L504` | DB Table: `bom_bomline` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `assembly` | *(missing)* | **`ForeignKey`** (L395); target=`BomAssembly`; on_delete=`CASCADE`; related_name=`'lines'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `line_code` | *(missing)* | **`CharField`** (L400); max_length=`50`; null=`False`, blank=`True`, default=`''`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `sequence_number` | *(missing)* | **`PositiveIntegerField`** (L401); null=`False`, blank=`False`, default=`1`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `name` | *(missing)* | **`CharField`** (L402); max_length=`255`; null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `make_or_buy` | *(missing)* | **`CharField`** (L403); max_length=`1`; null=`False`, blank=`False`, default=`MakeOrBuy.BOUGHT`; choices=[`b` (BOUGHT), `m` (MADE)]; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `comments` | *(missing)* | **`TextField`** (L408); null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `quantity` | *(missing)* | **`DecimalField`** (L409); precision=`(12, 4)`; null=`False`, blank=`False`, default=`Decimal('1.0000')` | Project B only | Field absent from Project A schema |
| `unit` | *(missing)* | **`CharField`** (L412); max_length=`20`; null=`False`, blank=`False`, default=`BomUnit.PCS`; choices=[`pcs` (PCS), `kg` (KG), `g` (G), `m` (M), `mm` (MM), `m2` (M2), `L` (L), `h` (H), `min` (MIN), `set` (SET)] | Project B only | Field absent from Project A schema |
| `unit_cost` | *(missing)* | **`DecimalField`** (L417); precision=`(16, 6)`; null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `cost_comments` | *(missing)* | **`CharField`** (L420); max_length=`255`; null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `unit_carbon_kg` | *(missing)* | **`DecimalField`** (L421); precision=`(12, 6)`; null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `carbon_comments` | *(missing)* | **`CharField`** (L424); max_length=`255`; null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `extended_cost` | *(missing)* | **`DecimalField`** (L425); precision=`(18, 6)`; null=`False`, blank=`False`, default=`Decimal('0.000000')` | Project B only | Field absent from Project A schema |
| `extended_carbon_kg` | *(missing)* | **`DecimalField`** (L428); precision=`(14, 6)`; null=`False`, blank=`False`, default=`Decimal('0.000000')` | Project B only | Field absent from Project A schema |
| `catalog_part` | *(missing)* | **`ForeignKey`** (L431); target=`'purchasing.Part'`; on_delete=`SET_NULL`; related_name=`'bom_lines'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `owner_org_unit` | *(missing)* | **`ForeignKey`** (L438); target=`'members.OrgUnit'`; on_delete=`SET_NULL`; related_name=`'bom_lines'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `subsystem` | *(missing)* | **`ForeignKey`** (L445); target=`'subsystems.Subsystem'`; on_delete=`SET_NULL`; related_name=`'bom_lines'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `needs_review` | *(missing)* | **`BooleanField`** (L452); null=`False`, blank=`True`, default=`False` | Project B only | Field absent from Project A schema |
| `review_note` | *(missing)* | **`CharField`** (L453); max_length=`255`; null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `created_by` | *(missing)* | **`ForeignKey`** (L454); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'created_bom_lines'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `updated_by` | *(missing)* | **`ForeignKey`** (L461); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'updated_bom_lines'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `created_at` | *(missing)* | **`DateTimeField`** (L468); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |
| `updated_at` | *(missing)* | **`DateTimeField`** (L469); null=`False`, blank=`True`, default=`auto_now=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['sequence_number', 'id']`, `db_table=default`, `constraints=5`, `indexes=4`

### bom.`BomCostItem` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/bom/models.py:L507-L597` | DB Table: `bom_bomcostitem` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `bom_line` | *(missing)* | **`ForeignKey`** (L514); target=`BomLine`; on_delete=`CASCADE`; related_name=`'cost_items'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `item_code` | *(missing)* | **`CharField`** (L519); max_length=`60`; null=`False`, blank=`True`, default=`''`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `sequence_number` | *(missing)* | **`PositiveIntegerField`** (L520); null=`False`, blank=`False`, default=`1`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `item_type` | *(missing)* | **`CharField`** (L521); max_length=`1`; null=`False`, blank=`False`, default=`None`; choices=[`P` (PROCESS), `M` (MATERIAL), `F` (FASTENER), `T` (TOOLING)]; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `name` | *(missing)* | **`CharField`** (L522); max_length=`200`; null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `comments` | *(missing)* | **`TextField`** (L523); null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `quantity` | *(missing)* | **`DecimalField`** (L524); precision=`(12, 4)`; null=`False`, blank=`False`, default=`Decimal('1.0000')` | Project B only | Field absent from Project A schema |
| `unit` | *(missing)* | **`CharField`** (L527); max_length=`20`; null=`False`, blank=`False`, default=`BomUnit.PCS`; choices=[`pcs` (PCS), `kg` (KG), `g` (G), `m` (M), `mm` (MM), `m2` (M2), `L` (L), `h` (H), `min` (MIN), `set` (SET)] | Project B only | Field absent from Project A schema |
| `unit_cost` | *(missing)* | **`DecimalField`** (L532); precision=`(16, 6)`; null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `cost_comments` | *(missing)* | **`CharField`** (L535); max_length=`255`; null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `unit_carbon_kg` | *(missing)* | **`DecimalField`** (L536); precision=`(12, 6)`; null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `carbon_comments` | *(missing)* | **`CharField`** (L539); max_length=`255`; null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `extended_cost` | *(missing)* | **`DecimalField`** (L540); precision=`(18, 6)`; null=`False`, blank=`False`, default=`Decimal('0.000000')` | Project B only | Field absent from Project A schema |
| `extended_carbon_kg` | *(missing)* | **`DecimalField`** (L543); precision=`(14, 6)`; null=`False`, blank=`False`, default=`Decimal('0.000000')` | Project B only | Field absent from Project A schema |
| `rate_catalog_item` | *(missing)* | **`ForeignKey`** (L546); target=`BomRateCatalogItem`; on_delete=`SET_NULL`; related_name=`'cost_items'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `catalog_part` | *(missing)* | **`ForeignKey`** (L553); target=`'purchasing.Part'`; on_delete=`SET_NULL`; related_name=`'bom_cost_items'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `needs_review` | *(missing)* | **`BooleanField`** (L560); null=`False`, blank=`True`, default=`False` | Project B only | Field absent from Project A schema |
| `review_note` | *(missing)* | **`CharField`** (L561); max_length=`255`; null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `created_at` | *(missing)* | **`DateTimeField`** (L562); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |
| `updated_at` | *(missing)* | **`DateTimeField`** (L563); null=`False`, blank=`True`, default=`auto_now=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['sequence_number', 'id']`, `db_table=default`, `constraints=5`, `indexes=4`

### bom.`BomApprovalLog` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/bom/models.py:L600-L627` | DB Table: `bom_bomapprovallog` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `bom` | *(missing)* | **`ForeignKey`** (L603); target=`BomDocument`; on_delete=`CASCADE`; related_name=`'approval_logs'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `from_status` | *(missing)* | **`CharField`** (L608); max_length=`20`; null=`True`, blank=`True`, default=`None`; choices=[`draft` (DRAFT), `in_review` (IN_REVIEW), `approved` (APPROVED), `superseded` (SUPERSEDED), `archived` (ARCHIVED)] | Project B only | Field absent from Project A schema |
| `to_status` | *(missing)* | **`CharField`** (L611); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`draft` (DRAFT), `in_review` (IN_REVIEW), `approved` (APPROVED), `superseded` (SUPERSEDED), `archived` (ARCHIVED)] | Project B only | Field absent from Project A schema |
| `actor` | *(missing)* | **`ForeignKey`** (L612); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'bom_approval_logs'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `comment` | *(missing)* | **`TextField`** (L617); null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `created_at` | *(missing)* | **`DateTimeField`** (L618); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['-created_at', '-id']`, `db_table=default`, `constraints=0`, `indexes=1`

## App: `finance`

### finance.`Budget`

- **Classification:** Equivalent with differences
- **Project A:** `apps/finance/models.py:L32-L53` | DB Table: `finance_budget` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/finance/models.py:L15-L31` | DB Table: `finance_budget` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `org_unit` | **`ForeignKey`** (L33); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'budgets'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('organisational unit') | **`ForeignKey`** (L16); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'budgets'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `fiscal_year` | **`CharField`** (L37); max_length=`20`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L19); max_length=`20`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `allocated_amount` | **`DecimalField`** (L38); precision=`(12, 2)`; null=`False`, blank=`False`, default=`0` | **`DecimalField`** (L20); precision=`(12, 2)`; null=`False`, blank=`False`, default=`0` | Identical | None |
| `notes` | **`TextField`** (L40); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L41); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L21); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L42); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L22); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=0`

### finance.`Expense`

- **Classification:** Significantly diverged
- **Project A:** `apps/finance/models.py:L56-L98` | DB Table: `finance_expense` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/finance/models.py:L34-L59` | DB Table: `finance_expense` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `budget` | **`ForeignKey`** (L59); target=`Budget`; on_delete=`PROTECT`; related_name=`'expenses'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('budget') | **`ForeignKey`** (L35); target=`Budget`; on_delete=`PROTECT`; related_name=`'expenses'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | `null`: A=True vs B=False; `blank`: A=True vs B=False | Nullability/default migration & serializer impact |
| `purchase_order` | **`ForeignKey`** (L62); target=`'purchasing.PurchaseOrder'`; on_delete=`PROTECT`; related_name=`'expenses'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('purchase order') | **`ForeignKey`** (L36); target=`'purchasing.PurchaseOrder'`; on_delete=`PROTECT`; related_name=`'expenses'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `invoice` | **`ForeignKey`** (L66); target=`'purchasing.Invoice'`; on_delete=`PROTECT`; related_name=`'expenses'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('invoice') | **`ForeignKey`** (L40); target=`'purchasing.Invoice'`; on_delete=`PROTECT`; related_name=`'expenses'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `amount` | **`DecimalField`** (L70); precision=`(12, 2)`; null=`False`, blank=`False`, default=`None` | **`DecimalField`** (L44); precision=`(12, 2)`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `category` | **`CharField`** (L71); max_length=`150`; null=`False`, blank=`False`, default=`ExpenseCategory.OTHER`; choices=[`purchase` (PURCHASE), `registration` (REGISTRATION), `transport` (TRANSPORT), `accommodation` (ACCOMMODATION), `communication` (COMMUNICATION), `tooling` (TOOLING), `other` (OTHER)] | **`CharField`** (L45); max_length=`150`; null=`False`, blank=`True`, default=`None` | `blank`: A=False vs B=True; `default`: A=ExpenseCategory.OTHER vs B=None; `choices`: A=`purchase` (PURCHASE), `registration` (REGISTRATION), `transport` (TRANSPORT), `accommodation` (ACCOMMODATION), `communication` (COMMUNICATION), `tooling` (TOOLING), `other` (OTHER) vs B=None | Nullability/default migration & serializer impact; Enum/state machine divergence |
| `description` | **`TextField`** (L74); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `recorded_by` | **`ForeignKey`** (L75); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'recorded_expenses'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('recorded by') | **`ForeignKey`** (L46); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'recorded_expenses'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `recorded_at` | **`DateField`** (L79); null=`False`, blank=`False`, default=`timezone.localdate`; index=Meta index (1) | **`DateField`** (L49); null=`False`, blank=`True`, default=`auto_now_add=True`; index=Meta index (1) | `default`: A=timezone.localdate vs B=None; `auto_now_add`: A=None vs B=True | Nullability/default migration & serializer impact |
| `created_at` | **`DateTimeField`** (L80); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L50); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=3`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=1`

### finance.`Sponsorship`

- **Classification:** Equivalent with differences
- **Project A:** `apps/finance/models.py:L101-L131` | DB Table: `finance_sponsorship` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/finance/models.py:L62-L85` | DB Table: `finance_sponsorship` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `sponsor_name` | **`CharField`** (L102); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L63); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `amount` | **`DecimalField`** (L103); precision=`(12, 2)`; null=`True`, blank=`True`, default=`None` | **`DecimalField`** (L64); precision=`(12, 2)`; null=`True`, blank=`True`, default=`None` | Identical | None |
| `in_kind_description` | **`TextField`** (L104); null=`False`, blank=`True`, default=`None` | **`TextField`** (L65); null=`False`, blank=`True`, default=`None` | Identical | None |
| `contact_name` | **`CharField`** (L105); max_length=`150`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L66); max_length=`150`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `contact_email` | **`EmailField`** (L106); null=`False`, blank=`True`, default=`None` | **`EmailField`** (L67); null=`False`, blank=`True`, default=`None` | Identical | None |
| `status` | **`CharField`** (L107); max_length=`20`; null=`False`, blank=`False`, default=`SponsorshipStatus.PROSPECT`; choices=[`prospect` (PROSPECT), `contacted` (CONTACTED), `negotiating` (NEGOTIATING), `confirmed` (CONFIRMED), `declined` (DECLINED)]; index=Meta index (1) | **`CharField`** (L68); max_length=`20`; null=`False`, blank=`False`, default=`SponsorshipStatus.PROSPECT`; choices=[`prospect` (PROSPECT), `contacted` (CONTACTED), `negotiating` (NEGOTIATING), `confirmed` (CONFIRMED), `declined` (DECLINED)]; index=Meta index (1) | Identical | None |
| `managed_by` | **`ForeignKey`** (L110); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'sponsorships'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('managed by') | **`ForeignKey`** (L69); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'sponsorships'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `notes` | **`TextField`** (L114); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `confirmed_at` | **`DateField`** (L116); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L117); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L73); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L118); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L74); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=1`

### finance.`BudgetBlock` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/finance/models.py:L120-L171` | DB Table: `finance_budgetblock` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `code` | *(missing)* | **`SlugField`** (L127); max_length=`50`; null=`False`, blank=`False`, default=`None`; unique=`True` | Project B only | Field absent from Project A schema |
| `name` | *(missing)* | **`CharField`** (L128); max_length=`200`; null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `subtitle` | *(missing)* | **`CharField`** (L129); max_length=`255`; null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `project` | *(missing)* | **`ForeignKey`** (L130); target=`'projects.Project'`; on_delete=`SET_NULL`; related_name=`'budget_blocks'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `position` | *(missing)* | **`PositiveIntegerField`** (L137); null=`False`, blank=`False`, default=`1` | Project B only | Field absent from Project A schema |
| `contingency_rate` | *(missing)* | **`DecimalField`** (L139); precision=`(5, 4)`; null=`False`, blank=`False`, default=`Decimal('0.0000')` | Project B only | Field absent from Project A schema |
| `contingency_category` | *(missing)* | **`CharField`** (L144); max_length=`120`; null=`False`, blank=`True`, default=`'Imprévus'` | Project B only | Field absent from Project A schema |
| `contingency_label` | *(missing)* | **`CharField`** (L145); max_length=`200`; null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `contingency_description` | *(missing)* | **`TextField`** (L146); null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `contingency_priority` | *(missing)* | **`CharField`** (L147); max_length=`2`; null=`False`, blank=`False`, default=`BudgetPriority.P1`; choices=[`P1` (P1), `P2` (P2)] | Project B only | Field absent from Project A schema |
| `contingency_status` | *(missing)* | **`CharField`** (L152); max_length=`20`; null=`False`, blank=`False`, default=`BudgetSponsorshipStatus.UNSECURED`; choices=[`secured_file` (SECURED_FILE), `secured` (SECURED), `estimate` (ESTIMATE), `unsecured` (UNSECURED), `to_fund` (TO_FUND), `to_build` (TO_BUILD), `to_confirm` (TO_CONFIRM)] | Project B only | Field absent from Project A schema |
| `notes` | *(missing)* | **`TextField`** (L157); null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `created_at` | *(missing)* | **`DateTimeField`** (L158); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |
| `updated_at` | *(missing)* | **`DateTimeField`** (L159); null=`False`, blank=`True`, default=`auto_now=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['position', 'id']`, `db_table=default`, `constraints=1`, `indexes=0`

### finance.`BudgetItem` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/finance/models.py:L174-L290` | DB Table: `finance_budgetitem` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `compute_total, save, is_secured, __str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `block` | *(missing)* | **`ForeignKey`** (L181); target=`BudgetBlock`; on_delete=`PROTECT`; related_name=`'items'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (2) | Project B only | Field absent from Project A schema |
| `project` | *(missing)* | **`ForeignKey`** (L186); target=`'projects.Project'`; on_delete=`SET_NULL`; related_name=`'budget_items'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `sub_block` | *(missing)* | **`CharField`** (L193); max_length=`20`; null=`False`, blank=`True`, default=`BudgetSubBlock.NONE`; choices=[NONE=('', '—'), `rov` (ROV), `flotteur` (FLOTTEUR), `excellence` (EXCELLENCE)]; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `position` | *(missing)* | **`PositiveIntegerField`** (L199); null=`False`, blank=`False`, default=`1`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `source_row` | *(missing)* | **`PositiveIntegerField`** (L200); null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `category` | *(missing)* | **`CharField`** (L201); max_length=`150`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `name` | *(missing)* | **`CharField`** (L202); max_length=`255`; null=`False`, blank=`False`, default=`None` | Project B only | Field absent from Project A schema |
| `description` | *(missing)* | **`TextField`** (L203); null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `quantity` | *(missing)* | **`DecimalField`** (L204); precision=`(12, 2)`; null=`False`, blank=`False`, default=`Decimal('1.00')` | Project B only | Field absent from Project A schema |
| `unit_price` | *(missing)* | **`DecimalField`** (L209); precision=`(14, 2)`; null=`False`, blank=`False`, default=`Decimal('0.00')` | Project B only | Field absent from Project A schema |
| `delivery_fee` | *(missing)* | **`DecimalField`** (L214); precision=`(14, 2)`; null=`False`, blank=`False`, default=`Decimal('0.00')` | Project B only | Field absent from Project A schema |
| `total_cost` | *(missing)* | **`DecimalField`** (L219); precision=`(14, 2)`; null=`False`, blank=`False`, default=`Decimal('0.00')`; editable=`False` | Project B only | Field absent from Project A schema |
| `supplier` | *(missing)* | **`CharField`** (L225); max_length=`500`; null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `priority` | *(missing)* | **`CharField`** (L226); max_length=`2`; null=`False`, blank=`False`, default=`BudgetPriority.P1`; choices=[`P1` (P1), `P2` (P2)]; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `status` | *(missing)* | **`CharField`** (L231); max_length=`20`; null=`False`, blank=`False`, default=`BudgetSponsorshipStatus.UNSECURED`; choices=[`secured_file` (SECURED_FILE), `secured` (SECURED), `estimate` (ESTIMATE), `unsecured` (UNSECURED), `to_fund` (TO_FUND), `to_build` (TO_BUILD), `to_confirm` (TO_CONFIRM)]; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `status_raw` | *(missing)* | **`CharField`** (L236); max_length=`120`; null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `photo_url` | *(missing)* | **`TextField`** (L237); null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `photo_path` | *(missing)* | **`CharField`** (L238); max_length=`500`; null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `notes` | *(missing)* | **`TextField`** (L239); null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `created_at` | *(missing)* | **`DateTimeField`** (L240); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |
| `updated_at` | *(missing)* | **`DateTimeField`** (L241); null=`False`, blank=`True`, default=`auto_now=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['block__position', 'position', 'id']`, `db_table=default`, `constraints=5`, `indexes=6`

## App: `purchasing`

### purchasing.`Supplier`

- **Classification:** Equivalent with differences
- **Project A:** `apps/purchasing/models.py:L90-L132` | DB Table: `purchasing_supplier` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/purchasing/models.py:L48-L88` | DB Table: `purchasing_supplier` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `name` | **`CharField`** (L91); max_length=`255`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | **`CharField`** (L49); max_length=`255`; null=`False`, blank=`False`, default=`None`; index=Meta index (1) | Identical | None |
| `type` | **`CharField`** (L92); max_length=`20`; null=`True`, blank=`True`, default=`None`; choices=[`fournisseur` (FOURNISSEUR), `sous_traitant` (SOUS_TRAITANT), `mixte` (MIXTE), `usinage` (USINAGE), `logistique` (LOGISTIQUE)]; index=Meta index (1) | **`CharField`** (L50); max_length=`20`; null=`True`, blank=`True`, default=`None`; choices=[`fournisseur` (FOURNISSEUR), `sous_traitant` (SOUS_TRAITANT), `mixte` (MIXTE), `usinage` (USINAGE), `logistique` (LOGISTIQUE)]; index=Meta index (1) | Identical | None |
| `status` | **`CharField`** (L93); max_length=`20`; null=`False`, blank=`False`, default=`SupplierStatus.PAS_ENCORE_ENVOYEE`; choices=[`validee` (VALIDEE), `en_attente` (EN_ATTENTE), `refusee` (REFUSEE), `pas_encore_envoyee` (PAS_ENCORE_ENVOYEE)]; index=Meta index (1) | **`CharField`** (L51); max_length=`20`; null=`False`, blank=`False`, default=`SupplierStatus.PAS_ENCORE_ENVOYEE`; choices=[`validee` (VALIDEE), `en_attente` (EN_ATTENTE), `refusee` (REFUSEE), `pas_encore_envoyee` (PAS_ENCORE_ENVOYEE)]; index=Meta index (1) | Identical | None |
| `technical_capabilities` | **`TextField`** (L96); null=`False`, blank=`True`, default=`None` | **`TextField`** (L52); null=`False`, blank=`True`, default=`None` | Identical | None |
| `address` | **`CharField`** (L97); max_length=`255`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L53); max_length=`255`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `city` | **`CharField`** (L98); max_length=`150`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L54); max_length=`150`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `country` | **`CharField`** (L99); max_length=`150`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L55); max_length=`150`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `contact_name` | **`CharField`** (L100); max_length=`150`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L56); max_length=`150`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `contact_role` | **`CharField`** (L101); max_length=`150`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L57); max_length=`150`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `email` | **`EmailField`** (L102); null=`False`, blank=`True`, default=`None` | **`EmailField`** (L58); null=`False`, blank=`True`, default=`None` | Identical | None |
| `phone` | **`CharField`** (L103); max_length=`50`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L59); max_length=`50`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `contacted_by` | **`ForeignKey`** (L104); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'suppliers_contacted'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('contacted by') | **`ForeignKey`** (L60); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'suppliers_contacted'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `average_lead_time_days` | **`IntegerField`** (L108); null=`True`, blank=`True`, default=`None`; validators=`[__import__('django.core.validators', fromlist=['MinValueValidator']).MinValueValidator(0)]` | **`IntegerField`** (L64); null=`True`, blank=`True`, default=`None`; validators=`[__import__('django.core.validators', fromlist=['MinValueValidator']).MinValueValidator(0)]` | Identical | None |
| `comments` | **`TextField`** (L112); null=`False`, blank=`True`, default=`None` | **`TextField`** (L68); null=`False`, blank=`True`, default=`None` | Identical | None |
| `created_at` | **`DateTimeField`** (L113); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L71); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L114); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L72); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |
| `partner_since` | *(missing)* | **`IntegerField`** (L69); null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `categories` | *(missing)* | **`JSONField`** (L70); null=`False`, blank=`True`, default=`list` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=3`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=3`

### purchasing.`Part`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/purchasing/models.py:L135-L169` | DB Table: `purchasing_part` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/purchasing/models.py:L91-L123` | DB Table: `purchasing_part` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `category` | **`CharField`** (L136); max_length=`20`; null=`False`, blank=`False`, default=`PartCategory.OTHER`; choices=[`brakes` (BRAKES), `wheels_tyres` (WHEELS_TYRES), `chassis_body` (CHASSIS_BODY), `suspension` (SUSPENSION), `steering` (STEERING), `drivetrain` (DRIVETRAIN), `engine_tractive` (ENGINE_TRACTIVE), `workshop` (WORKSHOP), `low_voltage` (LOW_VOLTAGE), `operations` (OPERATIONS), `other` (OTHER)]; index=Meta index (1) | **`CharField`** (L92); max_length=`20`; null=`False`, blank=`False`, default=`PartCategory.OTHER`; choices=[`brakes` (BRAKES), `wheels_tyres` (WHEELS_TYRES), `chassis_body` (CHASSIS_BODY), `suspension` (SUSPENSION), `steering` (STEERING), `drivetrain` (DRIVETRAIN), `engine_tractive` (ENGINE_TRACTIVE), `workshop` (WORKSHOP), `low_voltage` (LOW_VOLTAGE), `operations` (OPERATIONS), `other` (OTHER)]; index=Meta index (1) | Identical | None |
| `name` | **`CharField`** (L137); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L93); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `description` | **`TextField`** (L138); null=`False`, blank=`True`, default=`None` | **`TextField`** (L94); null=`False`, blank=`True`, default=`None` | Identical | None |
| `reference` | **`CharField`** (L139); max_length=`150`; null=`False`, blank=`True`, default=`None`; index=Meta index (1) | **`CharField`** (L95); max_length=`150`; null=`False`, blank=`True`, default=`None`; index=Meta index (1) | Identical | None |
| `quantity` | **`IntegerField`** (L140); null=`True`, blank=`True`, default=`None` | **`IntegerField`** (L96); null=`True`, blank=`True`, default=`None` | Identical | None |
| `material` | **`CharField`** (L141); max_length=`150`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L97); max_length=`150`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `process` | **`CharField`** (L143); max_length=`150`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L99); max_length=`150`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `subsystem` | **`ForeignKey`** (L144); target=`'subsystems.Subsystem'`; on_delete=`PROTECT`; related_name=`'parts'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('subsystem') | **`ForeignKey`** (L100); target=`'subsystems.Subsystem'`; on_delete=`PROTECT`; related_name=`'parts'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `org_unit` | **`ForeignKey`** (L148); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'parts'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('organisational unit') | **`ForeignKey`** (L104); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'parts'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `created_at` | **`DateTimeField`** (L152); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L108); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L153); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L109); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=2`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=2`

### purchasing.`PurchaseRequest`

- **Classification:** Significantly diverged
- **Project A:** `apps/purchasing/models.py:L172-L217` | DB Table: `purchasing_purchaserequest` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/purchasing/models.py:L126-L169` | DB Table: `purchasing_purchaserequest` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `part` | **`ForeignKey`** (L173); target=`Part`; on_delete=`PROTECT`; related_name=`'purchase_requests'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('part') | **`ForeignKey`** (L127); target=`Part`; on_delete=`PROTECT`; related_name=`'purchase_requests'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `requested_by` | **`ForeignKey`** (L176); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'purchase_requests'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('requested by') | **`ForeignKey`** (L128); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'purchase_requests'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `quantity` | **`PositiveIntegerField`** (L180); null=`False`, blank=`False`, default=`None` | **`PositiveIntegerField`** (L131); null=`False`, blank=`False`, default=`None` | Identical | None |
| `priority` | **`CharField`** (L181); max_length=`10`; null=`True`, blank=`True`, default=`None`; choices=[`low` (LOW), `medium` (MEDIUM), `high` (HIGH)] | **`CharField`** (L132); max_length=`10`; null=`True`, blank=`True`, default=`None`; choices=[`low` (LOW), `medium` (MEDIUM), `high` (HIGH)] | Identical | None |
| `requested_date` | **`DateField`** (L183); null=`True`, blank=`True`, default=`None` | **`DateField`** (L133); null=`True`, blank=`True`, default=`None` | Identical | None |
| `status` | **`CharField`** (L184); max_length=`20`; null=`False`, blank=`False`, default=`PurchaseStatus.A_VALIDER_CHEF`; choices=[`a_valider_chef` (A_VALIDER_CHEF), `a_valider_operations` (A_VALIDER_OPERATIONS), `a_commander` (A_COMMANDER), `en_commande` (EN_COMMANDE), `livre` (LIVRE), `annule` (ANNULE)]; index=Meta index (1) | **`CharField`** (L134); max_length=`20`; null=`False`, blank=`False`, default=`PurchaseStatus.A_COMMANDER`; choices=[`a_commander` (A_COMMANDER), `en_commande` (EN_COMMANDE), `livre` (LIVRE), `annule` (ANNULE)]; index=Meta index (1) | `default`: A=PurchaseStatus.A_VALIDER_CHEF vs B=PurchaseStatus.A_COMMANDER; `choices`: A=`a_valider_chef` (A_VALIDER_CHEF), `a_valider_operations` (A_VALIDER_OPERATIONS), `a_commander` (A_COMMANDER), `en_commande` (EN_COMMANDE), `livre` (LIVRE), `annule` (ANNULE) vs B=`a_commander` (A_COMMANDER), `en_commande` (EN_COMMANDE), `livre` (LIVRE), `annule` (ANNULE) | Nullability/default migration & serializer impact; Enum/state machine divergence |
| `org_unit` | **`ForeignKey`** (L189); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'purchase_requests'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('organisational unit') | *(missing)* | Project A only | Field absent from Project B schema |
| `subsystem` | **`ForeignKey`** (L193); target=`'subsystems.Subsystem'`; on_delete=`PROTECT`; related_name=`'purchase_requests'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('subsystem') | *(missing)* | Project A only | Field absent from Project B schema |
| `suggested_supplier` | **`ForeignKey`** (L198); target=`Supplier`; on_delete=`SET_NULL`; related_name=`'suggested_in'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('suggested supplier') | *(missing)* | Project A only | Field absent from Project B schema |
| `notes` | **`TextField`** (L202); null=`False`, blank=`True`, default=`None` | **`TextField`** (L135); null=`False`, blank=`True`, default=`None` | Identical | None |
| `created_at` | **`DateTimeField`** (L203); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L151); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L204); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L152); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |
| `bom_line` | *(missing)* | **`ForeignKey`** (L137); target=`'bom.BomLine'`; on_delete=`SET_NULL`; related_name=`'purchase_requests'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `bom_cost_item` | *(missing)* | **`ForeignKey`** (L144); target=`'bom.BomCostItem'`; on_delete=`SET_NULL`; related_name=`'purchase_requests'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=3`

### purchasing.`PurchaseRequestEvent` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/purchasing/models.py:L220-L244` | DB Table: `purchasing_purchaserequestevent` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `purchase_request` | **`ForeignKey`** (L224); target=`PurchaseRequest`; on_delete=`CASCADE`; related_name=`'events'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('purchase request') | *(missing)* | Project A only | Field absent from Project B schema |
| `action` | **`CharField`** (L227); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`requested` (REQUESTED), `approved` (APPROVED), `refused` (REFUSED), `ordered` (ORDERED), `order_cancelled` (ORDER_CANCELLED), `received` (RECEIVED), `partly_received` (PARTLY_RECEIVED), `closed_short` (CLOSED_SHORT), `cancelled` (CANCELLED)] | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L229); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`a_valider_chef` (A_VALIDER_CHEF), `a_valider_operations` (A_VALIDER_OPERATIONS), `a_commander` (A_COMMANDER), `en_commande` (EN_COMMANDE), `livre` (LIVRE), `annule` (ANNULE)] | *(missing)* | Project A only | Field absent from Project B schema |
| `actor` | **`ForeignKey`** (L230); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('by') | *(missing)* | Project A only | Field absent from Project B schema |
| `comment` | **`TextField`** (L233); null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `quantity` | **`PositiveIntegerField`** (L235); null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L236); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=['created_at', 'id']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### purchasing.`ShippingAddress`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/purchasing/models.py:L247-L261` | DB Table: `purchasing_shippingaddress` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/purchasing/models.py:L172-L182` | DB Table: `purchasing_shippingaddress` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `country` | **`CharField`** (L248); max_length=`150`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L173); max_length=`150`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `address` | **`TextField`** (L249); null=`False`, blank=`False`, default=`None` | **`TextField`** (L174); null=`False`, blank=`False`, default=`None` | Identical | None |
| `contacted_by` | **`ForeignKey`** (L250); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'shipping_addresses'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('contacted by') | **`ForeignKey`** (L175); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'shipping_addresses'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `created_at` | **`DateTimeField`** (L254); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L179); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### purchasing.`OrderBatch` (Project A only)

- **Classification:** Project A only
- **Project A:** `apps/purchasing/models.py:L264-L282` | DB Table: `purchasing_orderbatch` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** Not present

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `supplier` | **`ForeignKey`** (L269); target=`Supplier`; on_delete=`PROTECT`; related_name=`'order_batches'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('supplier') | *(missing)* | Project A only | Field absent from Project B schema |
| `created_by` | **`ForeignKey`** (L272); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('by') | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L275); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### purchasing.`PurchaseOrder`

- **Classification:** Significantly diverged
- **Project A:** `apps/purchasing/models.py:L285-L388` | DB Table: `purchasing_purchaseorder` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__, billed_quantity, save`
- **Project B:** `apps/purchasing/models.py:L185-L241` | DB Table: `purchasing_purchaseorder` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__, save`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `purchase_request` | **`ForeignKey`** (L286); target=`PurchaseRequest`; on_delete=`PROTECT`; related_name=`'orders'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('purchase request') | **`ForeignKey`** (L186); target=`PurchaseRequest`; on_delete=`PROTECT`; related_name=`'orders'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `supplier` | **`ForeignKey`** (L289); target=`Supplier`; on_delete=`PROTECT`; related_name=`'orders'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('supplier') | **`ForeignKey`** (L189); target=`Supplier`; on_delete=`PROTECT`; related_name=`'orders'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `shipping_address` | **`ForeignKey`** (L292); target=`ShippingAddress`; on_delete=`PROTECT`; related_name=`'orders'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('shipping address') | **`ForeignKey`** (L190); target=`ShippingAddress`; on_delete=`PROTECT`; related_name=`'orders'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `batch` | **`ForeignKey`** (L298); target=`OrderBatch`; on_delete=`PROTECT`; related_name=`'orders'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('grouped order') | *(missing)* | Project A only | Field absent from Project B schema |
| `quantity_received` | **`PositiveIntegerField`** (L304); null=`False`, blank=`False`, default=`0` | *(missing)* | Project A only | Field absent from Project B schema |
| `currency` | **`CharField`** (L306); max_length=`3`; null=`False`, blank=`False`, default=`Currency.DZD`; choices=[`DZD` (DZD), `EUR` (EUR), `USD` (USD), `GBP` (GBP), `CNY` (CNY)] | *(missing)* | Project A only | Field absent from Project B schema |
| `exchange_rate` | **`DecimalField`** (L309); precision=`(12, 4)`; null=`False`, blank=`False`, default=`1` | *(missing)* | Project A only | Field absent from Project B schema |
| `unit_price` | **`DecimalField`** (L310); precision=`(12, 2)`; null=`True`, blank=`True`, default=`None` | **`DecimalField`** (L193); precision=`(12, 2)`; null=`True`, blank=`True`, default=`None` | Identical | None |
| `delivery_cost` | **`DecimalField`** (L311); precision=`(12, 2)`; null=`False`, blank=`False`, default=`0` | **`DecimalField`** (L194); precision=`(12, 2)`; null=`False`, blank=`False`, default=`0` | Identical | None |
| `customs_cost` | **`DecimalField`** (L312); precision=`(12, 2)`; null=`False`, blank=`False`, default=`0` | **`DecimalField`** (L195); precision=`(12, 2)`; null=`False`, blank=`False`, default=`0` | Identical | None |
| `total_price` | **`DecimalField`** (L314); precision=`(12, 2)`; null=`True`, blank=`True`, default=`None` | **`DecimalField`** (L197); precision=`(12, 2)`; null=`True`, blank=`True`, default=`None` | Identical | None |
| `total_price_dzd` | **`DecimalField`** (L316); precision=`(14, 2)`; null=`True`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `ordered_at` | **`DateField`** (L319); null=`True`, blank=`True`, default=`None` | **`DateField`** (L198); null=`True`, blank=`True`, default=`None` | Identical | None |
| `estimated_delivery_date` | **`DateField`** (L320); null=`True`, blank=`True`, default=`None` | **`DateField`** (L199); null=`True`, blank=`True`, default=`None` | Identical | None |
| `actual_delivery_date` | **`DateField`** (L321); null=`True`, blank=`True`, default=`None` | **`DateField`** (L200); null=`True`, blank=`True`, default=`None` | Identical | None |
| `status` | **`CharField`** (L322); max_length=`20`; null=`False`, blank=`False`, default=`PurchaseStatus.EN_COMMANDE`; choices=[`a_valider_chef` (A_VALIDER_CHEF), `a_valider_operations` (A_VALIDER_OPERATIONS), `a_commander` (A_COMMANDER), `en_commande` (EN_COMMANDE), `livre` (LIVRE), `annule` (ANNULE)]; index=Meta index (1) | **`CharField`** (L201); max_length=`20`; null=`False`, blank=`False`, default=`PurchaseStatus.EN_COMMANDE`; choices=[`a_commander` (A_COMMANDER), `en_commande` (EN_COMMANDE), `livre` (LIVRE), `annule` (ANNULE)]; index=Meta index (1) | `choices`: A=`a_valider_chef` (A_VALIDER_CHEF), `a_valider_operations` (A_VALIDER_OPERATIONS), `a_commander` (A_COMMANDER), `en_commande` (EN_COMMANDE), `livre` (LIVRE), `annule` (ANNULE) vs B=`a_commander` (A_COMMANDER), `en_commande` (EN_COMMANDE), `livre` (LIVRE), `annule` (ANNULE) | Enum/state machine divergence |
| `created_at` | **`DateTimeField`** (L325); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L202); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L326); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L203); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=10`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=6`, `indexes=1`

### purchasing.`Invoice`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/purchasing/models.py:L391-L410` | DB Table: `purchasing_invoice` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/purchasing/models.py:L244-L259` | DB Table: `purchasing_invoice` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `supplier` | **`ForeignKey`** (L392); target=`Supplier`; on_delete=`PROTECT`; related_name=`'invoices'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('supplier') | **`ForeignKey`** (L245); target=`Supplier`; on_delete=`PROTECT`; related_name=`'invoices'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `reference` | **`CharField`** (L395); max_length=`150`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L246); max_length=`150`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `total_amount` | **`DecimalField`** (L396); precision=`(12, 2)`; null=`False`, blank=`False`, default=`None` | **`DecimalField`** (L247); precision=`(12, 2)`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `issued_at` | **`DateField`** (L397); null=`True`, blank=`True`, default=`None`; index=Meta index (1) | **`DateField`** (L248); null=`True`, blank=`True`, default=`None`; index=Meta index (1) | Identical | None |
| `created_at` | **`DateTimeField`** (L398); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L249); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=1`

### purchasing.`InvoiceLineItem`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/purchasing/models.py:L413-L432` | DB Table: `purchasing_invoicelineitem` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/purchasing/models.py:L262-L277` | DB Table: `purchasing_invoicelineitem` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `invoice` | **`ForeignKey`** (L414); target=`Invoice`; on_delete=`CASCADE`; related_name=`'line_items'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('invoice') | **`ForeignKey`** (L263); target=`Invoice`; on_delete=`CASCADE`; related_name=`'line_items'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `description` | **`TextField`** (L417); null=`False`, blank=`False`, default=`None` | **`TextField`** (L264); null=`False`, blank=`False`, default=`None` | Identical | None |
| `quantity` | **`DecimalField`** (L418); precision=`(12, 3)`; null=`False`, blank=`False`, default=`None` | **`DecimalField`** (L265); precision=`(12, 3)`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `unit_price` | **`DecimalField`** (L419); precision=`(12, 2)`; null=`False`, blank=`False`, default=`None` | **`DecimalField`** (L266); precision=`(12, 2)`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `total_price` | **`DecimalField`** (L420); precision=`(12, 2)`; null=`False`, blank=`False`, default=`None` | **`DecimalField`** (L267); precision=`(12, 2)`; null=`False`, blank=`False`, default=`None` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=3`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=3`, `indexes=0`

## App: `inventory`

### inventory.`StockItem`

- **Classification:** Equivalent with differences
- **Project A:** `apps/inventory/models.py:L12-L43` | DB Table: `inventory_stockitem` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/inventory/models.py:L10-L38` | DB Table: `inventory_stockitem` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `part` | **`ForeignKey`** (L13); target=`'purchasing.Part'`; on_delete=`PROTECT`; related_name=`'stock_items'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1); verbose_name=_('part') | **`ForeignKey`** (L11); target=`'purchasing.Part'`; on_delete=`PROTECT`; related_name=`'stock_items'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `quantity_available` | **`IntegerField`** (L16); null=`False`, blank=`False`, default=`0` | **`IntegerField`** (L14); null=`False`, blank=`False`, default=`0` | Identical | None |
| `location` | **`CharField`** (L17); max_length=`255`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L16); max_length=`255`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `min_threshold` | **`IntegerField`** (L18); null=`False`, blank=`False`, default=`0`; index=Meta index (1) | **`IntegerField`** (L17); null=`False`, blank=`False`, default=`0`; index=Meta index (1) | Identical | None |
| `updated_at` | **`DateTimeField`** (L19); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L18); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |
| `unit` | *(missing)* | **`CharField`** (L15); max_length=`50`; null=`False`, blank=`True`, default=`'pcs'` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=3`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=1`

### inventory.`StockMovement`

- **Classification:** Significantly diverged
- **Project A:** `apps/inventory/models.py:L46-L91` | DB Table: `inventory_stockmovement` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/inventory/models.py:L41-L82` | DB Table: `inventory_stockmovement` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `stock_item` | **`ForeignKey`** (L47); target=`StockItem`; on_delete=`PROTECT`; related_name=`'movements'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('stock item') | **`ForeignKey`** (L42); target=`StockItem`; on_delete=`PROTECT`; related_name=`'movements'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `movement_type` | **`CharField`** (L50); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`in` (IN), `out` (OUT), `adjustment` (ADJUSTMENT)] | **`CharField`** (L43); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`in` (IN), `out` (OUT), `adjustment` (ADJUSTMENT)] | Identical | None |
| `quantity` | **`IntegerField`** (L52); null=`False`, blank=`False`, default=`None` | **`IntegerField`** (L45); null=`False`, blank=`False`, default=`None` | Identical | None |
| `related_purchase_order` | **`ForeignKey`** (L53); target=`'purchasing.PurchaseOrder'`; on_delete=`PROTECT`; related_name=`'stock_movements'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('related purchase order') | **`ForeignKey`** (L46); target=`'purchasing.PurchaseOrder'`; on_delete=`PROTECT`; related_name=`'stock_movements'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `related_task` | **`ForeignKey`** (L57); target=`'tasks.Task'`; on_delete=`SET_NULL`; related_name=`'stock_movements'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('related task') | **`ForeignKey`** (L50); target=`'tasks.Task'`; on_delete=`SET_NULL`; related_name=`'stock_movements'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `moved_by` | **`ForeignKey`** (L61); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'stock_movements'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('moved by') | **`ForeignKey`** (L59); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'stock_movements'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `handed_to` | **`ForeignKey`** (L65); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'stock_received'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('handed to') | *(missing)* | Project A only | Field absent from Project B schema |
| `moved_at` | **`DateTimeField`** (L70); null=`False`, blank=`False`, default=`timezone.now`; index=Meta index (1) | **`DateTimeField`** (L62); null=`False`, blank=`True`, default=`auto_now_add=True`; index=Meta index (1) | `default`: A=timezone.now vs B=None; `auto_now_add`: A=None vs B=True | Nullability/default migration & serializer impact |
| `notes` | **`TextField`** (L71); null=`False`, blank=`True`, default=`None` | **`TextField`** (L63); null=`False`, blank=`True`, default=`None` | Identical | None |
| `created_at` | **`DateTimeField`** (L73); null=`False`, blank=`True`, default=`auto_now_add=True` | *(missing)* | Project A only | Field absent from Project B schema |
| `deliverable` | *(missing)* | **`ForeignKey`** (L54); target=`'task_management.Deliverable'`; on_delete=`SET_NULL`; related_name=`'stock_movements'`; null=`True`, blank=`True`, default=`None`; index=Meta index (1) | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=2`

