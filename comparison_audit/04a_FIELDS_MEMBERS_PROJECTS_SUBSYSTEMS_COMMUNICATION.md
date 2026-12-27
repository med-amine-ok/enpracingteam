# 04A — Field-Level Database Comparison: Members, Projects, Subsystems & Communication

> **Apps covered:** `members`, `projects`, `subsystems`, `communication`.
> **Convention:** Every explicit field on every model is listed with all applicable attributes (`type`, `null`, `blank`, `default`, `unique`, `PK`, `choices`, `max_length`, `precision`, `target`, `on_delete`, `related_name`, `index`, `help_text`, `validators`, `db_column`, `upload_to`, `editable`, `GENERATED`, `verbose_name`). Implicit `id` (`BigAutoField`, PK) is noted whenever no custom `primary_key=True` field is declared. On `members.Member`, inherited fields from `AbstractBaseUser` (`password`, `last_login`) and `PermissionsMixin` (`is_superuser`, `groups`, `user_permissions`) are also documented.

## App: `members`

### members.`LoginOTP`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/members/models.py:L17-L71` | DB Table: `members_loginotp` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__, _hash, generate_code, issue, is_valid, check_code`
- **Project B:** `apps/members/models.py:L14-L64` | DB Table: `members_loginotp` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__, _hash, generate_code, issue, is_valid, check_code`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `member` | **`ForeignKey`** (L19); target=`settings.AUTH_USER_MODEL`; on_delete=`CASCADE`; related_name=`'login_otps'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1); verbose_name=_('member') | **`ForeignKey`** (L16); target=`settings.AUTH_USER_MODEL`; on_delete=`CASCADE`; related_name=`'login_otps'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `code_hash` | **`CharField`** (L22); max_length=`64`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L17); max_length=`64`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `created_at` | **`DateTimeField`** (L23); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L18); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `expires_at` | **`DateTimeField`** (L24); null=`False`, blank=`False`, default=`None` | **`DateTimeField`** (L19); null=`False`, blank=`False`, default=`None` | Identical | None |
| `attempts` | **`PositiveSmallIntegerField`** (L25); null=`False`, blank=`False`, default=`0` | **`PositiveSmallIntegerField`** (L20); null=`False`, blank=`False`, default=`0` | Identical | None |
| `used_at` | **`DateTimeField`** (L26); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L21); null=`True`, blank=`True`, default=`None` | Identical | None |
| `requested_ip` | **`GenericIPAddressField`** (L27); null=`True`, blank=`True`, default=`None` | **`GenericIPAddressField`** (L22); null=`True`, blank=`True`, default=`None` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=1`

### members.`Member`

- **Classification:** Significantly diverged
- **Project A:** `apps/members/models.py:L167-L221` | DB Table: `members_member` | Bases: `AbstractBaseUser, PermissionsMixin` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/members/models.py:L153-L186` | DB Table: `members_member` | Bases: `AbstractBaseUser, PermissionsMixin` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Inherited Django Auth Fields (both A and B via `AbstractBaseUser`, `PermissionsMixin`):** `password` (`CharField(max_length=128)`), `last_login` (`DateTimeField(null=True, blank=True)`), `is_superuser` (`BooleanField(default=False)`), `groups` (`ManyToManyField(auth.Group, blank=True)`), `user_permissions` (`ManyToManyField(auth.Permission, blank=True)`).

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `code` | **`SlugField`** (L168); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | **`SlugField`** (L154); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | Identical | None |
| `first_name` | **`CharField`** (L169); max_length=`150`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L155); max_length=`150`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `last_name` | **`CharField`** (L170); max_length=`150`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L156); max_length=`150`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `email` | **`EmailField`** (L171); null=`False`, blank=`False`, default=`None`; unique=`True` | **`EmailField`** (L157); null=`False`, blank=`False`, default=`None`; unique=`True` | Identical | None |
| `phone` | **`CharField`** (L172); max_length=`50`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L158); max_length=`50`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `facebook_url` | **`URLField`** (L173); max_length=`500`; null=`False`, blank=`True`, default=`None` | **`URLField`** (L159); max_length=`500`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `skill` | **`CharField`** (L174); max_length=`255`; null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `status` | **`CharField`** (L175); max_length=`20`; null=`False`, blank=`False`, default=`MemberStatus.ACTIVE`; choices=[`active` (ACTIVE), `alumni` (ALUMNI), `on_leave` (ON_LEAVE)]; index=Meta index (1) | **`CharField`** (L163); max_length=`20`; null=`False`, blank=`False`, default=`MemberStatus.ACTIVE`; choices=[`active` (ACTIVE), `alumni` (ALUMNI), `on_leave` (ON_LEAVE)]; index=Meta index (1) | Identical | None |
| `join_date` | **`DateField`** (L178); null=`True`, blank=`True`, default=`None` | **`DateField`** (L166); null=`True`, blank=`True`, default=`None` | Identical | None |
| `study_level` | **`CharField`** (L179); max_length=`20`; null=`False`, blank=`True`, default=`None`; choices=[`prep_1` (PREP_1), `prep_2` (PREP_2), `year_3` (YEAR_3), `year_4` (YEAR_4), `year_5` (YEAR_5), `postgraduate` (POSTGRADUATE), `other` (OTHER)] | *(missing)* | Project A only | Field absent from Project B schema |
| `study_field` | **`CharField`** (L180); max_length=`150`; null=`False`, blank=`True`, default=`None` | *(missing)* | Project A only | Field absent from Project B schema |
| `race_number` | **`PositiveSmallIntegerField`** (L182); null=`True`, blank=`True`, default=`None`; validators=`[MinValueValidator(1), MaxValueValidator(99)]` | *(missing)* | Project A only | Field absent from Project B schema |
| `language` | **`CharField`** (L187); max_length=`10`; null=`False`, blank=`True`, default=`''`; choices=[fr=Français, en=English, ar=العربية] | *(missing)* | Project A only | Field absent from Project B schema |
| `muted_email_topics` | **`JSONField`** (L189); null=`False`, blank=`True`, default=`list` | *(missing)* | Project A only | Field absent from Project B schema |
| `is_active` | **`BooleanField`** (L193); null=`False`, blank=`True`, default=`True` | **`BooleanField`** (L170); null=`False`, blank=`True`, default=`True` | Identical | None |
| `is_staff` | **`BooleanField`** (L194); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L171); null=`False`, blank=`True`, default=`False` | Identical | None |
| `created_at` | **`DateTimeField`** (L196); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L173); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L197); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L174); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |
| `number` | *(missing)* | **`PositiveIntegerField`** (L160); null=`True`, blank=`True`, default=`None`; unique=`True` | Project B only | Field absent from Project A schema |
| `academic_year` | *(missing)* | **`CharField`** (L161); max_length=`20`; null=`False`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `skills` | *(missing)* | **`JSONField`** (L162); null=`False`, blank=`True`, default=`list` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=1`

