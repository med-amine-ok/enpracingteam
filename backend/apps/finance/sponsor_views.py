"""
The sponsors API (/api/finance/sponsorships/ and /api/finance/sponsor-packs/). Who may do what: access.py; the
search, the totals and what is linked to a sponsor: sponsors.py; the reminders: apps/communication/notify.py.
"""

from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.utils.translation import gettext as _
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, OpenApiResponse, extend_schema, extend_schema_view
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response

from apps.communication import notify
from apps.documents import workflow as document_workflow
from apps.documents.models import Document, DocumentType, KnowledgeCategory
from apps.members.models import OrgUnit
from apps.purchasing.access import OPERATIONS_UNIT

from . import sponsor_export, sponsors
from .access import finance_access_for
from .models import SponsorPack, Sponsorship, SponsorshipType
from .sponsor_serializers import (
    AgreementCreateSerializer, SponsorLinkSerializer, SponsorLinkWriteSerializer, SponsorPackCreateSerializer,
    SponsorPackSerializer,
    SponsorshipDetailSerializer, SponsorshipSerializer, SponsorshipSummarySerializer, SponsorshipWriteSerializer,
    link_row,
)
from .views import audit, integer, require, year_param

ID = OpenApiParameter("id", int, OpenApiParameter.PATH)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FILTERS = [
    OpenApiParameter("search", str, description="Words of its name, of what it gives, of who follows it."),
    OpenApiParameter("status", str, description="One or several statuses, separated by commas."),
    OpenApiParameter("type", enum=SponsorshipType.values, description="Gives this, among others or not."),
    OpenApiParameter("pack", str, description="A pack (V8), or 'none'."),
    OpenApiParameter("project", int, description="Supports this project."),
    OpenApiParameter("managed_by", int, description="Followed by this member."),
    OpenApiParameter("year", str, description="Confirmed in this budget year, such as 2026-2027."),
    OpenApiParameter("attention", enum=["follow_up", "expiring"],
                     description="To contact again; or whose agreement ends within 60 days."),
]
ORDERING = OpenApiParameter(
    "ordering", str, enum=[sign + name for name in sponsors.ORDERINGS for sign in ("", "-")],
    description="Default: sponsor_name. By value: for those who see the amounts.",
)


class SponsorPagination(PageNumberPagination):
    page_size = 25
    page_size_query_param = "page_size"
    max_page_size = 100


def require_sponsor_manager(request):
    require(
        finance_access_for(request).can_manage_sponsors(), _("Only Operations and the admins follow the sponsors.")
    )


