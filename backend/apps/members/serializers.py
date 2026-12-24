from django.contrib.auth.models import Group
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext_lazy as _
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.projects.models import Project
from apps.subsystems.models import Subsystem

from .access import (
    BUREAU_MEMBER_ROLE,
    CONTACT_FIELDS,
    RANKING_GROUP_NAMES,
    RANKING_ROLE_CODES,
    allowed_scopes_for,
    contact_access_for,
    is_club_admin,
    is_ranking_role,
)
from .authorization import access_context_for
from .models import (
    ALWAYS_EMAILED,
    AlumniProfile,
    EmailTopic,
    Member,
    MemberLevel,
    MemberRoleType,
    MemberStatus,
    Membership,
    OrgUnit,
    OrgUnitType,
    PREPARATORY_LEVELS,
    Role,
    RoleCapability,
    RoleScope,
    RoleScopeLevel,
    StudyLevel,
)
from .rules import charter_problems
from .services import GroupSyncService, MemberService, RANKING_GROUPS


def _viewer_can_see_ranking_memberships(request, target_member_id: int) -> bool:
    """
    Confidentiality guard: hide ranking memberships on directory/profile responses
    unless the viewer is viewing their own profile, is a Django superuser, or holds
    an active ranking role. Cached per request to avoid N+1 queries.
    """
    if request is None:
        return False
    user = getattr(request, "user", None)
    if not user or not user.is_authenticated:
        return False
    if user.is_superuser or user.pk == target_member_id:
        return True
    cached = getattr(request, "_viewer_has_ranking_role", None)
    if cached is None:
        cached = (
            Membership.objects.filter(member=user, end_date__isnull=True)
            .filter(
                Q(role__code__in=RANKING_ROLE_CODES)
                | Q(role__permission_group__name__in=RANKING_GROUP_NAMES)
            )
            .exists()
        )
        request._viewer_has_ranking_role = cached
    return cached


PERMISSION_GROUP_CATEGORIES = [
    ("operational", _("Operational")),
    ("ranking", _("Ranking")),
]


class PermissionGroupBriefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    name = serializers.CharField()
    category = serializers.ChoiceField(choices=PERMISSION_GROUP_CATEGORIES)


class PermissionGroupSerializer(PermissionGroupBriefSerializer):
    description = serializers.CharField()
    scope_summary = serializers.CharField()
    grants_django_admin_staff = serializers.BooleanField()
    permissions_count = serializers.IntegerField()


class MemberSummarySerializer(serializers.ModelSerializer):
    """A person inside other objects (manager, assignee, author, head): name only, never contact details."""

    class Meta:
        model = Member
        fields = ["id", "first_name", "last_name"]


class SubsystemBriefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    status = serializers.CharField()


class OrgUnitSummarySerializer(serializers.ModelSerializer):
    """A unit as shown inside other objects (owner of a project, department of a subsystem)."""

    class Meta:
        model = OrgUnit
        fields = ["id", "code", "name", "type"]
        read_only_fields = ["code"]


class OrgUnitSerializer(serializers.ModelSerializer):
    code = serializers.SlugField(max_length=100, required=False, allow_null=True, allow_blank=True)
    parent_name = serializers.CharField(source="parent.name", read_only=True, default=None, allow_null=True)
    head_member = serializers.SerializerMethodField()
    head_member_id = serializers.PrimaryKeyRelatedField(
        source="head_member",
        queryset=Member.objects.all(),
        write_only=True,
        required=False,
        allow_null=True,
    )
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = OrgUnit
        fields = [
            "id",
            "code",
            "name",
            "short_name",
            "type",
            "parent",
            "parent_name",
            "description",
            "head_member",
            "head_member_id",
            "member_count",
            "is_team_board",
            "is_temporary",
            "is_active",
            "is_system_seeded",
        ]
        read_only_fields = ["id", "is_team_board", "is_system_seeded"]

    @extend_schema_field(MemberSummarySerializer(allow_null=True))
    def get_head_member(self, obj):
        if not obj.head_member_id or obj.head_member is None:
            return None
        return MemberSummarySerializer(obj.head_member).data

    @extend_schema_field(serializers.IntegerField())
    def get_member_count(self, obj):
        count_map = self.context.get("org_unit_member_counts")
        if count_map is not None:
            return count_map.get(obj.id, 0)
        descendant_ids = obj.descendant_ids()
        return (
            Membership.objects.filter(
                org_unit_id__in=descendant_ids,
                end_date__isnull=True,
                member__is_active=True,
                member__status=MemberStatus.ACTIVE,
            )
            .values("member_id")
            .distinct()
            .count()
        )


class OrgUnitTreeSerializer(OrgUnitSerializer):
    children = serializers.ListField(
        child=serializers.DictField(),
        read_only=True,
        help_text="Nested child OrgUnit nodes (same schema recursively).",
    )

    class Meta(OrgUnitSerializer.Meta):
        fields = OrgUnitSerializer.Meta.fields + ["children"]


class DirectorySubUnitFilterSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    short_name = serializers.CharField(allow_blank=True)
    type = serializers.ChoiceField(choices=OrgUnitType.choices)
    parent = serializers.IntegerField(allow_null=True)
    member_count = serializers.IntegerField()