### members.`AlumniProfile`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/members/models.py:L224-L241` | DB Table: `members_alumniprofile` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/members/models.py:L189-L202` | DB Table: `members_alumniprofile` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `member` | **`OneToOneField`** (L225); target=`Member`; on_delete=`CASCADE`; related_name=`'alumni_profile'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index; verbose_name=_('member') | **`OneToOneField`** (L190); target=`Member`; on_delete=`CASCADE`; related_name=`'alumni_profile'`; null=`False`, blank=`False`, default=`None`; unique=`True`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `graduation_year` | **`IntegerField`** (L228); null=`True`, blank=`True`, default=`None` | **`IntegerField`** (L193); null=`True`, blank=`True`, default=`None` | Identical | None |
| `current_position` | **`CharField`** (L229); max_length=`255`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L194); max_length=`255`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `current_company` | **`CharField`** (L230); max_length=`255`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L195); max_length=`255`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `linkedin_url` | **`URLField`** (L231); null=`False`, blank=`True`, default=`None` | **`URLField`** (L196); null=`False`, blank=`True`, default=`None` | Identical | None |
| `willing_to_mentor` | **`BooleanField`** (L232); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L197); null=`False`, blank=`True`, default=`False` | Identical | None |
| `created_at` | **`DateTimeField`** (L233); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L198); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L234); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L199); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### members.`Role`

- **Classification:** Significantly diverged
- **Project A:** `apps/members/models.py:L246-L263` | DB Table: `members_role` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/members/models.py:L207-L260` | DB Table: `members_role` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `code` | **`SlugField`** (L247); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | **`SlugField`** (L208); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | Identical | None |
| `name` | **`CharField`** (L248); max_length=`150`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L209); max_length=`150`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `role_type` | **`CharField`** (L249); max_length=`30`; null=`False`, blank=`False`, default=`None`; choices=[`admin` (ADMIN), `head_of_department` (HEAD_OF_DEPARTMENT), `member` (MEMBER)] | **`CharField`** (L210); max_length=`30`; null=`False`, blank=`False`, default=`None`; choices=[`admin` (ADMIN), `head_of_department` (HEAD_OF_DEPARTMENT), `member` (MEMBER)] | Identical | None |
| `scope` | **`CharField`** (L250); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`club` (CLUB), `fs_team` (FS_TEAM)] | **`CharField`** (L211); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`club` (CLUB), `fs_team` (FS_TEAM), `technical_project` (TECHNICAL_PROJECT)] | `choices`: A=`club` (CLUB), `fs_team` (FS_TEAM) vs B=`club` (CLUB), `fs_team` (FS_TEAM), `technical_project` (TECHNICAL_PROJECT) | Enum/state machine divergence |
| `is_leadership` | **`BooleanField`** (L251); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L233); null=`False`, blank=`True`, default=`False` | Identical | None |
| `can_be_project_manager` | **`BooleanField`** (L252); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L235); null=`False`, blank=`True`, default=`False` | Identical | None |
| `created_at` | **`DateTimeField`** (L253); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L237); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `project` | *(missing)* | **`ForeignKey`** (L213); target=`'projects.Project'`; on_delete=`CASCADE`; related_name=`'custom_roles'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `permission_group` | *(missing)* | **`ForeignKey`** (L221); target=`'auth.Group'`; on_delete=`PROTECT`; related_name=`'erp_roles'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `default_scope_level` | *(missing)* | **`CharField`** (L228); max_length=`20`; null=`False`, blank=`False`, default=`RoleScopeLevel.DEPARTMENT`; choices=[`global` (GLOBAL), `branch` (BRANCH), `project` (PROJECT), `department` (DEPARTMENT), `subsystem` (SUBSYSTEM)] | Project B only | Field absent from Project A schema |
| `grants_executive_bureau` | *(missing)* | **`BooleanField`** (L234); null=`False`, blank=`True`, default=`False` | Project B only | Field absent from Project A schema |
| `is_system_seeded` | *(missing)* | **`BooleanField`** (L236); null=`False`, blank=`True`, default=`False` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=2`

### members.`OrgUnit`

