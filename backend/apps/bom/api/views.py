"""
DRF API views for apps.bom (mounted at /api/bom/).
All endpoints carry explicit drf-spectacular `@extend_schema` annotations and private
authenticated media streaming (never exposing `/media/`).
"""
from __future__ import annotations

import mimetypes

from django.db.models import Prefetch, Q, Sum
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.bom.api.serializers import (
    BomAssemblySerializer,
    BomAssemblyWriteSerializer,
    BomCompletenessResponseSerializer,
    BomCostItemSerializer,
    BomCostItemWriteSerializer,
    BomDocumentCreateSerializer,
    BomDocumentDetailSerializer,
    BomDocumentListSerializer,
    BomDocumentUpdateSerializer,
    BomGeneratePurchaseRequestsRequestSerializer,
    BomGeneratePurchaseRequestsResponseSerializer,
    BomLineSerializer,
    BomLineWriteSerializer,
    BomProcurementPreviewResponseSerializer,
    BomRateCatalogItemSerializer,
    BomSectionSerializer,
    BomSectionWriteSerializer,
    BomTemplateSerializer,
    BomWorkflowActionSerializer,
)
from apps.bom.exporters import BomCsvExporter, get_pdf_renderer
from apps.bom.models import (
    BomApprovalLog,
    BomAssembly,
    BomCostItem,
    BomDocument,
    BomLine,
    BomRateCatalogItem,
    BomSection,
    BomStatus,
    BomTemplate,
    CostItemType,
)
from apps.bom.permissions import (
    can_manage_rate_catalog,
    is_bom_approver,
    is_bom_contributor_or_manager,
    is_bom_dept_editor_or_manager,
    is_bom_manager,
    resolve_bom_context,
)
from apps.bom.services.bom_service import BomService
from apps.bom.services.exceptions import BomValidationError
from apps.bom.services.procurement_bridge_service import BomProcurementBridgeService
from apps.bom.services.workflow_service import BomWorkflowService
from apps.inventory.models import StockItem
from apps.members.models import OrgUnit
from apps.projects.models import Project
from apps.purchasing.models import Part
from apps.subsystems.models import Subsystem


def _get_bom_detail_queryset():
    return BomDocument.objects.select_related(
        "project",
        "project__org_unit",
        "project__parent_project",
        "template",
        "previous_revision",
        "created_by",
        "submitted_by",
        "approved_by",
    ).prefetch_related(
        Prefetch(
            "sections",
            queryset=BomSection.objects.order_by("sort_order", "id").prefetch_related(
                Prefetch(
                    "assemblies",
                    queryset=BomAssembly.objects.select_related("owner_org_unit", "subsystem")
                    .order_by("sort_order", "id")
                    .prefetch_related(
                        Prefetch(
                            "lines",
                            queryset=BomLine.objects.select_related(
                                "catalog_part", "owner_org_unit", "subsystem"
                            )
                            .order_by("sequence_number", "id")
                            .prefetch_related(
                                Prefetch(
                                    "cost_items",
                                    queryset=BomCostItem.objects.select_related(
                                        "rate_catalog_item", "catalog_part"
                                    ).order_by("sequence_number", "id"),
                                )
                            ),
                        )
                    ),
                )
            ),
        ),
        Prefetch(
            "approval_logs",
            queryset=BomApprovalLog.objects.select_related("actor").order_by("-created_at", "-id"),
        ),
    )


def _build_stock_map_for_bom(bom: BomDocument) -> dict[int, int]:
    """Build `{part_id: total_available_qty}` in 1 single query from prefetched BOM lines & cost items."""
    part_ids: set[int] = set()
    for sec in bom.sections.all():
        for asm in sec.assemblies.all():
            for line in asm.lines.all():
                if line.catalog_part_id:
                    part_ids.add(line.catalog_part_id)
                for ci in line.cost_items.all():
                    if ci.catalog_part_id:
                        part_ids.add(ci.catalog_part_id)
    if not part_ids:
        return {}
    rows = (
        StockItem.objects.filter(part_id__in=part_ids)
        .values("part_id")
        .annotate(avail=Sum("quantity_available"))
    )
    return {r["part_id"]: int(r["avail"] or 0) for r in rows}


def _resolve_fk(model_cls, obj_id, label: str):
    if obj_id is None:
        return None
    obj = model_cls.objects.filter(pk=obj_id).first()
    if obj is None:
        raise BomValidationError(f"{label} #{obj_id} not found.")
    return obj


def _stream_private_bom_image(file_field) -> FileResponse:
    if not file_field or not file_field.name:
        raise Http404("Image not found.")
    if not file_field.storage.exists(file_field.name):
        raise Http404("Image file missing on disk.")
    content_type, _ = mimetypes.guess_type(file_field.name)
    response = FileResponse(
        file_field.open("rb"),
        content_type=content_type or "application/octet-stream",
    )
    response["X-Content-Type-Options"] = "nosniff"
    response["Cache-Control"] = "private, max-age=300"
    return response


# ── Templates & Rate Catalog ──────────────────────────────────────────────────