class DirectoryPrimaryUnitFilterSerializer(DirectorySubUnitFilterSerializer):
    has_sub_unit_filter = serializers.BooleanField()
    sub_units = DirectorySubUnitFilterSerializer(many=True)


class DirectoryLevelFilterSerializer(serializers.Serializer):
    member_level = serializers.ChoiceField(choices=MemberLevel.choices)
    label = serializers.CharField()


class DirectoryRoleTypeFilterSerializer(serializers.Serializer):
    role_type = serializers.ChoiceField(choices=MemberRoleType.choices)
    label = serializers.CharField()
    has_level_filter = serializers.BooleanField()
    levels = DirectoryLevelFilterSerializer(many=True)


class DirectoryOrgFiltersSerializer(serializers.Serializer):
    root = DirectorySubUnitFilterSerializer(allow_null=True)
    club_departments = DirectoryPrimaryUnitFilterSerializer(many=True)
    project_teams = DirectoryPrimaryUnitFilterSerializer(many=True)
    role_types = DirectoryRoleTypeFilterSerializer(many=True)


class OrgStructurePersonSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    first_name = serializers.CharField()
    last_name = serializers.CharField()
    role_code = serializers.CharField(allow_blank=True)
    role_name = serializers.CharField(allow_blank=True)


class OrgStructureUnitRefSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    type = serializers.ChoiceField(choices=OrgUnitType.choices)


class OrgStructureChildSubsystemSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    status = serializers.CharField()
    main_members = OrgStructurePersonSerializer(many=True)
    junior_members = OrgStructurePersonSerializer(many=True)


class OrgStructureSubsystemSerializer(OrgStructureChildSubsystemSerializer):
    children = OrgStructureChildSubsystemSerializer(many=True)


class OrgStructureDepartmentSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    type = serializers.ChoiceField(choices=OrgUnitType.choices)
    heads = OrgStructurePersonSerializer(many=True)
    subsystems = OrgStructureSubsystemSerializer(many=True)
    unassigned_main_members = OrgStructurePersonSerializer(many=True)
    unassigned_junior_members = OrgStructurePersonSerializer(many=True)


class OrgStructureProjectSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    project_type = serializers.CharField()
    hierarchy_role = serializers.CharField()
    status = serializers.CharField()
    health = serializers.CharField()
    org_unit = OrgStructureUnitRefSerializer()
    project_manager = OrgStructurePersonSerializer(allow_null=True)
    team_board = OrgStructurePersonSerializer(many=True)
    departments = OrgStructureDepartmentSerializer(many=True)


class OrgStructureProgramSerializer(serializers.Serializer):
    id = serializers.IntegerField()
    code = serializers.CharField(allow_null=True)
    name = serializers.CharField()
    project_type = serializers.CharField()
    hierarchy_role = serializers.CharField()
    status = serializers.CharField()
    health = serializers.CharField()
    org_unit = OrgStructureUnitRefSerializer()
    project_manager = OrgStructurePersonSerializer(allow_null=True)
    team_board = OrgStructurePersonSerializer(many=True)
    departments = OrgStructureDepartmentSerializer(many=True)
    parts = OrgStructureProjectSerializer(many=True)


class OrgUnitProjectStructureSerializer(serializers.Serializer):
    org_unit = OrgStructureUnitRefSerializer()
    department_heads = OrgStructurePersonSerializer(many=True)
    programs = OrgStructureProgramSerializer(many=True)


class RoleSerializer(serializers.ModelSerializer):
    code = serializers.SlugField(max_length=100, required=False, allow_null=True, allow_blank=True)
    permission_group = serializers.SerializerMethodField()
    project_id = serializers.IntegerField(read_only=True, allow_null=True)
    org_unit_id = serializers.IntegerField(read_only=True, allow_null=True)
    subsystem_id = serializers.IntegerField(read_only=True, allow_null=True)
    default_scope_level = serializers.ChoiceField(choices=RoleScopeLevel.choices, required=False)
    is_leadership = serializers.BooleanField(required=False)
    grants_executive_bureau = serializers.BooleanField(required=False)
    can_be_project_manager = serializers.BooleanField(required=False)
    capabilities = serializers.ListField(
        child=serializers.ChoiceField(choices=RoleCapability.choices),
        required=False,
        read_only=True,
    )

    class Meta:
        model = Role
        fields = [
            "id",
            "code",
            "name",
            "role_type",
            "scope",
            "project_id",
            "org_unit_id",
            "subsystem_id",
            "permission_group",
            "default_scope_level",
            "is_leadership",
            "grants_executive_bureau",
            "can_be_project_manager",
            "capabilities",
            "is_system_seeded",
        ]
        read_only_fields = ["id", "is_system_seeded"]

    @extend_schema_field(PermissionGroupBriefSerializer(allow_null=True))
    def get_permission_group(self, obj):
        if not obj.permission_group_id or obj.permission_group is None:
            return None
        g = obj.permission_group
        return {
            "id": g.id,
            "name": g.name,
            "category": "ranking" if g.name in RANKING_GROUPS else "operational",
        }