- **Classification:** Significantly diverged
- **Project A:** `apps/members/models.py:L266-L302` | DB Table: `members_orgunit` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__, descendant_ids`
- **Project B:** `apps/members/models.py:L263-L353` | DB Table: `members_orgunit` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__, descendant_ids, ancestor_ids, owning_technical_team`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `code` | **`SlugField`** (L267); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | **`SlugField`** (L264); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | Identical | None |
| `name` | **`CharField`** (L268); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L265); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `type` | **`CharField`** (L269); max_length=`30`; null=`False`, blank=`False`, default=`None`; choices=[`root` (ROOT), `governing_body` (GOVERNING_BODY), `club_department` (CLUB_DEPARTMENT), `club_pole` (CLUB_POLE), `fs_team` (FS_TEAM), `fs_department` (FS_DEPARTMENT)]; index=Meta index (1) | **`CharField`** (L266); max_length=`30`; null=`False`, blank=`False`, default=`None`; choices=[`root` (ROOT), `governing_body` (GOVERNING_BODY), `club_department` (CLUB_DEPARTMENT), `club_pole` (CLUB_POLE), `fs_team` (FS_TEAM), `fs_department` (FS_DEPARTMENT), `technical_team` (TECHNICAL_TEAM), `technical_department` (TECHNICAL_DEPARTMENT)]; index=Meta index (1) | `choices`: A=`root` (ROOT), `governing_body` (GOVERNING_BODY), `club_department` (CLUB_DEPARTMENT), `club_pole` (CLUB_POLE), `fs_team` (FS_TEAM), `fs_department` (FS_DEPARTMENT) vs B=`root` (ROOT), `governing_body` (GOVERNING_BODY), `club_department` (CLUB_DEPARTMENT), `club_pole` (CLUB_POLE), `fs_team` (FS_TEAM), `fs_department` (FS_DEPARTMENT), `technical_team` (TECHNICAL_TEAM), `technical_department` (TECHNICAL_DEPARTMENT) | Enum/state machine divergence |
| `parent` | **`ForeignKey`** (L270); target=`'self'`; on_delete=`PROTECT`; related_name=`'children'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('parent unit') | **`ForeignKey`** (L267); target=`'self'`; on_delete=`PROTECT`; related_name=`'children'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `description` | **`TextField`** (L275); null=`False`, blank=`True`, default=`None` | **`TextField`** (L275); null=`False`, blank=`True`, default=`None` | Identical | None |
| `is_temporary` | **`BooleanField`** (L276); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L270); null=`False`, blank=`True`, default=`False` | Identical | None |
| `is_active` | **`BooleanField`** (L277); null=`False`, blank=`True`, default=`True` | **`BooleanField`** (L271); null=`False`, blank=`True`, default=`True` | Identical | None |
| `created_at` | **`DateTimeField`** (L278); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L273); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L279); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L274); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |
| `is_system_seeded` | *(missing)* | **`BooleanField`** (L272); null=`False`, blank=`True`, default=`False` | Project B only | Field absent from Project A schema |
| `short_name` | *(missing)* | **`CharField`** (L276); max_length=`20`; null=`False`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `head_member` | *(missing)* | **`ForeignKey`** (L277); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'headed_units'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=3`, `indexes=1`

### members.`Membership`

- **Classification:** Equivalent with differences
- **Project A:** `apps/members/models.py:L305-L377` | DB Table: `members_membership` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__, clean`
- **Project B:** `apps/members/models.py:L356-L407` | DB Table: `members_membership` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `member` | **`ForeignKey`** (L306); target=`Member`; on_delete=`PROTECT`; related_name=`'memberships'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | **`ForeignKey`** (L357); target=`Member`; on_delete=`PROTECT`; related_name=`'memberships'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `org_unit` | **`ForeignKey`** (L309); target=`OrgUnit`; on_delete=`PROTECT`; related_name=`'memberships'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1); verbose_name=_('organisational unit') | **`ForeignKey`** (L360); target=`OrgUnit`; on_delete=`PROTECT`; related_name=`'memberships'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `role` | **`ForeignKey`** (L312); target=`Role`; on_delete=`PROTECT`; related_name=`'memberships'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('role') | **`ForeignKey`** (L363); target=`Role`; on_delete=`PROTECT`; related_name=`'memberships'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `subsystem` | **`ForeignKey`** (L314); target=`'subsystems.Subsystem'`; on_delete=`SET_NULL`; related_name=`'memberships'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('home subsystem') | **`ForeignKey`** (L365); target=`'subsystems.Subsystem'`; on_delete=`SET_NULL`; related_name=`'memberships'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `member_level` | **`CharField`** (L319); max_length=`10`; null=`True`, blank=`True`, default=`None`; choices=[`main` (MAIN), `junior` (JUNIOR)]; index=Meta index (1) | **`CharField`** (L370); max_length=`10`; null=`True`, blank=`True`, default=`None`; choices=[`main` (MAIN), `junior` (JUNIOR)]; index=Meta index (1) | Identical | None |
| `start_date` | **`DateField`** (L322); null=`True`, blank=`True`, default=`None` | **`DateField`** (L373); null=`True`, blank=`True`, default=`None` | Identical | None |
| `end_date` | **`DateField`** (L323); null=`True`, blank=`True`, default=`None` | **`DateField`** (L374); null=`True`, blank=`True`, default=`None` | Identical | None |
| `is_primary` | **`BooleanField`** (L324); null=`False`, blank=`True`, default=`True` | **`BooleanField`** (L375); null=`False`, blank=`True`, default=`True` | Identical | None |
| `charter_exception` | **`TextField`** (L325); null=`False`, blank=`True`, default=`None`; help_text=_('Its reason, for a student of the preparatory classes outside the Media department.') | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L329); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L376); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=4`, `indexes=1`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=3`, `indexes=1`

## App: `projects`

### projects.`Project`

