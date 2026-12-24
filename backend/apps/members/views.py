from django.conf import settings
from django.contrib.auth.models import update_last_login
from django.core.exceptions import ObjectDoesNotExist
from django.db import IntegrityError, transaction
from django.db.models import Prefetch, ProtectedError, Q, RestrictedError
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import generics, serializers
from rest_framework.exceptions import AuthenticationFailed, NotFound, PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny, BasePermission, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import BaseThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from apps.projects.models import Project, ProjectMember, ProjectStatus

from .access import (
    BUREAU_UNIT,
    MemberAdding,
    RANKING_GROUP_NAMES,
    RANKING_ROLE_CODES,
    has_ranking_role,
    is_club_admin,
    is_technical_team_admin,
)
from .authentication import issue_member_refresh_token, verify_cookie_csrf
from .cookies import clear_auth_cookies, set_auth_cookies
from .models import (
    AlumniProfile,
    Member,
    MemberLevel,
    MemberRoleType,
    MemberStatus,
    Membership,
    OrgUnit,
    OrgUnitType,
    Role,
)
from .permissions import IsClubSystemAdmin
from .schema import detail
from .serializers import (
    AlumniProfileSerializer,
    DirectoryOrgFiltersSerializer,
    MemberAddingSerializer,
    MemberAddSerializer,
    MemberCreateSerializer,
    MemberDetailSerializer,
    MemberManageSerializer,
    MemberPreferencesSerializer,
    MembershipAddSerializer,
    MembershipDetailSerializer,
    MembershipWriteSerializer,
    MeSerializer,
    OrgRoleWriteSerializer,
    OrgUnitProjectStructureSerializer,
    OrgUnitSerializer,
    OrgUnitTreeSerializer,
    PermissionGroupSerializer,
    RoleSerializer,
)
from .serializers_otp import OTPRequestSerializer, OTPVerifySerializer
from .services import MembershipService, OrgUnitService, RoleService, revoke_rights
from .services_otp import OTPError, request_otp, verify_otp


def _client_ip(request):
    """
    Client address used by the OTP rate limits. X-Forwarded-For is written by the client,
    so it is trusted only behind REST_FRAMEWORK["NUM_PROXIES"] known proxies (0 by default).
    """
    return BaseThrottle().get_ident(request)


# ---------- Authentication Views (Passwordless OTP Only — SEC-09) ----------

class OTPRequestView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="Ask for a login code by e-mail",
        request=OTPRequestSerializer,
        responses={
            200: detail("Same answer whether the e-mail is registered or not (no account leak)."),
            429: detail("Too many requests: wait before asking again."),
        },
    )
    def post(self, request):
        serializer = OTPRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            request_otp(serializer.validated_data["email"], _client_ip(request))
        except OTPError as e:
            if str(e) == "cooldown":
                return Response(
                    {"detail": _("Please wait before requesting another code.")},
                    status=429,
                )
            if str(e) == "rate_limited":
                return Response(
                    {"detail": _("Too many requests. Try again later.")},
                    status=429,
                )

        return Response({"detail": _("If this email is registered, a code has been sent.")})


class OTPVerifyView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="Log in with the e-mail code",
        description=(
            "Sets the HttpOnly cookies access_token and refresh_token, and csrf_token: "
            "send its value back in the X-CSRF-Token header on POST, PUT, PATCH and DELETE."
        ),
        request=OTPVerifySerializer,
        responses={
            200: detail("Logged in, cookies set."),
            400: detail("Invalid or expired code (or invalid fields)."),
            429: detail("Too many attempts: try again later."),
        },
    )
    def post(self, request):
        serializer = OTPVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            member = verify_otp(
                serializer.validated_data["email"],
                serializer.validated_data["code"],
                _client_ip(request),
            )
        except OTPError as e:
            if str(e) == "rate_limited":
                return Response(
                    {"detail": _("Too many attempts. Try again later.")},
                    status=429,
                )
            return Response(
                {"detail": _("Invalid or expired code.")},
                status=400,
            )

        refresh = issue_member_refresh_token(member)
        update_last_login(None, member)

        response = Response({"detail": _("Logged in.")})
        set_auth_cookies(response, access=str(refresh.access_token), refresh=str(refresh))
        return response


class CookieTokenRefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="Renew the session with the refresh_token cookie",
        request=None,
        responses={
            200: detail("New cookies set."),
            401: detail("Refresh cookie missing, invalid or expired (cookies cleared)."),
            403: detail("CSRF check failed."),
        },
    )
    def post(self, request):
        raw = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH)
        if not raw:
            return Response({"detail": _("Refresh token missing.")}, status=401)

        verify_cookie_csrf(request)

        try:
            incoming = RefreshToken(raw)
            uid = incoming.get("user_id")
            token_tv = incoming.get("tv")
            member = Member.objects.filter(pk=uid, is_active=True).first()
            if member is None:
                raise AuthenticationFailed(_("User inactive or not found."))
            if token_tv is not None and int(token_tv) != int(member.token_version):
                raise AuthenticationFailed(_("Token has been revoked."))
            serializer = TokenRefreshSerializer(data={"refresh": raw})
            serializer.is_valid(raise_exception=True)
        except (TokenError, ValidationError, AuthenticationFailed, ObjectDoesNotExist):
            response = Response({"detail": _("Invalid or expired refresh token.")}, status=401)
            clear_auth_cookies(response)
            return response

        data = serializer.validated_data
        # Ensure rotated refresh & access tokens carry the current token_version claim.
        new_refresh_str = data.get("refresh")
        if new_refresh_str:
            rotated = RefreshToken(new_refresh_str)
            if rotated.get("tv") != member.token_version:
                rotated["tv"] = member.token_version
                new_refresh_str = str(rotated)
                data["access"] = str(rotated.access_token)
        response = Response({"detail": _("Token refreshed.")})
        set_auth_cookies(response, access=data["access"], refresh=new_refresh_str)
        return response