class OrgRoleWriteSerializer(serializers.ModelSerializer):
    """Write serializer for POST/PATCH /api/roles/ (avoids OpenAPI RoleRequest collision with task_management)."""

    code = serializers.SlugField(max_length=100, required=False, allow_null=True, allow_blank=True)
    permission_group_id = serializers.PrimaryKeyRelatedField(
        source="permission_group",
        queryset=Group.objects.all(),
        required=False,
        allow_null=True,
    )
    project_id = serializers.PrimaryKeyRelatedField(
        source="project",
        queryset=Project.objects.all(),
        required=False,
        allow_null=True,
    )
    org_unit_id = serializers.PrimaryKeyRelatedField(
        source="org_unit",
        queryset=OrgUnit.objects.all(),
        required=False,
        allow_null=True,
    )
    subsystem_id = serializers.PrimaryKeyRelatedField(
        source="subsystem",
        queryset=Subsystem.objects.all(),
        required=False,
        allow_null=True,
    )
    default_scope_level = serializers.ChoiceField(choices=RoleScopeLevel.choices, required=False)
    is_leadership = serializers.BooleanField(required=False)
    grants_executive_bureau = serializers.BooleanField(required=False)
    can_be_project_manager = serializers.BooleanField(required=False)
    capabilities = serializers.ListField(
        child=serializers.ChoiceField(choices=RoleCapability.choices),
        required=False,
    )

    class Meta:
        model = Role
        fields = [
            "code",
            "name",
            "role_type",
            "scope",
            "project_id",
            "org_unit_id",
            "subsystem_id",
            "permission_group_id",
            "default_scope_level",
            "is_leadership",
            "grants_executive_bureau",
            "can_be_project_manager",
            "capabilities",
        ]


class MembershipSerializer(serializers.ModelSerializer):
    role = RoleSerializer(read_only=True)
    org_unit = OrgUnitSerializer(read_only=True)
    subsystem = serializers.SerializerMethodField()

    class Meta:
        model = Membership
        fields = ["id", "org_unit", "role", "member_level", "subsystem", "start_date", "end_date", "is_primary"]

    @extend_schema_field(SubsystemBriefSerializer(allow_null=True))
    def get_subsystem(self, obj):
        if not obj.subsystem_id or obj.subsystem is None:
            return None
        s = obj.subsystem
        return {"id": s.id, "code": s.code, "name": s.name, "status": s.status}


class MembershipWriteSerializer(serializers.ModelSerializer):
    """Write serializer for POST/PATCH /api/memberships/ (delegates to MembershipService; member_id is immutable on update)."""

    member_id = serializers.PrimaryKeyRelatedField(
        source="member", queryset=Member.objects.all(), required=False
    )
    org_unit_id = serializers.PrimaryKeyRelatedField(
        source="org_unit", queryset=OrgUnit.objects.all(), required=True
    )
    role_id = serializers.PrimaryKeyRelatedField(
        source="role", queryset=Role.objects.all(), required=True
    )
    is_primary = serializers.BooleanField(required=False, allow_null=True, default=None)
    replace_primary = serializers.BooleanField(required=False, default=False, write_only=True)

    class Meta:
        model = Membership
        fields = [
            "member_id",
            "org_unit_id",
            "role_id",
            "member_level",
            "subsystem",
            "start_date",
            "end_date",
            "is_primary",
            "replace_primary",
            "charter_exception",
        ]

    def validate(self, attrs):
        if self.instance is None and "member" not in attrs:
            raise serializers.ValidationError({"member_id": _("This field is required.")})
        # SEC-11: forbid reassigning a membership row to another member on PATCH/PUT.
        if self.instance is not None:
            attrs.pop("member", None)
        return attrs


class MembershipDetailSerializer(MembershipSerializer):
    """Expanded serializer for /api/memberships/ endpoints including member summary (no PII)."""

    member = MemberSummarySerializer(read_only=True)

    class Meta(MembershipSerializer.Meta):
        fields = [
            "id",
            "member",
            "org_unit",
            "role",
            "member_level",
            "subsystem",
            "start_date",
            "end_date",
            "is_primary",
            "charter_exception",
            "created_at",
        ]


class AlumniProfileSerializer(serializers.ModelSerializer):
    """What an alumni tells the team about their life after it (decision D-022)."""

    class Meta:
        model = AlumniProfile
        fields = ["graduation_year", "current_position", "current_company", "linkedin_url", "willing_to_mentor"]
        extra_kwargs = {"linkedin_url": {"allow_null": True}}

    def validate_graduation_year(self, year):
        if year is not None and not 1950 <= year <= timezone.now().year + 5:
            raise serializers.ValidationError(_("Give the year the member left the school, e.g. 2024."))
        return year