class BomTemplateListView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_templates_list",
        summary="List active BOM structural templates",
        responses=BomTemplateSerializer(many=True),
    )
    def get(self, request):
        qs = BomTemplate.objects.filter(is_active=True).order_by("name", "id")
        return Response(BomTemplateSerializer(qs, many=True).data)


class BomRateCatalogListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_rate_catalog_list",
        summary="List reusable P/M/F/T rate catalog items",
        parameters=[
            OpenApiParameter("project", int, description="Filter by project ID."),
            OpenApiParameter("include_global", bool, description="Include global rates alongside project rates."),
            OpenApiParameter("item_type", enum=CostItemType.values, description="Filter by P/M/F/T item type."),
            OpenApiParameter("search", str, description="Search by name or code."),
        ],
        responses=BomRateCatalogItemSerializer(many=True),
    )
    def get(self, request):
        qs = BomRateCatalogItem.objects.filter(is_active=True)
        project_id = request.query_params.get("project")
        include_global = request.query_params.get("include_global", "true").lower() in ("true", "1", "yes")
        if project_id:
            if not str(project_id).isdigit():
                return Response({"detail": "project must be an integer ID."}, status=status.HTTP_400_BAD_REQUEST)
            if include_global:
                qs = qs.filter(Q(project_id=int(project_id)) | Q(project__isnull=True))
            else:
                qs = qs.filter(project_id=int(project_id))
        item_type = request.query_params.get("item_type")
        if item_type:
            qs = qs.filter(item_type=item_type.upper())
        search = request.query_params.get("search")
        if search:
            qs = qs.filter(Q(name__icontains=search) | Q(code__icontains=search))
        qs = qs.select_related("project", "project__org_unit", "project__parent_project").order_by("item_type", "name", "id")
        return Response(BomRateCatalogItemSerializer(qs, many=True, context={"request": request}).data)

    @extend_schema(
        operation_id="bom_rate_catalog_create",
        summary="Create a reusable P/M/F/T rate catalog item",
        request=BomRateCatalogItemSerializer,
        responses={201: BomRateCatalogItemSerializer},
    )
    def post(self, request):
        serializer = BomRateCatalogItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        project = serializer.validated_data.get("project")
        if not can_manage_rate_catalog(request.user, project):
            return Response(
                {"detail": "You do not have permission to manage rate catalog items for this scope."},
                status=status.HTTP_403_FORBIDDEN,
            )
        item = serializer.save()
        return Response(BomRateCatalogItemSerializer(item).data, status=status.HTTP_201_CREATED)


class BomRateCatalogDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_rate_catalog_retrieve",
        summary="Retrieve a P/M/F/T rate catalog item",
        responses=BomRateCatalogItemSerializer,
    )
    def get(self, request, pk: int):
        item = get_object_or_404(BomRateCatalogItem, pk=pk)
        return Response(BomRateCatalogItemSerializer(item).data)

    @extend_schema(
        operation_id="bom_rate_catalog_partial_update",
        summary="Update a P/M/F/T rate catalog item",
        request=BomRateCatalogItemSerializer,
        responses=BomRateCatalogItemSerializer,
    )
    def patch(self, request, pk: int):
        item = get_object_or_404(BomRateCatalogItem.objects.select_related("project"), pk=pk)
        if not can_manage_rate_catalog(request.user, item.project):
            return Response(
                {"detail": "You do not have permission to modify this rate catalog item."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = BomRateCatalogItemSerializer(item, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        new_project = serializer.validated_data.get("project", item.project)
        if not can_manage_rate_catalog(request.user, new_project):
            return Response(
                {"detail": "You do not have permission to move this rate item to the target project."},
                status=status.HTTP_403_FORBIDDEN,
            )
        item = serializer.save()
        return Response(BomRateCatalogItemSerializer(item).data)

    @extend_schema(
        operation_id="bom_rate_catalog_destroy",
        summary="Delete a P/M/F/T rate catalog item",
        responses={204: None},
    )
    def delete(self, request, pk: int):
        item = get_object_or_404(BomRateCatalogItem.objects.select_related("project"), pk=pk)
        if not can_manage_rate_catalog(request.user, item.project):
            return Response(
                {"detail": "You do not have permission to delete this rate catalog item."},
                status=status.HTTP_403_FORBIDDEN,
            )
        item.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


# ── BOM Documents ─────────────────────────────────────────────────────────────


class BomDocumentListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_list",
        summary="List BOM documents (rolls up child Parts when filtering by a Program unless direct_only=true)",
        parameters=[
            OpenApiParameter("project", int, description="Filter by project ID (rolls up child Parts for Programs)."),
            OpenApiParameter("project_code", str, description="Filter by project code (rolls up child Parts for Programs)."),
            OpenApiParameter("direct_only", bool, description="Only direct project BOMs (disable Program rollup)."),
            OpenApiParameter("status", enum=BomStatus.values, description="Filter by BOM workflow status."),
            OpenApiParameter("revision", str, description="Filter by revision (e.g. r1 or 1)."),
        ],
        responses=BomDocumentListSerializer(many=True),
    )
    def get(self, request):
        qs = BomDocument.objects.select_related("project", "template", "created_by")
        direct_only = (request.query_params.get("direct_only") or "").strip().lower() in (
            "1",
            "true",
            "yes",
        )
        project_id = request.query_params.get("project")
        if project_id:
            if direct_only:
                qs = qs.filter(project_id=project_id)
            else:
                qs = qs.filter(Q(project_id=project_id) | Q(project__parent_project_id=project_id))
        project_code = request.query_params.get("project_code")
        if project_code:
            if direct_only:
                qs = qs.filter(project__code=project_code)
            else:
                qs = qs.filter(
                    Q(project__code=project_code) | Q(project__parent_project__code=project_code)
                )
        bom_status = request.query_params.get("status")
        if bom_status:
            qs = qs.filter(status=bom_status)
        revision = request.query_params.get("revision")
        if revision:
            rev_str = revision.lower().lstrip("r")
            if rev_str.isdigit():
                qs = qs.filter(revision_number=int(rev_str))
        qs = qs.order_by("-updated_at", "-id")
        return Response(BomDocumentListSerializer(qs, many=True).data)

    @extend_schema(
        operation_id="bom_create",
        summary="Create a new draft BOM document",
        request=BomDocumentCreateSerializer,
        responses={201: BomDocumentDetailSerializer},
    )
    def post(self, request):
        serializer = BomDocumentCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        project = get_object_or_404(
            Project.objects.select_related("org_unit", "parent_project"), pk=data["project_id"]
        )
        if not is_bom_manager(request.user, project):
            return Response(
                {"detail": "You do not have permission to create BOMs for this project."},
                status=status.HTTP_403_FORBIDDEN,
            )

        if "template_id" in data:
            template = get_object_or_404(BomTemplate, pk=data["template_id"])
        elif "template_code" in data:
            template = get_object_or_404(BomTemplate, code=data["template_code"])
        else:
            return Response(
                {"detail": "Either template_id or template_code is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        clone_from_bom = None
        if data.get("clone_from_bom_id"):
            clone_from_bom = get_object_or_404(BomDocument, pk=data["clone_from_bom_id"])

        try:
            bom = BomService.create_bom(
                project=project,
                template=template,
                title=data["title"],
                created_by=request.user,
                code=data.get("code") or None,
                currency=data.get("currency"),
                metadata=data.get("metadata"),
                clone_from_bom=clone_from_bom,
                populate_default_sections=data.get("populate_default_sections", True),
            )
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        full_bom = _get_bom_detail_queryset().get(pk=bom.pk)
        return Response(
            BomDocumentDetailSerializer(full_bom, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class BomDocumentDetailView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [JSONParser, MultiPartParser, FormParser]

    @extend_schema(
        operation_id="bom_retrieve",
        summary="Retrieve full 4-level BOM tree with permissions and approval history",
        parameters=[
            OpenApiParameter("include_stock", bool, description="Annotate lines/items with live warehouse stock."),
        ],
        responses=BomDocumentDetailSerializer,
    )
    def get(self, request, pk: int):
        bom = get_object_or_404(_get_bom_detail_queryset(), pk=pk)
        include_stock = request.query_params.get("include_stock", "false").lower() in (
            "true",
            "1",
            "yes",
        )
        context = {"request": request}
        if include_stock:
            context["stock_map"] = _build_stock_map_for_bom(bom)
        return Response(BomDocumentDetailSerializer(bom, context=context).data)

    @extend_schema(
        operation_id="bom_partial_update",
        summary="Update draft BOM header, metadata, or cover/logo images",
        request=BomDocumentUpdateSerializer,
        responses=BomDocumentDetailSerializer,
    )
    def patch(self, request, pk: int):
        bom = get_object_or_404(
            BomDocument.objects.select_related("project", "project__org_unit", "project__parent_project"),
            pk=pk,
        )
        if not is_bom_manager(request.user, bom.project):
            return Response(
                {"detail": "You do not have permission to edit this BOM header."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = BomDocumentUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            BomService.update_bom_header(bom, **serializer.validated_data)
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        full_bom = _get_bom_detail_queryset().get(pk=bom.pk)
        return Response(BomDocumentDetailSerializer(full_bom, context={"request": request}).data)

    @extend_schema(
        operation_id="bom_destroy",
        summary="Delete a draft BOM document",
        responses={204: None},
    )
    def delete(self, request, pk: int):
        bom = get_object_or_404(
            BomDocument.objects.select_related("project", "project__org_unit", "project__parent_project"),
            pk=pk,
        )
        if not is_bom_manager(request.user, bom.project):
            return Response(
                {"detail": "You do not have permission to delete this BOM."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            BomService.delete_bom(bom)
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)


class BomCoverImageView(APIView):
    """Stream BOM cover_image through an authenticated endpoint with nosniff (SEC-07)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_cover_image_retrieve",
        summary="Stream the authenticated private cover image of a BOM",
        responses={(200, "image/*"): OpenApiTypes.BINARY},
    )
    def get(self, request, pk: int):
        bom = get_object_or_404(BomDocument, pk=pk)
        return _stream_private_bom_image(bom.cover_image)


class BomCompetitionLogoView(APIView):
    """Stream BOM competition_logo through an authenticated endpoint with nosniff (SEC-07)."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_competition_logo_retrieve",
        summary="Stream the authenticated private competition logo of a BOM",
        responses={(200, "image/*"): OpenApiTypes.BINARY},
    )
    def get(self, request, pk: int):
        bom = get_object_or_404(BomDocument, pk=pk)
        return _stream_private_bom_image(bom.competition_logo)


class BomCompletenessView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_completeness_retrieve",
        summary="Inspect BOM pricing, Made breakdown, and cover metadata completeness",
        responses=BomCompletenessResponseSerializer,
    )
    def get(self, request, pk: int):
        bom = get_object_or_404(BomDocument.objects.select_related("template"), pk=pk)
        return Response(BomService.check_completeness(bom))


# ── Sections (Level 1) ────────────────────────────────────────────────────────


class BomSectionCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_sections_create",
        summary="Add a Level-1 section to a draft BOM",
        request=BomSectionWriteSerializer,
        responses={201: BomSectionSerializer},
    )
    def post(self, request, pk: int):
        bom = get_object_or_404(
            BomDocument.objects.select_related("project", "project__org_unit", "project__parent_project"),
            pk=pk,
        )
        if not is_bom_manager(request.user, bom.project):
            return Response(
                {"detail": "You do not have permission to add sections to this BOM."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = BomSectionWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        try:
            section = BomService.create_section(
                bom=bom,
                code=data.get("code", ""),
                name=data.get("name", ""),
                color_hex=data.get("color_hex", "#7FA6D6"),
                sort_order=data.get("sort_order"),
            )
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(BomSectionSerializer(section).data, status=status.HTTP_201_CREATED)


class BomSectionDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_sections_partial_update",
        summary="Update a draft BOM section",
        request=BomSectionWriteSerializer,
        responses=BomSectionSerializer,
    )
    def patch(self, request, pk: int):
        section = get_object_or_404(
            BomSection.objects.select_related(
                "bom", "bom__project", "bom__project__org_unit", "bom__project__parent_project"
            ),
            pk=pk,
        )
        if not is_bom_manager(request.user, section.bom.project):
            return Response(
                {"detail": "You do not have permission to edit this BOM section."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = BomSectionWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            section = BomService.update_section(section, **serializer.validated_data)
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(BomSectionSerializer(section).data)

    @extend_schema(
        operation_id="bom_sections_destroy",
        summary="Delete a draft BOM section",
        responses={204: None},
    )
    def delete(self, request, pk: int):
        section = get_object_or_404(
            BomSection.objects.select_related(
                "bom", "bom__project", "bom__project__org_unit", "bom__project__parent_project"
            ),
            pk=pk,
        )
        if not is_bom_manager(request.user, section.bom.project):
            return Response(
                {"detail": "You do not have permission to delete this BOM section."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            BomService.delete_section(section)
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ── Assemblies (Level 2) ──────────────────────────────────────────────────────


class BomAssemblyCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_assemblies_create",
        summary="Add a Level-2 assembly to a BOM section",
        request=BomAssemblyWriteSerializer,
        responses={201: BomAssemblySerializer},
    )
    def post(self, request, section_id: int):
        section = get_object_or_404(
            BomSection.objects.select_related(
                "bom", "bom__project", "bom__project__org_unit", "bom__project__parent_project"
            ),
            pk=section_id,
        )
        serializer = BomAssemblyWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            org_unit = _resolve_fk(OrgUnit, data.get("owner_org_unit_id"), "OrgUnit")
            subsystem = _resolve_fk(Subsystem, data.get("subsystem_id"), "Subsystem")
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)

        eff_org_id = org_unit.id if org_unit else (subsystem.org_unit_id if subsystem else None)
        if not is_bom_dept_editor_or_manager(request.user, section.bom.project, target_org_unit_id=eff_org_id):
            return Response(
                {"detail": "You do not have permission to create assemblies for this department."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            assembly = BomService.create_assembly(
                section=section,
                name=data.get("name", ""),
                code=data.get("code") or None,
                sort_order=data.get("sort_order"),
                owner_org_unit=org_unit,
                subsystem=subsystem,
            )
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(BomAssemblySerializer(assembly).data, status=status.HTTP_201_CREATED)


class BomAssemblyDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_assemblies_partial_update",
        summary="Update a draft BOM assembly",
        request=BomAssemblyWriteSerializer,
        responses=BomAssemblySerializer,
    )
    def patch(self, request, pk: int):
        assembly = get_object_or_404(
            BomAssembly.objects.select_related(
                "section",
                "section__bom",
                "section__bom__project",
                "section__bom__project__org_unit",
                "section__bom__project__parent_project",
            ),
            pk=pk,
        )
        project, eff_org_id, _ = resolve_bom_context(assembly)
        if not is_bom_dept_editor_or_manager(request.user, project, target_org_unit_id=eff_org_id):
            return Response(
                {"detail": "You do not have permission to edit this BOM assembly."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = BomAssemblyWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        update_kwargs: dict = {}
        try:
            for k in ("code", "name", "sort_order"):
                if k in data:
                    update_kwargs[k] = data[k]
            if "owner_org_unit_id" in data:
                new_owner = _resolve_fk(OrgUnit, data["owner_org_unit_id"], "OrgUnit")
                # SEC-H06: verify caller is authorized for the NEW owner_org_unit as well (prevents cross-dept reassignment).
                new_owner_id = new_owner.id if new_owner is not None else None
                if not is_bom_dept_editor_or_manager(
                    request.user, project, target_org_unit_id=new_owner_id, allow_unassigned=False
                ):
                    return Response(
                        {"detail": "You do not have permission to reassign this assembly to the target department."},
                        status=status.HTTP_403_FORBIDDEN,
                    )
                update_kwargs["owner_org_unit"] = new_owner
            if "subsystem_id" in data:
                update_kwargs["subsystem"] = _resolve_fk(
                    Subsystem, data["subsystem_id"], "Subsystem"
                )
            assembly = BomService.update_assembly(assembly, **update_kwargs)
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(BomAssemblySerializer(assembly).data)

    @extend_schema(
        operation_id="bom_assemblies_destroy",
        summary="Delete a draft BOM assembly",
        responses={204: None},
    )
    def delete(self, request, pk: int):
        assembly = get_object_or_404(
            BomAssembly.objects.select_related(
                "section",
                "section__bom",
                "section__bom__project",
                "section__bom__project__org_unit",
                "section__bom__project__parent_project",
            ),
            pk=pk,
        )
        project, eff_org_id, _ = resolve_bom_context(assembly)
        # SEC-H06: unassigned assemblies (owner_org_unit=None) may only be deleted by BOM Managers.
        if not is_bom_dept_editor_or_manager(
            request.user, project, target_org_unit_id=eff_org_id, allow_unassigned=False
        ):
            return Response(
                {"detail": "You do not have permission to delete this BOM assembly."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            BomService.delete_assembly(assembly)
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ── Lines (Level 3 — Parts) ───────────────────────────────────────────────────


def _convert_line_write_kwargs(data: dict) -> dict:
    kwargs: dict = {}
    for k in (
        "line_code",
        "sequence_number",
        "name",
        "make_or_buy",
        "comments",
        "quantity",
        "unit",
        "unit_cost",
        "cost_comments",
        "unit_carbon_kg",
        "carbon_comments",
        "needs_review",
        "review_note",
    ):
        if k in data:
            kwargs[k] = data[k]
    if "catalog_part_id" in data:
        kwargs["catalog_part"] = _resolve_fk(Part, data["catalog_part_id"], "Part")
    if "owner_org_unit_id" in data:
        kwargs["owner_org_unit"] = _resolve_fk(OrgUnit, data["owner_org_unit_id"], "OrgUnit")
    if "subsystem_id" in data:
        kwargs["subsystem"] = _resolve_fk(Subsystem, data["subsystem_id"], "Subsystem")
    return kwargs


class BomLineCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_lines_create",
        summary="Add one (or bulk via `items`) Level-3 part line to a BOM assembly",
        request=BomLineWriteSerializer,
        responses={201: BomLineSerializer},
    )
    def post(self, request, assembly_id: int):
        assembly = get_object_or_404(
            BomAssembly.objects.select_related(
                "section",
                "section__bom",
                "section__bom__project",
                "section__bom__project__org_unit",
                "section__bom__project__parent_project",
            ),
            pk=assembly_id,
        )
        project, asm_org_id, asm_sub_id = resolve_bom_context(assembly)

        is_bulk = (
            isinstance(request.data, dict)
            and "items" in request.data
            and isinstance(request.data["items"], list)
        )
        raw_items = request.data["items"] if is_bulk else [request.data]

        validated_payloads: list[dict] = []
        for raw in raw_items:
            ser = BomLineWriteSerializer(data=raw)
            ser.is_valid(raise_exception=True)
            try:
                kwargs = _convert_line_write_kwargs(ser.validated_data)
            except BomValidationError as exc:
                return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
            eff_org = (
                kwargs["owner_org_unit"].id
                if kwargs.get("owner_org_unit") is not None
                else asm_org_id
            )
            eff_sub = (
                kwargs["subsystem"].id if kwargs.get("subsystem") is not None else asm_sub_id
            )
            # SEC-H06: Caller must be authorized on BOTH the parent assembly's owner (when owned)
            # AND the target line's own department/subsystem — prevents injecting lines into foreign assemblies!
            parent_allowed = True
            if asm_org_id is not None and not is_bom_manager(request.user, project):
                parent_allowed = is_bom_contributor_or_manager(
                    request.user, project, target_org_unit_id=asm_org_id, target_subsystem_id=asm_sub_id
                ) or (
                    kwargs.get("subsystem") is not None
                    and kwargs["subsystem"].org_unit_id == asm_org_id
                    and is_bom_contributor_or_manager(
                        request.user, project, target_org_unit_id=eff_org, target_subsystem_id=eff_sub
                    )
                )
            if not parent_allowed or not is_bom_contributor_or_manager(
                request.user, project, target_org_unit_id=eff_org, target_subsystem_id=eff_sub
            ):
                return Response(
                    {"detail": "You do not have permission to add parts to this assembly."},
                    status=status.HTTP_403_FORBIDDEN,
                )
            validated_payloads.append(kwargs)

        try:
            if is_bulk:
                lines = BomService.bulk_create_lines(
                    assembly=assembly, items=validated_payloads, actor=request.user
                )
                return Response(
                    {"items": BomLineSerializer(lines, many=True).data},
                    status=status.HTTP_201_CREATED,
                )
            line = BomService.create_line(
                assembly=assembly, actor=request.user, **validated_payloads[0]
            )
            return Response(BomLineSerializer(line).data, status=status.HTTP_201_CREATED)
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)


class BomLineDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_lines_partial_update",
        summary="Update a draft BOM part line",
        request=BomLineWriteSerializer,
        responses=BomLineSerializer,
    )
    def patch(self, request, pk: int):
        line = get_object_or_404(
            BomLine.objects.select_related(
                "assembly",
                "assembly__section",
                "assembly__section__bom",
                "assembly__section__bom__project",
                "assembly__section__bom__project__org_unit",
                "assembly__section__bom__project__parent_project",
            ),
            pk=pk,
        )
        project, eff_org, eff_sub = resolve_bom_context(line)
        if not is_bom_contributor_or_manager(
            request.user, project, target_org_unit_id=eff_org, target_subsystem_id=eff_sub
        ):
            return Response(
                {"detail": "You do not have permission to edit this BOM line."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = BomLineWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            kwargs = _convert_line_write_kwargs(serializer.validated_data)
            # SEC-H06: Re-check permissions if caller attempts to reassign owner_org_unit or subsystem.
            if ("owner_org_unit" in kwargs or "subsystem" in kwargs) and not is_bom_manager(request.user, project):
                new_org = (
                    kwargs["owner_org_unit"].id
                    if "owner_org_unit" in kwargs and kwargs["owner_org_unit"] is not None
                    else (None if "owner_org_unit" in kwargs else eff_org)
                )
                new_sub = (
                    kwargs["subsystem"].id
                    if "subsystem" in kwargs and kwargs["subsystem"] is not None
                    else (None if "subsystem" in kwargs else eff_sub)
                )
                if not is_bom_contributor_or_manager(
                    request.user, project, target_org_unit_id=new_org, target_subsystem_id=new_sub
                ):
                    return Response(
                        {"detail": "You do not have permission to reassign this BOM line to the target department/subsystem."},
                        status=status.HTTP_403_FORBIDDEN,
                    )
            line = BomService.update_line(line, actor=request.user, **kwargs)
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(BomLineSerializer(line).data)

    @extend_schema(
        operation_id="bom_lines_destroy",
        summary="Delete a draft BOM part line",
        responses={204: None},
    )
    def delete(self, request, pk: int):
        line = get_object_or_404(
            BomLine.objects.select_related(
                "assembly",
                "assembly__section",
                "assembly__section__bom",
                "assembly__section__bom__project",
                "assembly__section__bom__project__org_unit",
                "assembly__section__bom__project__parent_project",
            ),
            pk=pk,
        )
        project, eff_org, eff_sub = resolve_bom_context(line)
        if not is_bom_contributor_or_manager(
            request.user, project, target_org_unit_id=eff_org, target_subsystem_id=eff_sub
        ):
            return Response(
                {"detail": "You do not have permission to delete this BOM line."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            BomService.delete_line(line)
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ── Cost Items (Level 4 — P/M/F/T) ────────────────────────────────────────────


def _convert_cost_item_write_kwargs(data: dict) -> dict:
    kwargs: dict = {}
    for k in (
        "item_code",
        "sequence_number",
        "item_type",
        "name",
        "comments",
        "quantity",
        "unit",
        "unit_cost",
        "cost_comments",
        "unit_carbon_kg",
        "carbon_comments",
        "needs_review",
        "review_note",
    ):
        if k in data:
            kwargs[k] = data[k]
    if "rate_catalog_item_id" in data:
        kwargs["rate_catalog_item"] = _resolve_fk(
            BomRateCatalogItem, data["rate_catalog_item_id"], "BomRateCatalogItem"
        )
    if "catalog_part_id" in data:
        kwargs["catalog_part"] = _resolve_fk(Part, data["catalog_part_id"], "Part")
    return kwargs


class BomCostItemCreateView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_cost_items_create",
        summary="Add a Level-4 P/M/F/T cost item to a Made BOM line",
        request=BomCostItemWriteSerializer,
        responses={201: BomCostItemSerializer},
    )
    def post(self, request, line_id: int):
        line = get_object_or_404(
            BomLine.objects.select_related(
                "assembly",
                "assembly__section",
                "assembly__section__bom",
                "assembly__section__bom__template",
                "assembly__section__bom__project",
                "assembly__section__bom__project__org_unit",
                "assembly__section__bom__project__parent_project",
            ),
            pk=line_id,
        )
        project, eff_org, eff_sub = resolve_bom_context(line)
        if not is_bom_contributor_or_manager(
            request.user, project, target_org_unit_id=eff_org, target_subsystem_id=eff_sub
        ):
            return Response(
                {"detail": "You do not have permission to add cost items to this BOM line."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = BomCostItemWriteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            kwargs = _convert_cost_item_write_kwargs(serializer.validated_data)
            item = BomService.create_cost_item(bom_line=line, **kwargs)
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(BomCostItemSerializer(item).data, status=status.HTTP_201_CREATED)


class BomCostItemDetailView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_cost_items_partial_update",
        summary="Update a draft P/M/F/T cost item",
        request=BomCostItemWriteSerializer,
        responses=BomCostItemSerializer,
    )
    def patch(self, request, pk: int):
        item = get_object_or_404(
            BomCostItem.objects.select_related(
                "bom_line",
                "bom_line__assembly",
                "bom_line__assembly__section",
                "bom_line__assembly__section__bom",
                "bom_line__assembly__section__bom__project",
                "bom_line__assembly__section__bom__project__org_unit",
                "bom_line__assembly__section__bom__project__parent_project",
            ),
            pk=pk,
        )
        project, eff_org, eff_sub = resolve_bom_context(item)
        if not is_bom_contributor_or_manager(
            request.user, project, target_org_unit_id=eff_org, target_subsystem_id=eff_sub
        ):
            return Response(
                {"detail": "You do not have permission to edit this cost item."},
                status=status.HTTP_403_FORBIDDEN,
            )
        serializer = BomCostItemWriteSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        try:
            kwargs = _convert_cost_item_write_kwargs(serializer.validated_data)
            item = BomService.update_cost_item(item, **kwargs)
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(BomCostItemSerializer(item).data)

    @extend_schema(
        operation_id="bom_cost_items_destroy",
        summary="Delete a draft P/M/F/T cost item",
        responses={204: None},
    )
    def delete(self, request, pk: int):
        item = get_object_or_404(
            BomCostItem.objects.select_related(
                "bom_line",
                "bom_line__assembly",
                "bom_line__assembly__section",
                "bom_line__assembly__section__bom",
                "bom_line__assembly__section__bom__project",
                "bom_line__assembly__section__bom__project__org_unit",
                "bom_line__assembly__section__bom__project__parent_project",
            ),
            pk=pk,
        )
        project, eff_org, eff_sub = resolve_bom_context(item)
        if not is_bom_contributor_or_manager(
            request.user, project, target_org_unit_id=eff_org, target_subsystem_id=eff_sub
        ):
            return Response(
                {"detail": "You do not have permission to delete this cost item."},
                status=status.HTTP_403_FORBIDDEN,
            )
        try:
            BomService.delete_cost_item(item)
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(status=status.HTTP_204_NO_CONTENT)


# ── Workflow & Revisions ──────────────────────────────────────────────────────


class BomSubmitView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_submit",
        summary="Submit a draft BOM for review",
        request=BomWorkflowActionSerializer,
        responses=BomDocumentDetailSerializer,
    )
    def post(self, request, pk: int):
        bom = get_object_or_404(
            BomDocument.objects.select_related("project", "project__org_unit", "project__parent_project"),
            pk=pk,
        )
        if not is_bom_manager(request.user, bom.project):
            return Response(
                {"detail": "You do not have permission to submit this BOM for review."},
                status=status.HTTP_403_FORBIDDEN,
            )
        ser = BomWorkflowActionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            bom = BomWorkflowService.submit(
                bom, actor=request.user, comment=ser.validated_data.get("comment", "")
            )
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        full_bom = _get_bom_detail_queryset().get(pk=bom.pk)
        return Response(BomDocumentDetailSerializer(full_bom, context={"request": request}).data)


class BomApproveView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_approve",
        summary="Approve an in-review BOM (supersedes prior approved revision)",
        request=BomWorkflowActionSerializer,
        responses=BomDocumentDetailSerializer,
    )
    def post(self, request, pk: int):
        bom = get_object_or_404(
            BomDocument.objects.select_related("project", "project__org_unit", "project__parent_project"),
            pk=pk,
        )
        if not is_bom_approver(request.user, bom.project):
            return Response(
                {"detail": "You do not have permission to approve this BOM."},
                status=status.HTTP_403_FORBIDDEN,
            )
        ser = BomWorkflowActionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            bom = BomWorkflowService.approve(
                bom, actor=request.user, comment=ser.validated_data.get("comment", "")
            )
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        full_bom = _get_bom_detail_queryset().get(pk=bom.pk)
        return Response(BomDocumentDetailSerializer(full_bom, context={"request": request}).data)


class BomRequestChangesView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_request_changes",
        summary="Return an in-review BOM to draft with a mandatory comment",
        request=BomWorkflowActionSerializer,
        responses=BomDocumentDetailSerializer,
    )
    def post(self, request, pk: int):
        bom = get_object_or_404(
            BomDocument.objects.select_related("project", "project__org_unit", "project__parent_project"),
            pk=pk,
        )
        if not is_bom_approver(request.user, bom.project):
            return Response(
                {"detail": "You do not have permission to request changes on this BOM."},
                status=status.HTTP_403_FORBIDDEN,
            )
        ser = BomWorkflowActionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            bom = BomWorkflowService.request_changes(
                bom, actor=request.user, comment=ser.validated_data.get("comment", "")
            )
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        full_bom = _get_bom_detail_queryset().get(pk=bom.pk)
        return Response(BomDocumentDetailSerializer(full_bom, context={"request": request}).data)


class BomCreateRevisionView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_create_revision",
        summary="Clone an approved or superseded BOM into a new draft revision (r{N+1})",
        request=BomWorkflowActionSerializer,
        responses={201: BomDocumentDetailSerializer},
    )
    def post(self, request, pk: int):
        bom = get_object_or_404(
            BomDocument.objects.select_related("project", "project__org_unit", "project__parent_project"),
            pk=pk,
        )
        if not is_bom_manager(request.user, bom.project):
            return Response(
                {"detail": "You do not have permission to create a new revision for this BOM."},
                status=status.HTTP_403_FORBIDDEN,
            )
        ser = BomWorkflowActionSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        try:
            new_bom = BomWorkflowService.create_revision(
                bom, actor=request.user, comment=ser.validated_data.get("comment", "")
            )
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        full_bom = _get_bom_detail_queryset().get(pk=new_bom.pk)
        return Response(
            BomDocumentDetailSerializer(full_bom, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


# ── Procurement bridge (Purchasing & Inventory) ──────────────────────────────


class BomProcurementPreviewView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_procurement_preview",
        summary="Preview live stock, open PurchaseRequests, and shortage quantities for BOM items",
        responses=BomProcurementPreviewResponseSerializer,
    )
    def get(self, request, pk: int):
        bom = get_object_or_404(
            BomDocument.objects.select_related("project", "project__org_unit", "project__parent_project"),
            pk=pk,
        )
        if not is_bom_manager(request.user, bom.project):
            return Response(
                {"detail": "You do not have permission to preview procurement for this BOM."},
                status=status.HTTP_403_FORBIDDEN,
            )
        return Response(BomProcurementBridgeService.preview(bom))


class BomGeneratePurchaseRequestsView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_generate_purchase_requests",
        summary="Generate workflow-submitted PurchaseRequests from selected BOM items",
        request=BomGeneratePurchaseRequestsRequestSerializer,
        responses={201: BomGeneratePurchaseRequestsResponseSerializer},
    )
    def post(self, request, pk: int):
        bom = get_object_or_404(
            BomDocument.objects.select_related("project", "project__org_unit", "project__parent_project"),
            pk=pk,
        )
        if not is_bom_manager(request.user, bom.project):
            return Response(
                {"detail": "You do not have permission to generate purchase requests for this BOM."},
                status=status.HTTP_403_FORBIDDEN,
            )
        # SEC-M05: Purchase requests may only be generated from an APPROVED BOM.
        if bom.status != BomStatus.APPROVED:
            return Response(
                {"detail": "Purchase requests can only be generated from an approved BOM."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        selections = request.data.get("selections")
        if not isinstance(selections, list) or not selections:
            return Response(
                {"detail": "'selections' must be a non-empty list of {source_type, source_id, quantity?}."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        req_date = request.data.get("requested_date")
        parsed_date = None
        if req_date:
            from datetime import date as _date

            try:
                parsed_date = _date.fromisoformat(str(req_date))
            except ValueError:
                return Response(
                    {"detail": "requested_date must be ISO format YYYY-MM-DD."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
        try:
            prs = BomProcurementBridgeService.generate_purchase_requests(
                bom,
                actor=request.user,
                selections=selections,
                priority=request.data.get("priority"),
                requested_date=parsed_date,
                default_notes=request.data.get("notes", ""),
            )
        except BomValidationError as exc:
            return Response({"detail": str(exc)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(
            {
                "created": [
                    {
                        "id": pr.id,
                        "part_id": pr.part_id,
                        "quantity": pr.quantity,
                        "status": pr.status,
                        "bom_line_id": pr.bom_line_id,
                        "bom_cost_item_id": pr.bom_cost_item_id,
                    }
                    for pr in prs
                ]
            },
            status=status.HTTP_201_CREATED,
        )


# ── Exports (PDF & CSV) ───────────────────────────────────────────────────────


class BomExportPdfView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_export_pdf",
        summary="Export BOM as competition-ready Landscape A4 PDF",
        parameters=[
            OpenApiParameter(
                "cover_backdrop",
                enum=["readable_card", "transparent"],
                description="Cover page text backdrop mode.",
            ),
        ],
        responses={(200, "application/pdf"): OpenApiTypes.BINARY},
    )
    def get(self, request, pk: int):
        cover_backdrop = request.query_params.get("cover_backdrop")
        if cover_backdrop is not None and cover_backdrop not in ("readable_card", "transparent"):
            return Response(
                {"detail": "cover_backdrop must be 'readable_card' or 'transparent'."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        bom = get_object_or_404(_get_bom_detail_queryset(), pk=pk)
        renderer = get_pdf_renderer(bom)
        pdf_bytes = renderer.render(bom, cover_backdrop=cover_backdrop)
        filename = renderer.get_filename(bom)
        response = HttpResponse(pdf_bytes, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response


class BomExportCsvView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        operation_id="bom_export_csv",
        summary="Export BOM flat table as UTF-8 CSV",
        responses={(200, "text/csv"): OpenApiTypes.BINARY},
    )
    def get(self, request, pk: int):
        bom = get_object_or_404(_get_bom_detail_queryset(), pk=pk)
        csv_bytes = BomCsvExporter.render(bom)
        filename = BomCsvExporter.get_filename(bom)
        response = HttpResponse(csv_bytes, content_type="text/csv; charset=utf-8")
        response["Content-Disposition"] = f'attachment; filename="{filename}"'
        return response