class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    @extend_schema(
        summary="Log out",
        request=None,
        responses={
            200: detail("Logged out: refresh token revoked, cookies cleared."),
            403: detail("CSRF check failed."),
        },
    )
    def post(self, request):
        raw = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH)
        if raw or request.COOKIES.get(settings.AUTH_COOKIE_ACCESS):
            verify_cookie_csrf(request)

        if raw:
            try:
                RefreshToken(raw).blacklist()
            except TokenError:
                pass

        response = Response({"detail": _("Logged out.")})
        clear_auth_cookies(response)
        return response


# ---------- OrgUnit Views ----------

def _filter_org_units(qs, query_params):
    is_active = query_params.get("is_active")
    if is_active is not None:
        if is_active.lower() in ("true", "1"):
            qs = qs.filter(is_active=True)
        elif is_active.lower() in ("false", "0"):
            qs = qs.filter(is_active=False)

    unit_type = query_params.get("type")
    if unit_type:
        qs = qs.filter(type=unit_type)

    parent_param = (query_params.get("parent") or "").strip()
    if parent_param:
        if parent_param.lower() in ("none", "null"):
            qs = qs.filter(parent__isnull=True)
        elif parent_param.isdigit():
            qs = qs.filter(parent_id=int(parent_param))
        else:
            qs = qs.filter(parent__code=parent_param)

    search = query_params.get("search")
    if search:
        qs = qs.filter(
            Q(name__icontains=search)
            | Q(short_name__icontains=search)
            | Q(code__icontains=search)
        )
    return qs


def _check_org_unit_write_permission(user, *, unit_type: str | None = None, target: OrgUnit | None = None, parent: OrgUnit | None = None):
    """
    Club System Admins may create/edit any org unit.
    Owning Technical-Team Admins may create/edit ONLY `technical_department` units
    strictly inside their own technical team subtree (preventing cross-team tampering, SEC-03).
    """
    if is_club_admin(user):
        return
    if target is not None:
        # Updating an existing unit: must be a technical department inside caller's own technical team,
        # and cannot move it outside that team.
        if target.type != OrgUnitType.TECHNICAL_DEPARTMENT or not is_technical_team_admin(user, target):
            raise PermissionDenied(_("You must be a club system administrator to modify this organizational unit."))
        if parent is not None and not is_technical_team_admin(user, parent):
            raise PermissionDenied(_("You cannot move a technical department outside your technical team."))
        return
    # Creating a new unit: tech-team admin may only create a technical department under their own team.
    if unit_type == OrgUnitType.TECHNICAL_DEPARTMENT and parent is not None and is_technical_team_admin(user, parent):
        return
    raise PermissionDenied(_("You must be a club system administrator to create this organizational unit."))


ORG_UNIT_FILTER_PARAMS = [
    OpenApiParameter("is_active", OpenApiTypes.BOOL, description="Filter by active status."),
    OpenApiParameter("type", OpenApiTypes.STR, description="Filter by OrgUnitType value."),
    OpenApiParameter("parent", OpenApiTypes.STR, description="Parent OrgUnit ID, code, or 'null'."),
    OpenApiParameter("search", OpenApiTypes.STR, description="Search by name, short_name, or code."),
    OpenApiParameter("tree", OpenApiTypes.BOOL, description="When true, return nested tree instead of paginated flat list."),
]


class OrgUnitListView(generics.ListCreateAPIView):
    """
    GET  /api/org-units/ — Paginated flat list of organizational units (or nested tree when ?tree=true).
    POST /api/org-units/ — Create a new organizational unit (Club System Admin, or owning Technical-Team Admin for child technical depts).
    """

    serializer_class = OrgUnitSerializer

    def get_permissions(self):
        return [IsAuthenticated()]

    def get_queryset(self):
        qs = OrgUnit.objects.select_related("parent", "head_member").order_by("id")
        return _filter_org_units(qs, self.request.query_params)

    @extend_schema(summary="List organizational units", parameters=ORG_UNIT_FILTER_PARAMS)
    def get(self, request, *args, **kwargs):
        return self.list(request, *args, **kwargs)

    @extend_schema(summary="Create an organizational unit", request=OrgUnitSerializer, responses={201: OrgUnitSerializer})
    def post(self, request, *args, **kwargs):
        return self.create(request, *args, **kwargs)

    def list(self, request, *args, **kwargs):
        qs = self.filter_queryset(self.get_queryset())
        tree_param = (request.query_params.get("tree") or "").strip().lower()
        if tree_param in ("true", "1"):
            units = list(qs)
            ctx = self.get_serializer_context()
            ctx["org_unit_member_counts"] = OrgUnitService.compute_member_count_map([u.id for u in units])
            return Response(OrgUnitService.build_tree(units, self.get_serializer_class(), context=ctx))

        page = self.paginate_queryset(qs)
        if page is not None:
            ctx = self.get_serializer_context()
            ctx["org_unit_member_counts"] = OrgUnitService.compute_member_count_map([u.id for u in page])
            serializer = self.get_serializer(page, many=True, context=ctx)
            return self.get_paginated_response(serializer.data)

        units = list(qs)
        ctx = self.get_serializer_context()
        ctx["org_unit_member_counts"] = OrgUnitService.compute_member_count_map([u.id for u in units])
        return Response(self.get_serializer(units, many=True, context=ctx).data)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        _check_org_unit_write_permission(
            request.user,
            unit_type=serializer.validated_data.get("type"),
            parent=serializer.validated_data.get("parent"),
        )
        unit = OrgUnitService.create(request.user, serializer.validated_data)
        hydrated = OrgUnit.objects.select_related("parent", "head_member").get(pk=unit.pk)
        ctx = self.get_serializer_context()
        ctx["org_unit_member_counts"] = OrgUnitService.compute_member_count_map([hydrated.id])
        return Response(self.get_serializer(hydrated, context=ctx).data, status=201)