class MemberSerializer(serializers.ModelSerializer):
    alumni_profile = serializers.SerializerMethodField()
    skills = serializers.ListField(child=serializers.CharField(), required=False)

    class Meta:
        model = Member
        fields = [
            "id",
            "code",
            "first_name",
            "last_name",
            "email",
            "phone",
            "facebook_url",
            "skill",
            "skills",
            "academic_year",
            "status",
            "join_date",
            "study_level",
            "study_field",
            "race_number",
            "alumni_profile",
        ]
        read_only_fields = ["id", "code"]
        extra_kwargs = {field: {"allow_null": True} for field in CONTACT_FIELDS}

    def to_representation(self, instance):
        data = super().to_representation(instance)
        request = self.context.get("request")
        # Contact details are personal data (club charter, art. 18): blank them unless the viewer may see them.
        if request is None or not contact_access_for(request).can_view(instance):
            for field in CONTACT_FIELDS:
                if field in data:
                    data[field] = None
            if data.get("alumni_profile"):
                data["alumni_profile"]["linkedin_url"] = None
        return data

    @extend_schema_field(AlumniProfileSerializer(allow_null=True))
    def get_alumni_profile(self, member):
        if member.status != MemberStatus.ALUMNI:
            return None
        try:
            profile = member.alumni_profile
        except AlumniProfile.DoesNotExist:
            return None
        return AlumniProfileSerializer(profile).data