- **Classification:** Significantly diverged
- **Project A:** `apps/projects/models.py:L20-L69` | DB Table: `projects_project` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/projects/models.py:L30-L123` | DB Table: `projects_project` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `infer_project_kind, is_technical, save, __str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `code` | **`SlugField`** (L22); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | **`SlugField`** (L32); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | Identical | None |
| `name` | **`CharField`** (L23); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L33); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `key` | **`CharField`** (L25); max_length=`10`; null=`False`, blank=`True`, default=`''` | *(missing)* | Project A only | Field absent from Project B schema |
| `category` | **`CharField`** (L26); max_length=`30`; null=`False`, blank=`False`, default=`None`; choices=[`ic` (IC), `ev` (EV), `complementary_competition` (COMPLEMENTARY), `club_project` (CLUB)]; index=Meta index (1) | **`CharField`** (L34); max_length=`30`; null=`False`, blank=`False`, default=`None`; choices=[`formula_student` (FORMULA_STUDENT), `ic` (IC), `ev` (EV), `complementary_competition` (COMPLEMENTARY), `club_project` (CLUB)]; index=Meta index (1) | `choices`: A=`ic` (IC), `ev` (EV), `complementary_competition` (COMPLEMENTARY), `club_project` (CLUB) vs B=`formula_student` (FORMULA_STUDENT), `ic` (IC), `ev` (EV), `complementary_competition` (COMPLEMENTARY), `club_project` (CLUB) | Enum/state machine divergence |
| `org_unit` | **`ForeignKey`** (L28); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'projects'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('organisational unit') | **`ForeignKey`** (L48); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'projects'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `departments` | **`ManyToManyField`** (L33); target=`'members.OrgUnit'`; related_name=`'participating_projects'`; null=`False`, blank=`True`, default=`None`; verbose_name=_('departments involved') | *(missing)* | Project A only | Field absent from Project B schema |
| `description` | **`TextField`** (L36); null=`False`, blank=`True`, default=`None` | **`TextField`** (L51); null=`False`, blank=`True`, default=`None` | Identical | None |
| `start_date` | **`DateField`** (L37); null=`True`, blank=`True`, default=`None` | **`DateField`** (L52); null=`True`, blank=`True`, default=`None` | Identical | None |
| `end_date` | **`DateField`** (L38); null=`True`, blank=`True`, default=`None` | **`DateField`** (L53); null=`True`, blank=`True`, default=`None` | Identical | None |
| `status` | **`CharField`** (L39); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`planned` (PLANNED), `active` (ACTIVE), `completed` (COMPLETED), `on_hold` (ON_HOLD)]; index=Meta index (1) | **`CharField`** (L54); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`planned` (PLANNED), `active` (ACTIVE), `completed` (COMPLETED), `on_hold` (ON_HOLD)]; index=Meta index (1) | Identical | None |
| `project_manager` | **`ForeignKey`** (L40); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'managed_projects'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('project manager') | **`ForeignKey`** (L58); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'managed_projects'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `season` | **`ForeignKey`** (L46); target=`'task_management.Season'`; on_delete=`SET_NULL`; related_name=`'projects'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('season') | **`ForeignKey`** (L62); target=`'task_management.Season'`; on_delete=`SET_NULL`; related_name=`'projects'`; null=`True`, blank=`True`, default=`None`; index=Meta index (1) | `db_index`: A=None vs B=False | Schema constraint / indexing / column naming impact |
| `created_at` | **`DateTimeField`** (L50); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L67); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L51); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L68); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |
| `project_kind` | *(missing)* | **`CharField`** (L35); max_length=`30`; null=`False`, blank=`False`, default=`ProjectKind.CLUB`; choices=[`club` (CLUB), `technical_program` (TECHNICAL_PROGRAM), `technical_part` (TECHNICAL_PART), `technical_standalone` (TECHNICAL_STANDALONE)]; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `parent_project` | *(missing)* | **`ForeignKey`** (L40); target=`'self'`; on_delete=`PROTECT`; related_name=`'sub_projects'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `progress` | *(missing)* | **`PositiveSmallIntegerField`** (L55); null=`False`, blank=`False`, default=`0`; validators=`[MaxValueValidator(100)]` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=2`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=5`

### projects.`ProjectMember`