class OrgUnitTreeView(APIView):
    """GET /api/org-units/tree/ — Strongly-typed nested organizational tree with O(1) member counts."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get nested organizational tree",
        parameters=ORG_UNIT_FILTER_PARAMS[:4],
        responses={200: OrgUnitTreeSerializer(many=True)},
    )
    def get(self, request):
        qs = _filter_org_units(
            OrgUnit.objects.select_related("parent", "head_member").order_by("id"),
            request.query_params,
        )
        units = list(qs)
        ctx = {"request": request, "org_unit_member_counts": OrgUnitService.compute_member_count_map([u.id for u in units])}
        return Response(OrgUnitService.build_tree(units, OrgUnitSerializer, context=ctx))


class OrgUnitDirectoryFiltersView(APIView):
    """GET /api/org-units/directory-filters/ — Structured unit & sub-unit filter options for the Directory."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get structured organizational unit filters for the member directory",
        responses={200: DirectoryOrgFiltersSerializer},
    )
    def get(self, request):
        payload = OrgUnitService.build_directory_filters()
        return Response(DirectoryOrgFiltersSerializer(payload).data)


class OrgUnitDetailView(generics.RetrieveUpdateAPIView):
    """
    GET   /api/org-units/<id_or_code>/ — Retrieve details for a single org unit.
    PATCH /api/org-units/<id_or_code>/ — Update an organizational unit (Club System Admin, or owning Tech-Team Admin for child technical depts).
    """

    http_method_names = ["get", "patch", "head", "options"]
    serializer_class = OrgUnitSerializer
    permission_classes = [IsAuthenticated]
    queryset = OrgUnit.objects.select_related("parent", "head_member")

    def get_object(self):
        pk = self.kwargs.get("pk")
        qs = self.get_queryset()
        if str(pk).isdigit():
            return generics.get_object_or_404(qs, pk=int(pk))
        return generics.get_object_or_404(qs, code=pk)

    def retrieve(self, request, *args, **kwargs):
        instance = self.get_object()
        ctx = self.get_serializer_context()
        ctx["org_unit_member_counts"] = OrgUnitService.compute_member_count_map([instance.id])
        return Response(self.get_serializer(instance, context=ctx).data)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        _check_org_unit_write_permission(
            request.user,
            target=instance,
            parent=serializer.validated_data.get("parent"),
        )
        unit = OrgUnitService.update(request.user, instance, serializer.validated_data)
        hydrated = OrgUnit.objects.select_related("parent", "head_member").get(pk=unit.pk)
        ctx = self.get_serializer_context()
        ctx["org_unit_member_counts"] = OrgUnitService.compute_member_count_map([hydrated.id])
        return Response(self.get_serializer(hydrated, context=ctx).data)