class MemberProjectSerializer(serializers.Serializer):
    """A project under way or planned a member works on or manages (decision D-025)."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    project_type = serializers.CharField()
    hierarchy_role = serializers.CharField()
    manages = serializers.BooleanField(help_text="Whether they are its project manager.")


def member_projects(member):
    """The projects under way or planned the member works on (in its team) or manages, by name."""
    from apps.projects.models import ProjectMember, ProjectStatus

    open_statuses = (ProjectStatus.PLANNED, ProjectStatus.ACTIVE)
    team = getattr(member, "open_project_memberships", None)
    if team is None:
        team = ProjectMember.objects.filter(
            member=member, is_active=True, end_date__isnull=True, project__status__in=open_statuses
        ).select_related("project")
    managed = getattr(member, "open_managed_projects", None)
    if managed is None:
        managed = Project.objects.filter(project_manager=member, status__in=open_statuses)
    rows = {project.pk: (project, True) for project in managed}
    for row in team:
        rows.setdefault(row.project_id, (row.project, False))
    return [
        {
            "id": project.pk,
            "name": project.name,
            "project_type": project.project_type,
            "hierarchy_role": project.hierarchy_role,
            "manages": manages,
        }
        for project, manages in sorted(rows.values(), key=lambda pair: pair[0].name)
    ]


class MemberDetailSerializer(MemberSerializer):
    memberships = serializers.SerializerMethodField()
    projects = serializers.SerializerMethodField(help_text="The projects under way or planned they work on or manage.")

    class Meta(MemberSerializer.Meta):
        fields = MemberSerializer.Meta.fields + ["memberships", "projects"]

    def _visible_memberships(self, obj):
        all_m = list(obj.memberships.all())
        request = self.context.get("request")
        if _viewer_can_see_ranking_memberships(request, obj.pk):
            return all_m
        return [m for m in all_m if not is_ranking_role(m.role)]

    @extend_schema_field(MembershipSerializer(many=True))
    def get_memberships(self, member):
        return MembershipSerializer(self._visible_memberships(member), many=True, context=self.context).data

    @extend_schema_field(MemberProjectSerializer(many=True))
    def get_projects(self, member):
        return member_projects(member)


class RankingCapabilitiesSerializer(serializers.Serializer):
    can_access_monthly = serializers.BooleanField()
    can_publish_monthly = serializers.BooleanField()
    can_manage_quality_inputs = serializers.BooleanField()
    is_ranking_admin = serializers.BooleanField()
    is_ranking_config_admin = serializers.BooleanField()
    is_ranking_publish_admin = serializers.BooleanField()
    team_ranking_unit_ids = serializers.ListField(child=serializers.IntegerField())


class CapabilitiesSerializer(serializers.Serializer):
    is_club_admin = serializers.BooleanField()
    is_system_admin = serializers.BooleanField()
    can_manage_org_units = serializers.BooleanField()
    can_manage_roles = serializers.BooleanField()
    can_manage_memberships = serializers.BooleanField()
    headed_department_ids = serializers.ListField(child=serializers.IntegerField())
    headed_club_department_ids = serializers.ListField(child=serializers.IntegerField())
    headed_technical_department_ids = serializers.ListField(child=serializers.IntegerField())
    technical_team_admin_org_ids = serializers.ListField(child=serializers.IntegerField())
    managed_project_ids = serializers.ListField(child=serializers.IntegerField())
    is_department_head = serializers.BooleanField()
    is_club_department_head = serializers.BooleanField()
    is_team_board_member = serializers.BooleanField()
    can_manage_subsystems = serializers.BooleanField()
    can_create_projects = serializers.BooleanField()
    can_access_finance = serializers.BooleanField()
    can_manage_finance_accounting = serializers.BooleanField()
    can_manage_sponsorships = serializers.BooleanField()
    can_manage_inventory = serializers.BooleanField()
    can_manage_equipment = serializers.BooleanField()
    can_certify_equipment = serializers.BooleanField()
    can_manage_assistant_sources = serializers.BooleanField()
    ranking = RankingCapabilitiesSerializer(required=False, allow_null=True)


class MeSerializer(MemberDetailSerializer):
    """The logged-in member: profile, memberships, language, e-mail preferences, and precomputed capabilities."""

    muted_email_topics = serializers.SerializerMethodField(
        help_text="The subjects of the e-mails the member turned off (the warnings are always e-mailed).",
    )
    available_email_topics = serializers.SerializerMethodField(
        help_text="E-mail topics available to this member (omits ranking unless authorized under Option B).",
    )
    capabilities = serializers.SerializerMethodField()

    class Meta(MemberDetailSerializer.Meta):
        fields = MemberDetailSerializer.Meta.fields + [
            "language",
            "muted_email_topics",
            "available_email_topics",
            "is_staff",
            "is_superuser",
            "capabilities",
        ]

    @extend_schema_field(serializers.ListField(child=serializers.ChoiceField(choices=EmailTopic.choices)))
    def get_muted_email_topics(self, obj):
        ctx = access_context_for(obj)
        allowed = set(ctx.available_email_topics())
        return [t for t in (obj.muted_email_topics or []) if t in allowed]

    @extend_schema_field(serializers.ListField(child=serializers.ChoiceField(choices=EmailTopic.choices)))
    def get_available_email_topics(self, obj):
        return access_context_for(obj).available_email_topics()

    @extend_schema_field(CapabilitiesSerializer)
    def get_capabilities(self, obj):
        ctx = access_context_for(obj)
        club_admin = ctx.is_system_admin
        headed_dept_ids = sorted(ctx.headed_department_ids)
        headed_club_dept_ids = sorted(ctx.club_headed_direct_ids)
        headed_technical_dept_ids = sorted(ctx.tech_headed_unit_ids)
        technical_team_admin_org_ids = sorted(ctx.team_admin_root_ids)
        managed_project_ids = sorted(ctx.managed_project_ids)

        can_access_finance = bool(
            club_admin
            or ctx.can_view_all_finances
            or ctx.can_manage_sponsorships
            or ctx.can_fulfill_purchases
            or ctx.operational_led_unit_ids
            or ctx.managed_project_ids
        )

        caps = {
            "is_club_admin": club_admin,
            "is_system_admin": club_admin,
            "can_manage_org_units": club_admin or bool(technical_team_admin_org_ids),
            "can_manage_roles": club_admin,
            "can_manage_memberships": club_admin,
            "headed_department_ids": headed_dept_ids,
            "headed_club_department_ids": headed_club_dept_ids,
            "headed_technical_department_ids": headed_technical_dept_ids,
            "technical_team_admin_org_ids": technical_team_admin_org_ids,
            "managed_project_ids": managed_project_ids,
            "is_department_head": bool(headed_dept_ids),
            "is_club_department_head": bool(headed_club_dept_ids),
            "is_team_board_member": ctx.is_team_board_member,
            "can_manage_subsystems": bool(
                club_admin
                or technical_team_admin_org_ids
                or headed_technical_dept_ids
            ),
            "can_create_projects": bool(
                club_admin
                or headed_club_dept_ids
                or technical_team_admin_org_ids
            ),
            "can_access_finance": can_access_finance,
            "can_manage_finance_accounting": ctx.can_manage_finance_accounting,
            "can_manage_sponsorships": ctx.can_manage_sponsorships,
            "can_manage_inventory": ctx.can_manage_inventory,
            "can_manage_equipment": ctx.can_manage_equipment,
            "can_certify_equipment": ctx.can_certify_equipment,
            "can_manage_assistant_sources": ctx.can_manage_assistant_sources,
        }

        # Option B Strict Confidentiality: ONLY emit `ranking` capability block for Superusers,
        # Group 6E Ranking Governance roles, Team Leads (4A), and Assigned Team Managers (4B).
        if ctx.can_access_ranking:
            caps["ranking"] = {
                "can_access_monthly": ctx.can_access_monthly_ranking,
                "can_publish_monthly": ctx.can_publish_monthly_ranking,
                "can_manage_quality_inputs": ctx.can_access_quality_inputs,
                "is_ranking_admin": ctx.ranking_governance.is_admin,
                "is_ranking_config_admin": ctx.ranking_governance.is_config_admin,
                "is_ranking_publish_admin": ctx.ranking_governance.is_publish_admin,
                "team_ranking_unit_ids": sorted(ctx.ranking_team_root_ids),
            }
        return caps


class MemberPreferencesSerializer(serializers.ModelSerializer):
    """What members may change about themselves at /api/auth/me/: their language, their year and field of study,
    their race number, the e-mails they receive."""

    muted_email_topics = serializers.ListField(
        child=serializers.ChoiceField(choices=EmailTopic.choices),
        required=False,
        max_length=len(EmailTopic),
        help_text="The subjects of the e-mails to turn off; the warnings and exclusions cannot be.",
    )

    class Meta:
        model = Member
        fields = ["language", "study_level", "study_field", "race_number", "muted_email_topics"]

    def validate_muted_email_topics(self, topics):
        if any(topic in ALWAYS_EMAILED for topic in topics):
            raise serializers.ValidationError(_("The warnings and exclusions are always e-mailed (charter)."))
        if self.instance is not None:
            allowed = set(access_context_for(self.instance).available_email_topics())
            if any(topic not in allowed for topic in topics):
                raise serializers.ValidationError(_("One or more email topics are not valid."))
        return sorted(set(topics))

    def validate_study_level(self, level):
        # Charter Art. 13: prevent self-bypassing preparatory-class unit restriction.
        if (
            self.instance is not None
            and level
            and self.instance.study_level in PREPARATORY_LEVELS
            and level not in PREPARATORY_LEVELS
            and not is_club_admin(self.instance)
        ):
            raise serializers.ValidationError(
                _("Contact a club administrator to update a preparatory-class study level.")
            )
        return level

    def validate_race_number(self, number):
        taken = (
            Member.objects.filter(race_number=number)
            .exclude(status=MemberStatus.ALUMNI)
            .exclude(pk=self.instance.pk if self.instance else None)
        )
        if number is not None and taken.exists():
            raise serializers.ValidationError(_("Another member of the team already has this number."))
        return number


class PositionSerializer(serializers.Serializer):
    """A position in the club (decision D-025): a role of the Board or of the Executive Bureau."""

    id = serializers.IntegerField(help_text="The role's id.")
    name = serializers.CharField(help_text="The role's name.")
    unit = OrgUnitSummarySerializer()

    def to_representation(self, position):
        unit, role = position
        return {"id": role.pk, "name": role.name, "unit": OrgUnitSummarySerializer(unit).data}


class ProjectChoiceSerializer(serializers.Serializer):
    """A project a member may be put in."""

    id = serializers.IntegerField()
    name = serializers.CharField()
    project_type = serializers.CharField()
    hierarchy_role = serializers.CharField()


class MemberAddingSerializer(serializers.Serializer):
    """What the viewer may do in the web app's 'Add a member' form (decisions D-024, D-025)."""

    can_add = serializers.BooleanField()
    can_manage = serializers.BooleanField(help_text="Whether they edit the members (Board, Team Manager: D-025).")
    unit_ids = serializers.ListField(child=serializers.IntegerField(), help_text="The units they may add to.")
    roles = RoleSerializer(many=True, help_text="The roles they may give (each unit takes those of its scope).")
    positions = PositionSerializer(many=True, help_text="The positions in the club they may give (club admins).")
    projects = ProjectChoiceSerializer(many=True, help_text="The projects they may put the member in.")