@extend_schema_view(
    list=extend_schema(
        summary="The sponsors: all for Operations and the admins, else those the viewer is in charge of",
        parameters=[*FILTERS, ORDERING, OpenApiParameter("page_size", int, description="25 by default, 100 at most.")],
    ),
    retrieve=extend_schema(summary="A sponsor, its agreements, what it gave and what it pays for",
                           parameters=[ID],
                           responses=SponsorshipDetailSerializer),
    create=extend_schema(
        summary="A new sponsor (Operations, admins)",
        request=SponsorshipWriteSerializer, responses={201: SponsorshipDetailSerializer},
    ),
    partial_update=extend_schema(
        summary="Change a sponsor (Operations, admins)", parameters=[ID],
        request=SponsorshipWriteSerializer, responses=SponsorshipDetailSerializer,
    ),
    destroy=extend_schema(summary="Remove a sponsor nothing is linked to (Operations, admins)", parameters=[ID]),
)
class SponsorshipViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    serializer_class = SponsorshipSerializer
    pagination_class = SponsorPagination
    lookup_value_regex = r"\d+"
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        require(
            finance_access_for(request).can_see_sponsors(),
            _("The sponsors are for Operations and the admins only."),
        )

    def get_queryset(self):
        return (
            sponsors.visible_to(finance_access_for(self.request))
            .select_related("managed_by", "pack").prefetch_related("projects").order_by("sponsor_name", "id")
        )

    def filtered(self):
        """The sponsors of the list, of its totals and of its export: the same filters for the three."""
        params, found = self.request.query_params, self.get_queryset()
        if text := params.get("search", "").strip():
            found = sponsors.searched(found, text)
        if statuses := params.get("status"):
            found = found.filter(status__in=statuses.split(","))
        if kind := params.get("type"):
            found = found.filter(types__contains=[kind])
        if pack := params.get("pack"):
            found = found.filter(pack__isnull=True) if pack == "none" else found.filter(pack__code=pack)
        if (project := integer(params, "project")) is not None:
            found = found.filter(projects=project)
        if (member := integer(params, "managed_by")) is not None:
            found = found.filter(managed_by=member)
        if year := year_param(self.request, default=False):
            found = sponsors.confirmed_in(found, year)
        if attention := params.get("attention"):
            if attention not in ("follow_up", "expiring"):
                raise ValidationError({"attention": _("Choose follow_up or expiring.")})
            found = sponsors.needing_attention(found, attention)
        return found

    def sorted(self, found):
        ordering = self.request.query_params.get("ordering") or "sponsor_name"
        name = ordering.lstrip("-")
        if name not in sponsors.ORDERINGS:
            raise ValidationError({"ordering": _("This order does not exist.")})
        if name in sponsors.AMOUNT_ORDERINGS:
            require_sponsor_manager(self.request)
        return sponsors.ordered(found, ordering)

    def list(self, request, *args, **kwargs):
        page = self.paginate_queryset(self.sorted(self.filtered()))
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    def answer(self, pk, status=200):
        fresh = self.get_queryset().get(pk=pk)
        return Response(SponsorshipDetailSerializer(fresh, context=self.get_serializer_context()).data, status=status)

    def retrieve(self, request, *args, **kwargs):
        return self.answer(self.get_object().pk)

    def locked(self):
        """The sponsor to change, one person at a time."""
        found = get_object_or_404(sponsors.visible_to(finance_access_for(self.request)), pk=self.kwargs["pk"])
        return Sponsorship.objects.select_for_update().get(pk=found.pk)

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        require_sponsor_manager(request)
        serializer = SponsorshipWriteSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        author = {} if "managed_by" in data or data.get("managed_by_name") else {"managed_by": request.user}
        sponsorship = serializer.save(**author)
        audit(request.user, "sponsor_created", "Sponsorship", sponsorship.pk, after=sponsors.snapshot(sponsorship))
        notify.sponsor_assigned(sponsorship, request.user)
        return self.answer(sponsorship.pk, status=201)

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        require_sponsor_manager(request)
        sponsorship = self.locked()
        before, in_charge = sponsors.snapshot(sponsorship), sponsorship.managed_by_id
        serializer = SponsorshipWriteSerializer(
            sponsorship, data=request.data, partial=True, context=self.get_serializer_context()
        )
        serializer.is_valid(raise_exception=True)
        sponsorship = serializer.save()
        audit(request.user, "sponsor_updated", "Sponsorship", sponsorship.pk, before=before,
              after=sponsors.snapshot(sponsorship))
        if sponsorship.managed_by_id != in_charge:
            notify.sponsor_assigned(sponsorship, request.user)
        return self.answer(sponsorship.pk)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        require_sponsor_manager(request)
        sponsorship = self.locked()
        if sponsors.is_used(sponsorship):
            raise ValidationError({"detail": _(
                "Agreements, gifts or budget lines are linked to this sponsor: set it to “Ended” instead of removing it."
            )})
        audit(request.user, "sponsor_removed", "Sponsorship", sponsorship.pk, before=sponsors.snapshot(sponsorship))
        sponsorship.delete()
        return Response(status=204)

    # --- Totals and export ---

    @extend_schema(
        summary="The totals of the sponsors listed: by stage, pack and type",
        parameters=FILTERS, responses=SponsorshipSummarySerializer,
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def summary(self, request):
        manage = finance_access_for(request).can_manage_sponsors()
        result = sponsors.totals(self.filtered())
        if not manage:
            result["amounts"] = []
            for group in (*result["by_pack"], *result["by_type"]):
                group["amounts"] = []
        return Response(SponsorshipSummarySerializer({"can_manage": manage, **result}).data)

    @extend_schema(
        summary="The sponsors listed and their totals, as an Excel workbook (Operations, admins)",
        parameters=[*FILTERS, ORDERING,
                    OpenApiParameter("lang", enum=sponsor_export.LANGUAGES, description="Of the headings.")],
        responses={(200, XLSX): OpenApiResponse(OpenApiTypes.BINARY, description="The workbook.")},
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def export(self, request):
        require_sponsor_manager(request)
        language = request.query_params.get("lang")
        if language not in sponsor_export.LANGUAGES:
            language = "fr"
        found = self.filtered()
        # Read once: the lines and the totals of the file always agree.
        content = sponsor_export.workbook(list(self.sorted(found)), sponsors.totals(found), language)
        response = HttpResponse(content, content_type=XLSX)
        response["Content-Disposition"] = f'attachment; filename="sponsors-{timezone.localdate().isoformat()}.xlsx"'
        response["Cache-Control"] = "no-store"
        return response

    # --- What is linked to a sponsor ---

    @extend_schema(
        summary="Add an agreement: a document only those who follow the sponsors see (Operations, admins)",
        parameters=[ID],
        request=AgreementCreateSerializer, responses={201: SponsorshipDetailSerializer},
    )
    @action(detail=True, methods=["post"])
    @transaction.atomic
    def agreements(self, request, pk=None):
        require_sponsor_manager(request)
        serializer = AgreementCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        sponsorship = self.locked()
        document = Document.objects.create(
            title=serializer.validated_data["title"], type=DocumentType.ADMIN, category=KnowledgeCategory.SPONSORING,
            org_unit=OrgUnit.objects.filter(code=OPERATIONS_UNIT).first(), sponsorship=sponsorship,
            uploaded_by=request.user,
        )
        document_workflow.add_version(document, serializer.validated_data["link"], request.user)
        audit(request.user, "sponsor_agreement_added", "Sponsorship", sponsorship.pk, after={"document_id": document.pk})
        return self.answer(sponsorship.pk, status=201)

    @extend_schema(
        summary="What may be linked to a sponsor and is not yet: 50 at most (Operations, admins)",
        parameters=[
            OpenApiParameter("kind", enum=sponsors.LINK_KINDS, required=True),
            OpenApiParameter("search", str, description="Words of its name."),
        ],
        responses=SponsorLinkSerializer(many=True), filters=False,
    )
    @action(detail=False, methods=["get"], pagination_class=None)
    def candidates(self, request):
        require_sponsor_manager(request)
        kind = request.query_params.get("kind")
        if kind not in sponsors.LINK_KINDS:
            raise ValidationError({"kind": _("Choose equipment, stock_entry or budget_line.")})
        found = sponsors.candidates(kind, request.query_params.get("search", ""))
        return Response(SponsorLinkSerializer([link_row(kind, one) for one in found], many=True).data)

    @extend_schema(
        summary="Say that an equipment item, a stock entry or a line of the plan comes from this sponsor, or no "
                "longer (Operations, admins)",
        parameters=[ID],
        request=SponsorLinkWriteSerializer, responses=SponsorshipDetailSerializer,
    )
    @action(detail=True, methods=["post"], url_path="links")
    @transaction.atomic
    def set_link(self, request, pk=None):
        require_sponsor_manager(request)
        serializer = SponsorLinkWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        kind, link = serializer.validated_data["kind"], serializer.validated_data["linked"]
        sponsorship = self.locked()
        # Locked: the same item given to two sponsors at once would otherwise be counted for the last one in silence.
        # A gift retired since is still taken back from the sponsor; a line of a past season is not changed any more.
        pool = sponsors.linkable(kind) if link or kind == sponsors.BUDGET_LINE else sponsors.linked(kind, sponsorship)
        found = get_object_or_404(
            pool.select_related(None).select_for_update(of=("self",)), pk=serializer.validated_data["id"]
        )
        if link and found.sponsorship_id not in (None, sponsorship.pk):
            raise ValidationError({"id": _("It is already linked to another sponsor.")})
        if not link and found.sponsorship_id != sponsorship.pk:
            raise ValidationError({"id": _("It is not linked to this sponsor.")})
        found.sponsorship = sponsorship if link else None
        found.save(update_fields=["sponsorship"])
        audit(request.user, "sponsor_linked" if link else "sponsor_unlinked", "Sponsorship", sponsorship.pk,
              after={"kind": kind, "id": found.pk})
        return self.answer(sponsorship.pk)


@extend_schema_view(
    list=extend_schema(summary="The packs: from I4 to V12, then those the team added (Operations, admins)"),
    create=extend_schema(
        summary="Add a pack, after the others (Operations, admins)",
        request=SponsorPackCreateSerializer, responses={201: SponsorPackSerializer},
    ),
    partial_update=extend_schema(summary="Change what a pack is worth and gives (Operations, admins)"),
    destroy=extend_schema(summary="Remove a pack the team added and no sponsor has (Operations, admins)"),
)
class SponsorPackViewSet(
    mixins.ListModelMixin, mixins.UpdateModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    queryset = SponsorPack.objects.all()
    serializer_class = SponsorPackSerializer
    pagination_class = None
    lookup_field = "code"
    lookup_value_regex = r"[^/]+"
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def initial(self, request, *args, **kwargs):
        super().initial(request, *args, **kwargs)
        require_sponsor_manager(request)

    @staticmethod
    def state(pack):
        return {
            "code": pack.code, "minimum_value": None if pack.minimum_value is None else str(pack.minimum_value),
            "currency": pack.currency, "benefits": pack.benefits, "notes": pack.notes,
        }

    @transaction.atomic
    def create(self, request, *args, **kwargs):
        # Locked: two packs added at once would take the same name or place.
        last = max((pack.position for pack in SponsorPack.objects.select_for_update()), default=0)
        serializer = SponsorPackCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pack = serializer.save(position=last + 1)
        audit(request.user, "sponsor_pack_added", "SponsorPack", pack.pk, after=self.state(pack))
        return Response(SponsorPackSerializer(pack).data, status=201)

    def perform_update(self, serializer):
        with transaction.atomic():
            before = self.state(serializer.instance)
            pack = serializer.save()
            audit(self.request.user, "sponsor_pack_updated", "SponsorPack", pack.pk, before=before,
                  after=self.state(pack))

    def perform_destroy(self, pack):
        with transaction.atomic():
            pack = get_object_or_404(SponsorPack.objects.select_for_update(), pk=pack.pk)
            if pack.code in SponsorPack.FIRST_CODES:
                raise ValidationError({"detail": _("This pack is one of the first five: it stays.")})
            if pack.sponsorships.exists():
                raise ValidationError({"detail": _("Sponsors have this pack: give them another one first.")})
            audit(self.request.user, "sponsor_pack_removed", "SponsorPack", pack.pk, before=self.state(pack))
            pack.delete()