- **Classification:** Significantly diverged
- **Project A:** `apps/projects/models.py:L72-L97` | DB Table: `projects_projectmember` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/projects/models.py:L132-L214` | DB Table: `projects_projectmember` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `save, __str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `project` | **`ForeignKey`** (L73); target=`Project`; on_delete=`CASCADE`; related_name=`'members'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('project') | **`ForeignKey`** (L133); target=`Project`; on_delete=`CASCADE`; related_name=`'members'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `member` | **`ForeignKey`** (L76); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'project_memberships'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | **`ForeignKey`** (L134); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'project_memberships'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `role` | **`CharField`** (L79); max_length=`150`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L146); max_length=`150`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `start_date` | **`DateField`** (L80); null=`True`, blank=`True`, default=`None` | **`DateField`** (L167); null=`True`, blank=`True`, default=`None` | Identical | None |
| `end_date` | **`DateField`** (L81); null=`True`, blank=`True`, default=`None` | **`DateField`** (L168); null=`True`, blank=`True`, default=`None` | Identical | None |
| `is_active` | **`BooleanField`** (L82); null=`False`, blank=`True`, default=`True` | **`BooleanField`** (L169); null=`False`, blank=`True`, default=`True`; index=Meta index (2) | Identical | None |
| `created_at` | **`DateTimeField`** (L83); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L170); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `role_ref` | *(missing)* | **`ForeignKey`** (L138); target=`'members.Role'`; on_delete=`PROTECT`; related_name=`'project_memberships'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `scope_type` | *(missing)* | **`CharField`** (L147); max_length=`20`; null=`False`, blank=`False`, default=`ProjectMemberScope.PROJECT`; choices=[`project` (PROJECT), `department` (DEPARTMENT), `subsystem` (SUBSYSTEM)] | Project B only | Field absent from Project A schema |
| `org_unit` | *(missing)* | **`ForeignKey`** (L152); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'project_member_assignments'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `is_project_manager` | *(missing)* | **`BooleanField`** (L159); null=`False`, blank=`True`, default=`False` | Project B only | Field absent from Project A schema |
| `assigned_by` | *(missing)* | **`ForeignKey`** (L160); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'assigned_project_members'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `updated_at` | *(missing)* | **`DateTimeField`** (L171); null=`False`, blank=`True`, default=`auto_now=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=5`, `indexes=2`

### projects.`ProjectWizardDraft` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/projects/models.py:L228-L277` | DB Table: `projects_projectwizarddraft` | Bases: `models.Model` | PK: Explicit field
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `id` | *(missing)* | **`UUIDField`** (L237); null=`False`, blank=`False`, default=`uuid.uuid4`; unique=`True`; PK=`True`; editable=`False` | Project B only | Field absent from Project A schema |
| `created_by` | *(missing)* | **`ForeignKey`** (L238); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'wizard_drafts'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `workflow_type` | *(missing)* | **`CharField`** (L243); max_length=`20`; null=`False`, blank=`False`, default=`WizardWorkflowType.CLUB`; choices=[`club` (CLUB), `technical` (TECHNICAL)] | Project B only | Field absent from Project A schema |
| `status` | *(missing)* | **`CharField`** (L248); max_length=`20`; null=`False`, blank=`False`, default=`WizardDraftStatus.IN_PROGRESS`; choices=[`in_progress` (IN_PROGRESS), `committed` (COMMITTED), `discarded` (DISCARDED)]; index=Meta index (2) | Project B only | Field absent from Project A schema |
| `current_step` | *(missing)* | **`CharField`** (L253); max_length=`40`; null=`False`, blank=`False`, default=`'basics'` | Project B only | Field absent from Project A schema |
| `version` | *(missing)* | **`PositiveIntegerField`** (L254); null=`False`, blank=`False`, default=`1` | Project B only | Field absent from Project A schema |
| `payload` | *(missing)* | **`JSONField`** (L255); null=`False`, blank=`True`, default=`dict` | Project B only | Field absent from Project A schema |
| `committed_project` | *(missing)* | **`ForeignKey`** (L256); target=`Project`; on_delete=`SET_NULL`; related_name=`'source_wizard_drafts'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `idempotency_key` | *(missing)* | **`CharField`** (L263); max_length=`128`; null=`True`, blank=`True`, default=`None`; index=db_index=True | Project B only | Field absent from Project A schema |
| `commit_summary` | *(missing)* | **`JSONField`** (L264); null=`False`, blank=`True`, default=`dict` | Project B only | Field absent from Project A schema |
| `committed_at` | *(missing)* | **`DateTimeField`** (L265); null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `created_at` | *(missing)* | **`DateTimeField`** (L266); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |
| `updated_at` | *(missing)* | **`DateTimeField`** (L267); null=`False`, blank=`True`, default=`auto_now=True`; index=Meta index (1) | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['-updated_at']`, `db_table=default`, `constraints=0`, `indexes=2`

## App: `subsystems`

### subsystems.`Subsystem`

- **Classification:** Equivalent with differences
- **Project A:** `apps/subsystems/models.py:L22-L54` | DB Table: `subsystems_subsystem` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/subsystems/models.py:L27-L59` | DB Table: `subsystems_subsystem` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `code` | **`SlugField`** (L24); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | **`SlugField`** (L29); max_length=`100`; null=`True`, blank=`True`, default=`None`; unique=`True` | Identical | None |
| `name` | **`CharField`** (L25); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L30); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `project` | **`ForeignKey`** (L26); target=`'projects.Project'`; on_delete=`PROTECT`; related_name=`'subsystems'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('project') | **`ForeignKey`** (L32); target=`'projects.Project'`; on_delete=`PROTECT`; related_name=`'subsystems'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `org_unit` | **`ForeignKey`** (L30); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'subsystems'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('technical department') | **`ForeignKey`** (L36); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'subsystems'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `parent_subsystem` | **`ForeignKey`** (L34); target=`'self'`; on_delete=`PROTECT`; related_name=`'children'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('parent subsystem') | **`ForeignKey`** (L39); target=`'self'`; on_delete=`PROTECT`; related_name=`'children'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `status` | **`CharField`** (L38); max_length=`20`; null=`False`, blank=`False`, default=`SubsystemStatus.PLANNED`; choices=[`planned` (PLANNED), `active` (ACTIVE), `blocked` (BLOCKED), `complete` (COMPLETE)] | **`CharField`** (L42); max_length=`20`; null=`False`, blank=`False`, default=`SubsystemStatus.PLANNED`; choices=[`planned` (PLANNED), `active` (ACTIVE), `blocked` (BLOCKED), `complete` (COMPLETE)]; index=Meta index (1) | Identical | None |
| `created_at` | **`DateTimeField`** (L41); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L45); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L42); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L46); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |
| `description` | *(missing)* | **`TextField`** (L31); null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=1`

### subsystems.`LifecycleStep`

- **Classification:** Significantly diverged
- **Project A:** `apps/subsystems/models.py:L80-L101` | DB Table: `subsystems_lifecyclestep` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__, display_name`
- **Project B:** `apps/subsystems/models.py:L104-L146` | DB Table: `subsystems_lifecyclestep` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `step_order` | **`IntegerField`** (L81); null=`False`, blank=`False`, default=`None`; unique=`True` | **`IntegerField`** (L120); null=`False`, blank=`False`, default=`None` | `unique`: A=True vs B=False | Schema constraint / indexing / column naming impact |
| `name` | **`CharField`** (L82); max_length=`150`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L121); max_length=`150`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `applies_to_ic` | **`BooleanField`** (L83); null=`False`, blank=`True`, default=`True` | *(missing)* | Project A only | Field absent from Project B schema |
| `applies_to_ev` | **`BooleanField`** (L84); null=`False`, blank=`True`, default=`True` | *(missing)* | Project A only | Field absent from Project B schema |
| `requires_validation` | **`BooleanField`** (L87); null=`False`, blank=`True`, default=`False` | *(missing)* | Project A only | Field absent from Project B schema |
| `created_at` | **`DateTimeField`** (L88); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L124); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `project` | *(missing)* | **`ForeignKey`** (L113); target=`'projects.Project'`; on_delete=`CASCADE`; related_name=`'custom_lifecycle_steps'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `is_validation_step` | *(missing)* | **`BooleanField`** (L122); null=`False`, blank=`True`, default=`False` | Project B only | Field absent from Project A schema |
| `is_system_seeded` | *(missing)* | **`BooleanField`** (L123); null=`False`, blank=`True`, default=`False` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=['step_order']`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['step_order', 'id']`, `db_table=default`, `constraints=2`, `indexes=1`