def check_position(position, adding):
    for unit, role in adding.positions():
        if role.pk == position.pk:
            return unit, role
    raise serializers.ValidationError({"position_id": _("Only the Board and the Team Manager give this position.")})


def check_projects(projects, adding):
    allowed = set(adding.projects().values_list("pk", flat=True))
    if any(project.pk not in allowed for project in projects):
        raise serializers.ValidationError({"project_ids": _("You cannot put members in this project.")})
    return projects


def join_projects(member, projects):
    """Put the member in these projects (from today), reactivating any previously ended row."""
    from apps.projects.models import ProjectMember

    today = timezone.localdate()
    active_ids = set(
        ProjectMember.objects.filter(
            member=member, project__in=projects, is_active=True, end_date__isnull=True
        ).values_list("project_id", flat=True)
    )
    inactive_by_project: dict[int, ProjectMember] = {}
    for pm in ProjectMember.objects.filter(
        member=member, project__in=projects
    ).exclude(project_id__in=active_ids).order_by("-id"):
        inactive_by_project.setdefault(pm.project_id, pm)

    to_create = []
    to_reactivate = []
    for project in projects:
        if project.pk in active_ids:
            continue
        pm = inactive_by_project.get(project.pk)
        if pm is None:
            to_create.append(ProjectMember(project=project, member=member, start_date=today))
        else:
            pm.is_active = True
            pm.is_project_manager = False
            pm.role_ref = None
            pm.start_date = today
            pm.end_date = None
            to_reactivate.append(pm)
    if to_create:
        ProjectMember.objects.bulk_create(to_create)
    if to_reactivate:
        ProjectMember.objects.bulk_update(
            to_reactivate, ["is_active", "is_project_manager", "role_ref", "start_date", "end_date"]
        )
    if to_create or to_reactivate:
        GroupSyncService.sync_member(member.pk, sync_staff=True)


def _open_projects():
    from apps.projects.models import ProjectStatus

    return Project.objects.filter(status__in=(ProjectStatus.PLANNED, ProjectStatus.ACTIVE))