class OrgUnitMembersView(generics.ListAPIView):
    """GET /api/org-units/<id_or_code>/members/ — Active members of a unit and its descendants (contacts masked via ContactAccess)."""

    permission_classes = [IsAuthenticated]
    serializer_class = MemberDetailSerializer
    pagination_class = None

    @extend_schema(
        summary="List active members in an organizational unit (including descendants)",
        parameters=[
            OpenApiParameter("role_type", OpenApiTypes.STR, description="Filter by active role type (member/head_of_department/admin)."),
            OpenApiParameter("level", OpenApiTypes.STR, description="Filter by member_level (main/junior)."),
            OpenApiParameter("status", OpenApiTypes.STR, description="Filter by MemberStatus (defaults to active)."),
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Member.objects.none()
        pk = self.kwargs.get("pk")
        if str(pk).isdigit():
            unit = generics.get_object_or_404(OrgUnit, pk=int(pk))
        else:
            unit = generics.get_object_or_404(OrgUnit, code=pk)

        descendant_ids = unit.descendant_ids()
        membership_filter = {
            "is_active": True,
            "memberships__org_unit_id__in": descendant_ids,
            "memberships__end_date__isnull": True,
        }

        role_type = (self.request.query_params.get("role_type") or "").strip()
        if role_type:
            if role_type not in MemberRoleType.values:
                return Member.objects.none()
            membership_filter["memberships__role__role_type"] = role_type

        level = (self.request.query_params.get("level") or "").strip()
        if level:
            if level not in MemberLevel.values:
                return Member.objects.none()
            membership_filter["memberships__member_level"] = level

        qs = Member.objects.filter(**membership_filter)

        status_param = self.request.query_params.get("status")
        if status_param and status_param.lower() != "all":
            qs = qs.filter(status=status_param)
        elif not status_param:
            qs = qs.filter(status=MemberStatus.ACTIVE)

        return with_projects(
            qs.distinct()
            .select_related("alumni_profile")
            .prefetch_related(
                "memberships__role__permission_group",
                "memberships__org_unit",
                "memberships__subsystem",
            )
            .order_by("last_name", "first_name")
        )


class OrgUnitProjectStructureView(APIView):
    """GET /api/org-units/<id_or_code>/structure/ — Project-centric hierarchy for Project Department / technical teams."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get project-centric hierarchy (programs, split parts, PM, Team Board, departments, heads, subsystems & members)",
        responses={200: OrgUnitProjectStructureSerializer},
    )
    def get(self, request, pk):
        if str(pk).isdigit():
            unit = generics.get_object_or_404(OrgUnit, pk=int(pk), is_active=True)
        else:
            unit = generics.get_object_or_404(OrgUnit, code=pk, is_active=True)
        payload = OrgUnitService.build_project_structure(unit)
        return Response(OrgUnitProjectStructureSerializer(payload).data)


# ---------- Profile & Alumni Views ----------

class MeView(generics.RetrieveUpdateAPIView):
    """The logged-in member, with memberships, capabilities, and preferences."""

    http_method_names = ["get", "patch", "head", "options"]

    def get_serializer_class(self):
        return MemberPreferencesSerializer if self.request.method == "PATCH" else MeSerializer

    def get_object(self):
        return (
            Member.objects.select_related("alumni_profile")
            .prefetch_related(
                "memberships__role__permission_group",
                "memberships__org_unit__parent",
                "memberships__subsystem",
                "managed_projects",
            )
            .get(pk=self.request.user.pk)
        )

    @extend_schema(
        summary="Change my preferences: language, year and field of study, race number, muted e-mails",
        request=MemberPreferencesSerializer,
        responses=MeSerializer,
    )
    def patch(self, request, *args, **kwargs):
        try:
            with transaction.atomic():
                super().patch(request, *args, **kwargs)
        except IntegrityError as clash:
            raise ValidationError({"race_number": [_("Another member of the team already has this number.")]}) from clash
        return Response(MeSerializer(self.get_object(), context=self.get_serializer_context()).data)


class IsAlumni(IsAuthenticated):
    message = gettext_lazy("Only a former member of the team has an alumni profile.")

    def has_permission(self, request, view):
        return super().has_permission(request, view) and request.user.status == MemberStatus.ALUMNI


class MyAlumniProfileView(generics.RetrieveUpdateAPIView):
    """The logged-in alumni's profile (decision D-022)."""

    http_method_names = ["get", "patch", "head", "options"]
    serializer_class = AlumniProfileSerializer
    permission_classes = [IsAlumni]

    def get_object(self):
        return AlumniProfile.objects.get_or_create(member=self.request.user)[0]


# ---------- Member Views ----------

def with_projects(members):
    """Prefetch open project participations & managed projects in two queries."""
    open_statuses = (ProjectStatus.PLANNED, ProjectStatus.ACTIVE)
    return members.prefetch_related(
        Prefetch(
            "project_memberships",
            queryset=ProjectMember.objects.filter(
                is_active=True, end_date__isnull=True, project__status__in=open_statuses
            ).select_related("project"),
            to_attr="open_project_memberships",
        ),
        Prefetch(
            "managed_projects",
            queryset=Project.objects.filter(status__in=open_statuses),
            to_attr="open_managed_projects",
        ),
    )


class IsClubAdmin(BasePermission):
    """The Board of Directors, the Team Manager, IS Lead and superusers (decision D-025)."""

    def has_permission(self, request, view):
        return is_club_admin(request.user)


MEMBER_FILTER_PARAMS = [
    OpenApiParameter("status", OpenApiTypes.STR, description="Filter by MemberStatus (active/alumni/on_leave)."),
    OpenApiParameter("org_unit", OpenApiTypes.STR, description="Filter by OrgUnit ID or code (includes descendants; root unit means all units)."),
    OpenApiParameter("sub_unit", OpenApiTypes.STR, description="Optional child OrgUnit ID or code inside org_unit (includes descendants)."),
    OpenApiParameter("department", OpenApiTypes.STR, description="Filter by department name substring."),
    OpenApiParameter("role_type", OpenApiTypes.STR, description="Filter by active membership role type (member/head_of_department/admin)."),
    OpenApiParameter("level", OpenApiTypes.STR, description="Filter by active membership level (main/junior)."),
    OpenApiParameter("subsystem", OpenApiTypes.STR, description="Filter by active subsystem ID or code."),
    OpenApiParameter("search", OpenApiTypes.STR, description="Search by first name, last name, email, or race number."),
    OpenApiParameter("ordering", OpenApiTypes.STR, description="Order by last_name, first_name, join_date, race_number (prefix '-' for desc)."),
]


class MemberListCreateView(generics.ListCreateAPIView):
    queryset = with_projects(
        Member.objects.select_related("alumni_profile")
        .prefetch_related(
            "memberships__role__permission_group",
            "memberships__org_unit",
            "memberships__subsystem",
        )
        .order_by("last_name", "first_name")
    )

    @extend_schema(summary="List active team members (optional server-side filtering)", parameters=MEMBER_FILTER_PARAMS)
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    def get_queryset(self):
        qs = super().get_queryset().filter(is_active=True)
        params = self.request.query_params

        status_param = params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)

        # Combine all active-membership filters into a single .filter() so org_unit/sub_unit,
        # department, role_type, and member_level must match on the SAME active Membership row.
        membership_filters: dict = {}

        org_unit_param = (params.get("org_unit") or "").strip()
        sub_unit_param = (params.get("sub_unit") or "").strip()
        if org_unit_param or sub_unit_param:
            parent_unit = None
            if org_unit_param:
                parent_unit = (
                    OrgUnit.objects.filter(pk=int(org_unit_param)).first()
                    if org_unit_param.isdigit()
                    else OrgUnit.objects.filter(code=org_unit_param).first()
                )
                if parent_unit is None:
                    return Member.objects.none()

            target_unit = parent_unit
            if sub_unit_param:
                sub_unit = (
                    OrgUnit.objects.filter(pk=int(sub_unit_param)).first()
                    if sub_unit_param.isdigit()
                    else OrgUnit.objects.filter(code=sub_unit_param).first()
                )
                if sub_unit is None:
                    return Member.objects.none()
                if parent_unit is not None and sub_unit.pk not in set(parent_unit.descendant_ids()):
                    return Member.objects.none()
                target_unit = sub_unit

            # Root unit (e.g. ENP Racing Team) represents all units in the club without excluding
            # alumni or members whose memberships ended.
            is_root_all = (
                target_unit is not None
                and target_unit.type == OrgUnitType.ROOT
                and target_unit.parent_id is None
            )
            if target_unit is not None and not is_root_all:
                membership_filters["memberships__org_unit_id__in"] = set(target_unit.descendant_ids())

        department_param = (params.get("department") or "").strip()
        if department_param:
            matched_units = list(
                OrgUnit.objects.filter(
                    Q(name__icontains=department_param)
                    | Q(short_name__icontains=department_param)
                    | Q(code__iexact=department_param)
                )
            )
            if not matched_units:
                return Member.objects.none()
            dept_subtree_ids: set[int] = set()
            for matched in matched_units:
                dept_subtree_ids.update(matched.descendant_ids())
            if "memberships__org_unit_id__in" in membership_filters:
                dept_subtree_ids &= membership_filters["memberships__org_unit_id__in"]
                if not dept_subtree_ids:
                    return Member.objects.none()
            membership_filters["memberships__org_unit_id__in"] = dept_subtree_ids

        role_type_param = (params.get("role_type") or "").strip()
        if role_type_param:
            if role_type_param not in MemberRoleType.values:
                return Member.objects.none()
            membership_filters["memberships__role__role_type"] = role_type_param

        level_param = (params.get("level") or "").strip()
        if level_param:
            if level_param not in MemberLevel.values:
                return Member.objects.none()
            membership_filters["memberships__member_level"] = level_param

        if membership_filters:
            membership_filters["memberships__end_date__isnull"] = True
            qs = qs.filter(**membership_filters)
            if not (self.request.user.is_superuser or has_ranking_role(self.request.user)):
                qs = qs.exclude(
                    Q(memberships__role__code__in=RANKING_ROLE_CODES)
                    | Q(memberships__role__permission_group__name__in=RANKING_GROUP_NAMES)
                )

        subsystem_param = (params.get("subsystem") or "").strip()
        if subsystem_param:
            if subsystem_param.isdigit():
                qs = qs.filter(
                    subsystem_assignments__subsystem_id=int(subsystem_param),
                    subsystem_assignments__end_date__isnull=True,
                )
            else:
                qs = qs.filter(
                    subsystem_assignments__subsystem__code=subsystem_param,
                    subsystem_assignments__end_date__isnull=True,
                )

        search_param = (params.get("search") or "").strip()
        if search_param:
            search_filter = (
                Q(first_name__icontains=search_param)
                | Q(last_name__icontains=search_param)
                | Q(email__icontains=search_param)
            )
            matched_search_units = list(
                OrgUnit.objects.filter(
                    Q(name__icontains=search_param) | Q(short_name__icontains=search_param)
                )
            )
            if matched_search_units:
                search_unit_ids: set[int] = set()
                for matched in matched_search_units:
                    search_unit_ids.update(matched.descendant_ids())
                search_filter |= Q(
                    memberships__org_unit_id__in=search_unit_ids,
                    memberships__end_date__isnull=True,
                )
            if search_param.isdigit():
                search_filter |= Q(race_number=int(search_param))
            qs = qs.filter(search_filter)

        ordering_param = params.get("ordering")
        valid_orderings = {
            "race_number": "race_number",
            "-race_number": "-race_number",
            "last_name": "last_name",
            "-last_name": "-last_name",
            "first_name": "first_name",
            "-first_name": "-first_name",
            "join_date": "join_date",
            "-join_date": "-join_date",
        }
        if ordering_param in valid_orderings:
            qs = qs.order_by(valid_orderings[ordering_param], "last_name", "first_name")
        else:
            qs = qs.order_by("last_name", "first_name")

        return qs.distinct()

    def get_serializer_class(self):
        if self.request.method == "POST":
            return MemberCreateSerializer
        return MemberDetailSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsClubAdmin()]
        return [IsAuthenticated()]