### subsystems.`SubsystemStepProgress`

- **Classification:** Equivalent with differences
- **Project A:** `apps/subsystems/models.py:L104-L130` | DB Table: `subsystems_subsystemstepprogress` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/subsystems/models.py:L149-L198` | DB Table: `subsystems_subsystemstepprogress` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `effective_is_validation_step, __str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `subsystem` | **`ForeignKey`** (L105); target=`Subsystem`; on_delete=`CASCADE`; related_name=`'step_progress'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('subsystem') | **`ForeignKey`** (L157); target=`Subsystem`; on_delete=`CASCADE`; related_name=`'step_progress'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `lifecycle_step` | **`ForeignKey`** (L108); target=`LifecycleStep`; on_delete=`PROTECT`; related_name=`'progress_rows'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('lifecycle step') | **`ForeignKey`** (L158); target=`LifecycleStep`; on_delete=`PROTECT`; related_name=`'progress_rows'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `is_complete` | **`BooleanField`** (L111); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L163); null=`False`, blank=`True`, default=`False`; index=Meta index (1) | Identical | None |
| `completed_at` | **`DateTimeField`** (L112); null=`True`, blank=`True`, default=`None` | **`DateTimeField`** (L164); null=`True`, blank=`True`, default=`None` | Identical | None |
| `validated_by` | **`ForeignKey`** (L113); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'validated_steps'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('validated by') | **`ForeignKey`** (L165); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'validated_steps'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `notes` | **`TextField`** (L117); null=`False`, blank=`True`, default=`None` | **`TextField`** (L172); null=`False`, blank=`True`, default=`None` | Identical | None |
| `created_at` | **`DateTimeField`** (L118); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L173); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `step_order` | *(missing)* | **`PositiveIntegerField`** (L161); null=`False`, blank=`False`, default=`1`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `is_validation_step_override` | *(missing)* | **`BooleanField`** (L162); null=`True`, blank=`True`, default=`None` | Project B only | Field absent from Project A schema |
| `updated_at` | *(missing)* | **`DateTimeField`** (L174); null=`False`, blank=`True`, default=`auto_now=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=1`, `indexes=0`
- **Meta B:** `ordering=['step_order', 'id']`, `db_table=default`, `constraints=2`, `indexes=2`

### subsystems.`MemberSubsystem`

- **Classification:** Equivalent with differences
- **Project A:** `apps/subsystems/models.py:L133-L161` | DB Table: `subsystems_membersubsystem` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/subsystems/models.py:L201-L243` | DB Table: `subsystems_membersubsystem` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `is_active, __str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `subsystem` | **`ForeignKey`** (L135); target=`Subsystem`; on_delete=`CASCADE`; related_name=`'member_assignments'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('subsystem') | **`ForeignKey`** (L204); target=`Subsystem`; on_delete=`CASCADE`; related_name=`'member_assignments'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `member` | **`ForeignKey`** (L138); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'subsystem_assignments'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('member') | **`ForeignKey`** (L207); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'subsystem_assignments'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `member_level` | **`CharField`** (L141); max_length=`10`; null=`False`, blank=`False`, default=`None`; choices=[`main` (MAIN), `junior` (JUNIOR)] | **`CharField`** (L210); max_length=`10`; null=`False`, blank=`False`, default=`None`; choices=[`main` (MAIN), `junior` (JUNIOR)] | Identical | None |
| `start_date` | **`DateField`** (L142); null=`True`, blank=`True`, default=`None` | **`DateField`** (L211); null=`True`, blank=`True`, default=`None` | Identical | None |
| `end_date` | **`DateField`** (L143); null=`True`, blank=`True`, default=`None` | **`DateField`** (L212); null=`True`, blank=`True`, default=`None`; index=Meta index (1) | Identical | None |
| `note` | **`CharField`** (L144); max_length=`255`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L213); max_length=`255`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `created_at` | **`DateTimeField`** (L145); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L214); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=2`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=3`, `indexes=1`

### subsystems.`SubsystemStatusHistory` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/subsystems/models.py:L62-L101` | DB Table: `subsystems_subsystemstatushistory` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `subsystem` | *(missing)* | **`ForeignKey`** (L65); target=`Subsystem`; on_delete=`CASCADE`; related_name=`'status_history'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `from_status` | *(missing)* | **`CharField`** (L68); max_length=`20`; null=`True`, blank=`True`, default=`None`; choices=[`planned` (PLANNED), `active` (ACTIVE), `blocked` (BLOCKED), `complete` (COMPLETE)] | Project B only | Field absent from Project A schema |
| `to_status` | *(missing)* | **`CharField`** (L71); max_length=`20`; null=`False`, blank=`False`, default=`None`; choices=[`planned` (PLANNED), `active` (ACTIVE), `blocked` (BLOCKED), `complete` (COMPLETE)] | Project B only | Field absent from Project A schema |
| `source` | *(missing)* | **`CharField`** (L72); max_length=`30`; null=`False`, blank=`False`, default=`SubsystemStatusSource.MANUAL`; choices=[`manual` (MANUAL), `work_order_activated` (WORK_ORDER_ACTIVATED), `lifecycle_step` (LIFECYCLE_STEP), `seed` (SEED)] | Project B only | Field absent from Project A schema |
| `work_order` | *(missing)* | **`ForeignKey`** (L77); target=`'task_management.WorkOrder'`; on_delete=`SET_NULL`; related_name=`'subsystem_status_changes'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `changed_by` | *(missing)* | **`ForeignKey`** (L84); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'subsystem_status_changes'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Project B only | Field absent from Project A schema |
| `reason` | *(missing)* | **`TextField`** (L91); null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `changed_at` | *(missing)* | **`DateTimeField`** (L92); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['-changed_at', '-id']`, `db_table=default`, `constraints=0`, `indexes=1`