class MemberAddSerializer(serializers.Serializer):
    """Add a member from the web app (decision D-024): who they are and their first membership."""

    first_name = serializers.CharField(max_length=150)
    last_name = serializers.CharField(max_length=150)
    email = serializers.EmailField(max_length=254)
    org_unit_id = serializers.PrimaryKeyRelatedField(source="org_unit", queryset=OrgUnit.objects.all())
    role_id = serializers.PrimaryKeyRelatedField(source="role", queryset=Role.objects.all())
    member_level = serializers.ChoiceField(
        choices=MemberLevel.choices,
        required=False,
        allow_null=True,
        help_text="Main or junior: required, but for a leadership role (which has none).",
    )
    study_level = serializers.ChoiceField(choices=StudyLevel.choices, required=False, allow_blank=True)
    phone = serializers.CharField(max_length=50, required=False, allow_blank=True)
    position_id = serializers.PrimaryKeyRelatedField(
        source="position",
        queryset=Role.objects.all(),
        required=False,
        allow_null=True,
        help_text="A position in the club besides the membership (decision D-025): the Board and Team Manager only.",
    )
    project_ids = serializers.PrimaryKeyRelatedField(
        source="projects",
        many=True,
        required=False,
        queryset=_open_projects(),
        help_text="The projects under way or planned the member joins.",
    )

    def validate_first_name(self, name):
        return " ".join(name.split())

    def validate_last_name(self, name):
        return " ".join(name.split())

    def validate_email(self, email):
        email = Member.objects.normalize_email(email.strip())
        if Member.objects.filter(email__iexact=email).exists():
            raise serializers.ValidationError(_("A member of the ERP already has this address."))
        return email

    def validate(self, attrs):
        adding = self.context["adding"]
        if attrs.get("position") is not None:
            attrs["position"] = check_position(attrs["position"], adding)
        check_projects(attrs.get("projects", []), adding)
        return membership_attrs(attrs, adding)

    def create(self, validated_data):
        unit, role = validated_data.pop("org_unit"), validated_data.pop("role")
        level = validated_data.pop("member_level", None)
        position = validated_data.pop("position", None)
        projects = validated_data.pop("projects", [])
        member = Member.objects.create_user(password=None, join_date=timezone.localdate(), **validated_data)
        membership = Membership.objects.create(
            member=member,
            org_unit=unit,
            role=role,
            member_level=level,
            start_date=timezone.localdate(),
            is_primary=True,
        )
        problems = charter_problems(membership)
        if problems:
            raise serializers.ValidationError({"org_unit_id": problems})
        if position is not None:
            position_unit, position_role = position
            Membership.objects.create(
                member=member,
                org_unit=position_unit,
                role=position_role,
                start_date=timezone.localdate(),
                is_primary=False,
            )
        join_projects(member, projects)
        return member


def membership_attrs(attrs, adding):
    """Checks a membership given through the web app (unit, role, level)."""
    unit, role = attrs["org_unit"], attrs["role"]
    if unit.pk not in adding.unit_ids:
        raise serializers.ValidationError({"org_unit_id": _("You cannot add members to this unit.")})
    if role.scope not in allowed_scopes_for(unit):
        raise serializers.ValidationError({"role_id": _("This role is not one of this unit's.")})
    if is_ranking_role(role) and not getattr(adding.viewer, "is_superuser", False):
        raise serializers.ValidationError({"role_id": _("Only a superuser assigns a ranking role.")})
    if role.is_leadership and not adding.is_admin:
        # Team Board admins may assign non-ADMIN leadership (e.g. Technical Dept Head) strictly inside their own team.
        if not (
            adding.is_team_board
            and unit.pk in adding.ctx.team_admin_unit_ids
            and role.role_type != MemberRoleType.ADMIN
        ):
            raise serializers.ValidationError({"role_id": _("Only a club admin gives a leadership role.")})
    if role.is_leadership or is_ranking_role(role):
        attrs["member_level"] = None
    elif not attrs.get("member_level"):
        raise serializers.ValidationError({"member_level": _("Choose main or junior.")})
    return attrs


def set_projects(member, projects, within=None):
    from apps.projects.models import ProjectMember

    wanted = {project.pk for project in projects}
    ending = ProjectMember.objects.filter(
        member=member, is_active=True, end_date__isnull=True, project__in=_open_projects()
    ).exclude(project_id__in=wanted)
    if within is not None:
        ending = ending.filter(project_id__in=within)
    ended_count = ending.update(is_active=False, is_project_manager=False, end_date=timezone.localdate())
    join_projects(member, projects)
    if ended_count:
        GroupSyncService.sync_member(member.pk, sync_staff=True)