class MemberAddView(APIView):
    """Add a member from the web app (decision D-024)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(summary="What the viewer may do in the 'Add a member' form", responses=MemberAddingSerializer)
    def get(self, request):
        adding = MemberAdding(request.user)
        return Response(
            MemberAddingSerializer(
                {
                    "can_add": adding.can_add,
                    "can_manage": adding.is_admin,
                    "unit_ids": sorted(adding.unit_ids),
                    "roles": adding.roles(),
                    "positions": adding.positions(),
                    "projects": adding.projects() if adding.can_add else [],
                }
            ).data
        )

    @extend_schema(
        summary="Add a member with their first membership (club admins, department heads)",
        request=MemberAddSerializer,
        responses={201: MemberDetailSerializer},
    )
    def post(self, request):
        from apps.communication.emails import send_welcome_email

        adding = MemberAdding(request.user)
        if not adding.can_add:
            raise PermissionDenied(_("Only the club admins and the department heads add members."))
        serializer = MemberAddSerializer(data=request.data, context={"request": request, "adding": adding})
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            member = serializer.save()
            transaction.on_commit(lambda: send_welcome_email.enqueue(member.pk, request.user.pk))
        added = Member.objects.prefetch_related(
            "memberships__role__permission_group", "memberships__org_unit", "memberships__subsystem"
        ).get(pk=member.pk)
        return Response(MemberDetailSerializer(added, context={"request": request}).data, status=201)


def managed_member(request, pk):
    adding = MemberAdding(request.user)
    if not adding.can_add:
        raise PermissionDenied(_("Only the Board, the Team Manager and the department heads change the members."))
    member = Member.objects.filter(pk=pk).first()
    if member is None:
        raise NotFound()
    if member.is_superuser and not request.user.is_superuser:
        raise PermissionDenied(_("Only a superuser edits a superuser."))
    if not adding.can_edit(member):
        raise PermissionDenied(_("You may only change the members of the departments you head."))
    return member


class MemberManageView(APIView):
    """A member as the club admins edit them in the web app (decision D-025)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(summary="A member, as the Board and the Team Manager edit them", responses=MemberManageSerializer)
    def get(self, request, pk):
        return Response(MemberManageSerializer(managed_member(request, pk), context={"request": request}).data)

    @extend_schema(
        summary="Change who a member is, their status and their projects (Board, Team Manager)",
        request=MemberManageSerializer,
        responses=MemberManageSerializer,
    )
    def patch(self, request, pk):
        serializer = MemberManageSerializer(
            managed_member(request, pk), data=request.data, partial=True, context={"request": request}
        )
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            member = serializer.save()
        return Response(MemberManageSerializer(member, context={"request": request}).data)

    @extend_schema(
        summary="Delete a member (club admins): for good if they left no trace, else removed from the team",
        request=None,
        responses={
            200: inline_serializer(
                "MemberDeleted",
                {
                    "deleted": serializers.BooleanField(
                        help_text="True: deleted for good. False: their records keep them, so their account was closed."
                    ),
                },
            )
        },
    )
    def delete(self, request, pk):
        if not is_club_admin(request.user):
            raise PermissionDenied(_("Only the Board and the Team Manager delete members."))
        member = Member.objects.filter(pk=pk).first()
        if member is None:
            raise NotFound()
        if member.pk == request.user.pk:
            raise PermissionDenied(_("You cannot delete your own account."))
        if member.is_superuser and not request.user.is_superuser:
            raise PermissionDenied(_("Only a superuser deletes a superuser."))
        try:
            with transaction.atomic():
                for membership in member.memberships.all():
                    membership.delete()
                ProjectMember.objects.filter(member=member).delete()
                member.delete()
            return Response({"deleted": True})
        except (ProtectedError, RestrictedError):
            pass
        today = timezone.localdate()
        with transaction.atomic():
            for membership in member.memberships.filter(end_date__isnull=True):
                membership.end_date = today
                membership.is_primary = False
                membership.save()
            ProjectMember.objects.filter(member=member, end_date__isnull=True).update(
                is_active=False, is_project_manager=False, end_date=today
            )
            revoke_rights(member)
            member.is_active = False
            member.save(update_fields=["is_active", "updated_at"])
        return Response({"deleted": False})