## App: `communication`

### communication.`Announcement`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/communication/models.py:L5-L25` | DB Table: `communication_announcement` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/communication/models.py:L4-L22` | DB Table: `communication_announcement` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `title` | **`CharField`** (L6); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L5); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `body` | **`TextField`** (L7); null=`False`, blank=`False`, default=`None` | **`TextField`** (L6); null=`False`, blank=`False`, default=`None` | Identical | None |
| `posted_by` | **`ForeignKey`** (L8); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'announcements'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index; verbose_name=_('posted by') | **`ForeignKey`** (L7); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'announcements'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `org_unit` | **`ForeignKey`** (L12); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'announcements'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('organisational unit') | **`ForeignKey`** (L11); target=`'members.OrgUnit'`; on_delete=`PROTECT`; related_name=`'announcements'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `posted_at` | **`DateTimeField`** (L16); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L15); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=['-posted_at']`, `db_table=default`, `constraints=0`, `indexes=1`
- **Meta B:** `ordering=['-posted_at']`, `db_table=default`, `constraints=0`, `indexes=1`

### communication.`Notification`

- **Classification:** Significantly diverged
- **Project A:** `apps/communication/models.py:L90-L121` | DB Table: `communication_notification` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/communication/models.py:L25-L45` | DB Table: `communication_notification` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `member` | **`ForeignKey`** (L91); target=`'members.Member'`; on_delete=`CASCADE`; related_name=`'notifications'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (2); verbose_name=_('member') | **`ForeignKey`** (L26); target=`'members.Member'`; on_delete=`CASCADE`; related_name=`'notifications'`; null=`False`, blank=`False`, default=`None`; index=FK implicit index+Meta index (2) | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `kind` | **`CharField`** (L94); max_length=`30`; null=`False`, blank=`False`, default=`NotificationKind.MESSAGE`; choices=[`message` (MESSAGE), `task_assigned` (TASK_ASSIGNED), `task_commented` (TASK_COMMENTED), `task_blocked` (TASK_BLOCKED), `task_done` (TASK_DONE), `validation_requested` (VALIDATION_REQUESTED), `validation_signed` (VALIDATION_SIGNED), `task_due_soon` (TASK_DUE_SOON), `task_overdue` (TASK_OVERDUE), `purchase_approval_requested` (PURCHASE_APPROVAL_REQUESTED), `purchase_to_order` (PURCHASE_TO_ORDER), `purchase_updated` (PURCHASE_UPDATED), `stock_low` (STOCK_LOW), `budget_exceeded` (BUDGET_EXCEEDED), `task_submitted` (TASK_SUBMITTED), `task_validated` (TASK_VALIDATED), `task_revision` (TASK_REVISION), `blocker_declared` (BLOCKER_DECLARED), `blocker_updated` (BLOCKER_UPDATED), `meeting_scheduled` (MEETING_SCHEDULED), `meeting_updated` (MEETING_UPDATED), `meeting_reminder` (MEETING_REMINDER), `excuse_requested` (EXCUSE_REQUESTED), `excuse_decided` (EXCUSE_DECIDED), `action_assigned` (ACTION_ASSIGNED), `minutes_published` (MINUTES_PUBLISHED), `document_review_requested` (DOCUMENT_REVIEW_REQUESTED), `document_reviewed` (DOCUMENT_REVIEWED), `loan_requested` (LOAN_REQUESTED), `loan_decided` (LOAN_DECIDED), `loan_overdue` (LOAN_OVERDUE), `reservation_cancelled` (RESERVATION_CANCELLED), `certification_granted` (CERTIFICATION_GRANTED), `contribution_proposed` (CONTRIBUTION_PROPOSED), `contribution_decided` (CONTRIBUTION_DECIDED), `ranking_published` (RANKING_PUBLISHED), `ranking_to_publish` (RANKING_TO_PUBLISH), `warning_reported` (WARNING_REPORTED), `warning_issued` (WARNING_ISSUED), `exclusion_pending` (EXCLUSION_PENDING), `objective_set` (OBJECTIVE_SET), `training_planned` (TRAINING_PLANNED), `volunteering_to_validate` (VOLUNTEERING_TO_VALIDATE), `volunteering_decided` (VOLUNTEERING_DECIDED), `volunteering_reminder` (VOLUNTEERING_REMINDER), `work_event` (WORK_EVENT)] | *(missing)* | Project A only | Field absent from Project B schema |
| `actor` | **`ForeignKey`** (L96); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'+'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('by') | *(missing)* | Project A only | Field absent from Project B schema |
| `message` | **`CharField`** (L100); max_length=`500`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L29); max_length=`500`; null=`False`, blank=`False`, default=`None` | `blank`: A=True vs B=False | Nullability/default migration & serializer impact |
| `data` | **`JSONField`** (L102); null=`False`, blank=`True`, default=`dict` | *(missing)* | Project A only | Field absent from Project B schema |
| `is_read` | **`BooleanField`** (L103); null=`False`, blank=`True`, default=`False` | **`BooleanField`** (L30); null=`False`, blank=`True`, default=`False` | Identical | None |
| `related_entity_type` | **`CharField`** (L105); max_length=`50`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L32); max_length=`50`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `related_entity_id` | **`BigIntegerField`** (L106); null=`True`, blank=`True`, default=`None` | **`BigIntegerField`** (L33); null=`True`, blank=`True`, default=`None` | Identical | None |
| `created_at` | **`DateTimeField`** (L107); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L34); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |

- **Meta A:** `ordering=['-created_at', '-id']`, `db_table=default`, `constraints=0`, `indexes=2`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=2`

### communication.`MediaContact`

- **Classification:** Equivalent (i18n metadata only)
- **Project A:** `apps/communication/models.py:L124-L142` | DB Table: `communication_mediacontact` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`
- **Project B:** `apps/communication/models.py:L48-L62` | DB Table: `communication_mediacontact` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `journalist_name` | **`CharField`** (L125); max_length=`255`; null=`False`, blank=`False`, default=`None` | **`CharField`** (L49); max_length=`255`; null=`False`, blank=`False`, default=`None` | Identical | None |
| `channel_name` | **`CharField`** (L126); max_length=`255`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L50); max_length=`255`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `contact_info` | **`CharField`** (L127); max_length=`255`; null=`False`, blank=`True`, default=`None` | **`CharField`** (L51); max_length=`255`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `handled_by` | **`ForeignKey`** (L128); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'media_contacts'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index; verbose_name=_('handled by') | **`ForeignKey`** (L52); target=`'members.Member'`; on_delete=`PROTECT`; related_name=`'media_contacts'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index | Metadata only (verbose_name/help_text/i18n) | Schema identical; Project A adds i18n labels/help_text |
| `posted_video_link` | **`URLField`** (L132); max_length=`500`; null=`False`, blank=`True`, default=`None` | **`URLField`** (L56); max_length=`500`; null=`False`, blank=`True`, default=`None` | Identical | None |
| `remarks` | **`TextField`** (L133); null=`False`, blank=`True`, default=`None` | **`TextField`** (L57); null=`False`, blank=`True`, default=`None` | Identical | None |
| `created_at` | **`DateTimeField`** (L134); null=`False`, blank=`True`, default=`auto_now_add=True` | **`DateTimeField`** (L58); null=`False`, blank=`True`, default=`auto_now_add=True` | Identical | None |
| `updated_at` | **`DateTimeField`** (L135); null=`False`, blank=`True`, default=`auto_now=True` | **`DateTimeField`** (L59); null=`False`, blank=`True`, default=`auto_now=True` | Identical | None |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`

### communication.`NotificationLog` (Project B only)

- **Classification:** Project B only
- **Project A:** Not present
- **Project B:** `apps/communication/models.py:L84-L121` | DB Table: `communication_notificationlog` | Bases: `models.Model` | PK: Implicit `id` (`BigAutoField`, PK=True)
  - Methods/Properties: `__str__`

| Field | Project A | Project B | Difference | Impact |
|---|---|---|---|---|
| `event_type` | *(missing)* | **`CharField`** (L87); max_length=`50`; null=`False`, blank=`False`, default=`None`; choices=[`work_order_assigned` (WORK_ORDER_ASSIGNED), `deliverable_assigned` (DELIVERABLE_ASSIGNED), `work_order_proposed` (WORK_ORDER_PROPOSED), `deliverable_proposed` (DELIVERABLE_PROPOSED), `proposal_accepted` (PROPOSAL_ACCEPTED), `proposal_rejected` (PROPOSAL_REJECTED), `deliverable_started` (DELIVERABLE_STARTED), `deliverable_submitted` (DELIVERABLE_SUBMITTED), `deliverable_finished` (DELIVERABLE_FINISHED), `deliverable_reminder` (DELIVERABLE_REMINDER), `deliverable_late` (DELIVERABLE_LATE)]; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `recipient` | *(missing)* | **`ForeignKey`** (L88); target=`'members.Member'`; on_delete=`SET_NULL`; related_name=`'notification_logs'`; null=`True`, blank=`True`, default=`None`; index=FK implicit index+Meta index (1) | Project B only | Field absent from Project A schema |
| `recipient_email` | *(missing)* | **`EmailField`** (L95); null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `cc_emails` | *(missing)* | **`JSONField`** (L96); null=`False`, blank=`True`, default=`list` | Project B only | Field absent from Project A schema |
| `object_type` | *(missing)* | **`CharField`** (L97); max_length=`50`; null=`False`, blank=`True`, default=`''`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `object_id` | *(missing)* | **`BigIntegerField`** (L98); null=`True`, blank=`True`, default=`None`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `dedupe_key` | *(missing)* | **`CharField`** (L99); max_length=`120`; null=`False`, blank=`True`, default=`''`; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `subject` | *(missing)* | **`CharField`** (L100); max_length=`255`; null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `status` | *(missing)* | **`CharField`** (L101); max_length=`20`; null=`False`, blank=`False`, default=`NotificationLogStatus.SENT`; choices=[`sent` (SENT), `failed` (FAILED)]; index=Meta index (1) | Project B only | Field absent from Project A schema |
| `error` | *(missing)* | **`TextField`** (L106); null=`False`, blank=`True`, default=`''` | Project B only | Field absent from Project A schema |
| `sent_at` | *(missing)* | **`DateTimeField`** (L107); null=`False`, blank=`True`, default=`auto_now_add=True` | Project B only | Field absent from Project A schema |

- **Meta A:** `ordering=None`, `db_table=default`, `constraints=0`, `indexes=0`
- **Meta B:** `ordering=['-sent_at', '-id']`, `db_table=default`, `constraints=0`, `indexes=3`