class MemberManageSerializer(serializers.ModelSerializer):
    """A member as the club admins edit them in the web app (decision D-025)."""

    project_ids = serializers.PrimaryKeyRelatedField(
        many=True,
        required=False,
        write_only=True,
        queryset=_open_projects(),
        help_text="The projects under way or planned they are in: the others end today.",
    )
    memberships = serializers.SerializerMethodField(help_text="Their current memberships.")
    projects = serializers.SerializerMethodField(help_text="The ids of the projects under way or planned they are in.")

    class Meta:
        model = Member
        fields = [
            "id",
            "first_name",
            "last_name",
            "email",
            "phone",
            "study_level",
            "status",
            "project_ids",
            "memberships",
            "projects",
        ]
        read_only_fields = ["id"]

    def validate_first_name(self, name):
        return " ".join(name.split())

    def validate_last_name(self, name):
        return " ".join(name.split())

    def _adding(self):
        from .access import MemberAdding

        if "adding" not in self.context:
            self.context["adding"] = MemberAdding(self.context["request"].user)
        return self.context["adding"]

    def validate_email(self, email):
        email = Member.objects.normalize_email(email.strip())
        if email != self.instance.email and not self._adding().is_admin:
            raise serializers.ValidationError(_("Only a club admin changes a member's e-mail address."))
        if Member.objects.filter(email__iexact=email).exclude(pk=self.instance.pk).exists():
            raise serializers.ValidationError(_("A member of the ERP already has this address."))
        return email

    def validate_project_ids(self, projects):
        adding = self._adding()
        if not adding.is_admin:
            reach = set(adding.projects().values_list("pk", flat=True))
            if any(project.pk not in reach for project in projects):
                raise serializers.ValidationError(_("You may only put the member in your departments' projects."))
        return projects

    def update(self, member, validated_data):
        projects = validated_data.pop("project_ids", None)
        member = super().update(member, validated_data)
        if projects is not None:
            adding = self._adding()
            within = None if adding.is_admin else set(adding.projects().values_list("pk", flat=True))
            set_projects(member, projects, within=within)
        return member

    @extend_schema_field(MembershipSerializer(many=True))
    def get_memberships(self, member):
        current = member.memberships.filter(end_date__isnull=True).select_related(
            "org_unit", "role", "role__permission_group", "subsystem"
        ).order_by("-is_primary", "org_unit__name")
        request = self.context.get("request")
        viewer = getattr(request, "user", None) if request else None
        # SEC-H03 / Option B: strip confidential ranking memberships unless Superuser.
        if not (viewer and getattr(viewer, "is_superuser", False)):
            current = [m for m in current if not is_ranking_role(m.role)]
        return MembershipSerializer(current, many=True).data

    @extend_schema_field(serializers.ListField(child=serializers.IntegerField()))
    def get_projects(self, member):
        from apps.projects.models import ProjectMember

        rows = ProjectMember.objects.filter(
            member=member, is_active=True, end_date__isnull=True, project__in=_open_projects()
        )
        return sorted(set(rows.values_list("project_id", flat=True)))


class MembershipAddSerializer(serializers.Serializer):
    """A membership the club admins give a member in the web app (decision D-025)."""

    org_unit_id = serializers.PrimaryKeyRelatedField(
        source="org_unit", queryset=OrgUnit.objects.all(), required=False, allow_null=True
    )
    role_id = serializers.PrimaryKeyRelatedField(
        source="role", queryset=Role.objects.all(), required=False, allow_null=True
    )
    member_level = serializers.ChoiceField(choices=MemberLevel.choices, required=False, allow_null=True)
    position_id = serializers.PrimaryKeyRelatedField(
        source="position",
        queryset=Role.objects.all(),
        required=False,
        allow_null=True,
        help_text="A position in the club, instead of a unit and a role.",
    )

    def validate(self, attrs):
        adding, member = self.context["adding"], self.context["member"]
        if attrs.get("position") is not None:
            attrs["org_unit"], attrs["role"] = check_position(attrs["position"], adding)
            attrs["member_level"] = None
        elif attrs.get("org_unit") is None or attrs.get("role") is None:
            raise serializers.ValidationError({"org_unit_id": _("Choose a unit and a role, or a position.")})
        else:
            membership_attrs(attrs, adding)
        held = member.memberships.filter(end_date__isnull=True, org_unit=attrs["org_unit"], role=attrs["role"])
        if held.exists():
            raise serializers.ValidationError({"role_id": _("The member already holds this role in this unit.")})
        return attrs

    def create(self, validated_data):
        member = self.context["member"]
        has_primary = member.memberships.filter(end_date__isnull=True, is_primary=True).exists()
        today = timezone.localdate()
        is_primary = not has_primary and validated_data.get("position") is None
        membership = member.memberships.filter(
            org_unit=validated_data["org_unit"], role=validated_data["role"], start_date=today
        ).first()
        if membership is not None:
            membership.end_date = None
            membership.member_level = validated_data.get("member_level")
            membership.is_primary = is_primary
            membership.save()
        else:
            membership = Membership.objects.create(
                member=member,
                org_unit=validated_data["org_unit"],
                role=validated_data["role"],
                member_level=validated_data.get("member_level"),
                start_date=today,
                is_primary=is_primary,
            )
        problems = charter_problems(membership)
        if problems:
            raise serializers.ValidationError({"org_unit_id": problems})
        return membership


class MemberCreateSerializer(serializers.ModelSerializer):
    """
    Admin-only serializer for invite-only member creation.
    No password field — members authenticate exclusively via email OTP.
    """

    send_invite_email = serializers.BooleanField(write_only=True, required=False, default=False)

    class Meta:
        model = Member
        fields = [
            "id",
            "first_name",
            "last_name",
            "email",
            "phone",
            "facebook_url",
            "skill",
            "skills",
            "academic_year",
            "status",
            "join_date",
            "send_invite_email",
        ]
        read_only_fields = ["id"]

    def validate_email(self, value):
        if Member.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(_("A member with this e-mail already exists."))
        return value

    def create(self, validated_data):
        send_invite = bool(validated_data.pop("send_invite_email", False))
        request = self.context.get("request")
        actor = getattr(request, "user", None) if request else None
        return MemberService.invite(actor, validated_data, send_invite_email=send_invite)