class MembershipAddView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Give a member a unit and a role, or a position in the club (Board, Team Manager)",
        request=MembershipAddSerializer,
        responses={201: MemberManageSerializer},
    )
    def post(self, request, pk):
        member = managed_member(request, pk)
        serializer = MembershipAddSerializer(
            data=request.data, context={"adding": MemberAdding(request.user), "member": member}
        )
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            serializer.save()
        return Response(MemberManageSerializer(member, context={"request": request}).data, status=201)


class MembershipEndView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="End a member's membership today (Board, Team Manager)",
        request=None,
        responses=MemberManageSerializer,
    )
    def post(self, request, pk, membership_pk):
        member = managed_member(request, pk)
        membership = member.memberships.filter(pk=membership_pk, end_date__isnull=True).select_related("role").first()
        if membership is None:
            raise NotFound()
        if not MemberAdding(request.user).can_end(membership):
            raise PermissionDenied(_("Only a club admin ends this membership."))
        with transaction.atomic():
            membership.end_date = timezone.localdate()
            was_primary, membership.is_primary = membership.is_primary, False
            membership.save()
            if was_primary:
                current = member.memberships.filter(end_date__isnull=True).order_by("start_date", "pk")
                following = current.exclude(org_unit__type=OrgUnitType.GOVERNING_BODY).first() or current.first()
                if following is not None:
                    following.is_primary = True
                    following.save(update_fields=["is_primary"])
        return Response(MemberManageSerializer(member, context={"request": request}).data)


class MemberDetailView(generics.RetrieveAPIView):
    queryset = Member.objects.select_related("alumni_profile").prefetch_related(
        "memberships__role__permission_group",
        "memberships__org_unit",
        "memberships__subsystem",
    )
    serializer_class = MemberDetailSerializer
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        qs = super().get_queryset()
        return qs if is_club_admin(self.request.user) else qs.filter(is_active=True)


class ExecutiveBureauView(generics.ListAPIView):
    """Members with an explicit active membership in the Executive Bureau org unit."""

    serializer_class = MemberDetailSerializer
    pagination_class = None

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Member.objects.none()
        bureau = OrgUnit.objects.filter(code=BUREAU_UNIT).first()
        if bureau is None:
            return Member.objects.none()
        return with_projects(
            Member.objects.filter(
                is_active=True,
                memberships__org_unit=bureau,
                memberships__end_date__isnull=True,
            )
            .distinct()
            .select_related("alumni_profile")
            .prefetch_related(
                "memberships__role__permission_group",
                "memberships__org_unit",
                "memberships__subsystem",
            )
            .order_by("last_name", "first_name")
        )


# ---------- Global Memberships CRUD Views (/api/memberships/) ----------

def _visible_memberships_queryset(user):
    qs = Membership.objects.select_related(
        "member",
        "org_unit",
        "org_unit__parent",
        "org_unit__head_member",
        "role",
        "role__permission_group",
        "subsystem",
    ).order_by("-is_primary", "id")

    if not user or not user.is_authenticated:
        return qs.none()
    if user.is_superuser or has_ranking_role(user):
        return qs

    ranking_q = Q(role__code__in=RANKING_ROLE_CODES) | Q(
        role__permission_group__name__in=RANKING_GROUP_NAMES
    )
    return qs.exclude(~Q(member=user) & ranking_q)


class MembershipListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/memberships/ — List memberships (masks other users' ranking memberships).
    POST /api/memberships/ — Create a membership (Club System Admin only; preserves existing primary & enforces Charter Art. 13/14).
    """

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsClubSystemAdmin()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.request.method == "POST":
            return MembershipWriteSerializer
        return MembershipDetailSerializer

    @extend_schema(
        summary="List organizational memberships",
        parameters=[
            OpenApiParameter("member", OpenApiTypes.STR, description="Filter by Member ID or code."),
            OpenApiParameter(
                "org_unit",
                OpenApiTypes.STR,
                description="Filter by OrgUnit ID or code (includes descendant units unless direct_only=true).",
            ),
            OpenApiParameter(
                "direct_only",
                OpenApiTypes.BOOL,
                description="When true alongside org_unit, return only direct memberships in that unit.",
            ),
            OpenApiParameter("role", OpenApiTypes.STR, description="Filter by Role ID or code."),
            OpenApiParameter("is_active", OpenApiTypes.BOOL, description="Filter active (end_date is null) vs ended."),
            OpenApiParameter("is_primary", OpenApiTypes.BOOL, description="Filter by primary flag."),
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Create an organizational membership (Club System Admin)",
        request=MembershipWriteSerializer,
        responses={201: MembershipDetailSerializer},
    )
    def post(self, request, *args, **kwargs):
        return self.create(request, *args, **kwargs)

    def get_queryset(self):
        qs = _visible_memberships_queryset(self.request.user)
        params = self.request.query_params

        member_param = (params.get("member") or "").strip()
        if member_param:
            qs = qs.filter(member_id=int(member_param)) if member_param.isdigit() else qs.filter(member__code=member_param)

        org_param = (params.get("org_unit") or "").strip()
        if org_param:
            unit = (
                OrgUnit.objects.filter(pk=int(org_param)).first()
                if org_param.isdigit()
                else OrgUnit.objects.filter(code=org_param).first()
            )
            if unit is None:
                return qs.none()
            direct_only = (params.get("direct_only") or "").lower() in ("true", "1")
            if direct_only:
                qs = qs.filter(org_unit_id=unit.pk)
            else:
                qs = qs.filter(org_unit_id__in=unit.descendant_ids())

        role_param = (params.get("role") or "").strip()
        if role_param:
            qs = qs.filter(role_id=int(role_param)) if role_param.isdigit() else qs.filter(role__code=role_param)

        is_active = params.get("is_active")
        if is_active is not None:
            if is_active.lower() in ("true", "1"):
                qs = qs.filter(end_date__isnull=True)
            elif is_active.lower() in ("false", "0"):
                qs = qs.filter(end_date__isnull=False)

        is_primary = params.get("is_primary")
        if is_primary is not None:
            if is_primary.lower() in ("true", "1"):
                qs = qs.filter(is_primary=True)
            elif is_primary.lower() in ("false", "0"):
                qs = qs.filter(is_primary=False)

        return qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        membership = MembershipService.create(request.user, serializer.validated_data)
        hydrated = Membership.objects.select_related(
            "member",
            "org_unit",
            "org_unit__parent",
            "org_unit__head_member",
            "role",
            "role__permission_group",
            "subsystem",
        ).get(pk=membership.pk)
        return Response(MembershipDetailSerializer(hydrated, context=self.get_serializer_context()).data, status=201)


class MembershipDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET    /api/memberships/<id>/ — Retrieve a membership.
    PATCH  /api/memberships/<id>/ — Update a membership (Club System Admin only; member immutable).
    DELETE /api/memberships/<id>/ — Soft-end a membership (Club System Admin only; preserves history).
    """

    http_method_names = ["get", "patch", "delete", "head", "options"]

    def get_permissions(self):
        if self.request.method in ("PATCH", "DELETE"):
            return [IsAuthenticated(), IsClubSystemAdmin()]
        return [IsAuthenticated()]

    def get_serializer_class(self):
        if self.request.method == "PATCH":
            return MembershipWriteSerializer
        return MembershipDetailSerializer

    def get_queryset(self):
        return _visible_memberships_queryset(self.request.user)

    @extend_schema(
        summary="Update an organizational membership (Club System Admin)",
        request=MembershipWriteSerializer,
        responses={200: MembershipDetailSerializer},
    )
    def patch(self, request, *args, **kwargs):
        return self.partial_update(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        membership = MembershipService.update(request.user, instance, serializer.validated_data)
        hydrated = Membership.objects.select_related(
            "member",
            "org_unit",
            "org_unit__parent",
            "org_unit__head_member",
            "role",
            "role__permission_group",
            "subsystem",
        ).get(pk=membership.pk)
        return Response(MembershipDetailSerializer(hydrated, context=self.get_serializer_context()).data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        MembershipService.soft_end(request.user, instance)
        return Response(status=204)


# ---------- Predefined Permission Groups & Roles Views ----------

class PermissionGroupListView(APIView):
    """GET /api/permission-groups/ — Read-only catalog of the 7 predefined Django auth.Groups (Club System Admin only)."""

    permission_classes = [IsAuthenticated, IsClubSystemAdmin]

    @extend_schema(
        summary="List the predefined RBAC permission groups (Club System Admin)",
        responses={200: PermissionGroupSerializer(many=True)},
    )
    def get(self, request):
        data = RoleService.list_permission_groups()
        # Option B / SEC-C09: only Superusers see confidential Lane-2 Ranking Governance groups.
        if not request.user.is_superuser:
            data = [g for g in data if g["category"] != "ranking"]
        return Response(PermissionGroupSerializer(data, many=True).data)


def _visible_roles_queryset(user):
    qs = Role.objects.select_related("permission_group", "project").order_by("scope", "name", "id")
    if not user or not user.is_authenticated:
        return qs.none()
    # Option B / SEC-C09: only Superusers and explicit Lane-2 Ranking Governance holders see ranking roles.
    if user.is_superuser or has_ranking_role(user):
        return qs
    return qs.exclude(
        Q(code__in=RANKING_ROLE_CODES) | Q(permission_group__name__in=RANKING_GROUP_NAMES)
    )


class RoleListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/roles/ — List catalog & project-specific roles (masks ranking roles for non-admin/non-ranking callers).
    POST /api/roles/ — Create a role bound strictly to one of the 7 predefined permission groups (Club System Admin only).
    """

    serializer_class = RoleSerializer
    pagination_class = None

    def get_serializer_class(self):
        if self.request.method == "POST":
            return OrgRoleWriteSerializer
        return RoleSerializer

    def get_permissions(self):
        if self.request.method == "POST":
            return [IsAuthenticated(), IsClubSystemAdmin()]
        return [IsAuthenticated()]

    @extend_schema(
        summary="List roles",
        parameters=[
            OpenApiParameter("scope", OpenApiTypes.STR, description="Filter by RoleScope (club/technical)."),
            OpenApiParameter("role_type", OpenApiTypes.STR, description="Filter by MemberRoleType."),
            OpenApiParameter("project", OpenApiTypes.STR, description="Filter by Project ID, code, or 'null' for catalog roles (Programs roll up child Parts; Parts also include parent Program roles unless direct_only=true)."),
            OpenApiParameter("direct_only", OpenApiTypes.BOOL, description="Only direct roles on the target project (disable Program/Part containment lookup)."),
            OpenApiParameter("can_be_project_manager", OpenApiTypes.BOOL, description="Filter by PM eligibility."),
            OpenApiParameter("permission_group", OpenApiTypes.STR, description="Filter by predefined permission group ID or name."),
            OpenApiParameter("search", OpenApiTypes.STR, description="Search by role name or code."),
        ],
    )
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(
        summary="Create a catalog or project-specific role (Club System Admin)",
        request=OrgRoleWriteSerializer,
        responses={201: RoleSerializer},
    )
    def post(self, request, *args, **kwargs):
        return self.create(request, *args, **kwargs)

    def get_queryset(self):
        qs = _visible_roles_queryset(self.request.user)
        params = self.request.query_params

        scope = (params.get("scope") or "").strip()
        if scope:
            qs = qs.filter(scope=scope)

        role_type = (params.get("role_type") or "").strip()
        if role_type:
            qs = qs.filter(role_type=role_type)

        project_param = (params.get("project") or "").strip()
        direct_only = (params.get("direct_only") or "").strip().lower() in ("true", "1", "yes")
        if project_param:
            if project_param.lower() in ("none", "null"):
                qs = qs.filter(project__isnull=True)
            else:
                from apps.projects.models import Project

                target = (
                    Project.objects.filter(pk=int(project_param)).first()
                    if project_param.isdigit()
                    else Project.objects.filter(code=project_param).first()
                )
                if target is None:
                    qs = qs.none()
                elif direct_only:
                    qs = qs.filter(project_id=target.id)
                elif target.is_program:
                    qs = qs.filter(Q(project_id=target.id) | Q(project__parent_project_id=target.id))
                elif target.is_part and target.parent_project_id is not None:
                    qs = qs.filter(Q(project_id=target.id) | Q(project_id=target.parent_project_id))
                else:
                    qs = qs.filter(project_id=target.id)

        pm_param = params.get("can_be_project_manager")
        if pm_param is not None:
            if pm_param.lower() in ("true", "1"):
                qs = qs.filter(can_be_project_manager=True)
            elif pm_param.lower() in ("false", "0"):
                qs = qs.filter(can_be_project_manager=False)

        group_param = (params.get("permission_group") or "").strip()
        if group_param:
            qs = (
                qs.filter(permission_group_id=int(group_param))
                if group_param.isdigit()
                else qs.filter(permission_group__name__iexact=group_param)
            )

        search = (params.get("search") or "").strip()
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(code__icontains=search))

        return qs

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        role = RoleService.create(request.user, serializer.validated_data)
        hydrated = Role.objects.select_related("permission_group", "project").get(pk=role.pk)
        return Response(RoleSerializer(hydrated, context=self.get_serializer_context()).data, status=201)


class RoleDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET    /api/roles/<id>/ — Retrieve role details.
    PATCH  /api/roles/<id>/ — Update role (Club System Admin only).
    DELETE /api/roles/<id>/ — Safe delete non-seeded, unreferenced role (Club System Admin only).
    """

    http_method_names = ["get", "patch", "delete", "head", "options"]
    serializer_class = RoleSerializer

    def get_serializer_class(self):
        if self.request.method == "PATCH":
            return OrgRoleWriteSerializer
        return RoleSerializer

    def get_permissions(self):
        if self.request.method in ("PATCH", "DELETE"):
            return [IsAuthenticated(), IsClubSystemAdmin()]
        return [IsAuthenticated()]

    def get_queryset(self):
        return _visible_roles_queryset(self.request.user)

    @extend_schema(
        summary="Update a role (Club System Admin)",
        request=OrgRoleWriteSerializer,
        responses={200: RoleSerializer},
    )
    def patch(self, request, *args, **kwargs):
        return self.partial_update(request, *args, **kwargs)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        role = RoleService.update(request.user, instance, serializer.validated_data)
        hydrated = Role.objects.select_related("permission_group", "project").get(pk=role.pk)
        return Response(RoleSerializer(hydrated, context=self.get_serializer_context()).data)

    def destroy(self, request, *args, **kwargs):
        instance = self.get_object()
        RoleService.delete(request.user, instance)
        return Response(status=204)
