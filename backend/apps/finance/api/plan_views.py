"""DRF API views for the Procurement Budget Planner (/api/finance/plan/*).

Mounted cleanly under /api/finance/plan/ to avoid any route collision with Project A's
accounting module (/api/finance/{summary,budgets,expenses,sponsorships}/*).
"""
from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.finance.api.plan_serializers import (
    BudgetBlockSerializer,
    BudgetItemSerializer,
    BudgetPlanBlockDetailResponseSerializer,
    BudgetPlanBlockListResponseSerializer,
    BudgetPlanItemDeleteResponseSerializer,
    BudgetPlanItemListResponseSerializer,
    BudgetPlanItemWithSummarySerializer,
    BudgetPlanPhotoResponseSerializer,
    BudgetPlanPhotoUploadRequestSerializer,
    BudgetPlanSummarySerializer,
)
from apps.finance.models import (
    BudgetBlock,
    BudgetItem,
    BudgetPriority,
    BudgetSponsorshipStatus,
    BudgetSubBlock,
)
from apps.finance.permissions import (
    IsFinancePlanAccess,
    IsFinancePlanEditorOrReadOnly,
    allowed_plan_block_ids,
    can_edit_plan_block,
    can_view_plan_block,
    is_finance_plan_editor,
)
from rest_framework.exceptions import PermissionDenied
from apps.finance.services.budget_service import (
    BudgetCalculationService,
    BudgetPhotoService,
)


class BudgetPlanItemPagination(PageNumberPagination):
    page_size = 200
    page_size_query_param = "page_size"
    max_page_size = 500


def _summary_for_request(request) -> dict:
    allowed = allowed_plan_block_ids(request)
    summary = BudgetCalculationService.compute_summary(allowed_block_ids=allowed)
    summary["can_edit"] = is_finance_plan_editor(request)
    return summary


class BudgetPlanSummaryView(APIView):
    """GET /api/finance/plan/summary/ — live computed totals scoped to the viewer's blocks."""

    permission_classes = [IsFinancePlanAccess]

    @extend_schema(
        summary="Live computed 2027 procurement budget summary (FS, ROV + contingency, secured ratio)",
        responses=BudgetPlanSummarySerializer,
    )
    def get(self, request):
        return Response(_summary_for_request(request))


class BudgetPlanBlockListView(APIView):
    """GET /api/finance/plan/blocks/ — list budget blocks within the viewer's scope."""

    permission_classes = [IsFinancePlanAccess]

    @extend_schema(
        operation_id="finance_plan_blocks_list",
        summary="List procurement budget blocks and contingency configuration",
        responses=BudgetPlanBlockListResponseSerializer,
    )
    def get(self, request):
        blocks = BudgetBlock.objects.select_related("project").order_by("position", "id")
        allowed = allowed_plan_block_ids(request)
        if allowed is not None:
            blocks = blocks.filter(pk__in=allowed)
        return Response(
            {
                "results": BudgetBlockSerializer(blocks, many=True).data,
                "summary": _summary_for_request(request),
            }
        )


class BudgetPlanBlockDetailView(APIView):
    """GET / PATCH /api/finance/plan/blocks/<code>/ — inspect or update block config."""

    permission_classes = [IsFinancePlanEditorOrReadOnly]

    @extend_schema(
        summary="Retrieve a procurement budget block with live summary",
        responses=BudgetPlanBlockDetailResponseSerializer,
    )
    def get(self, request, code: str):
        block = get_object_or_404(BudgetBlock.objects.select_related("project"), code=code)
        if not can_view_plan_block(request, block):
            raise PermissionDenied("You do not have permission to view this procurement budget block.")
        data = dict(BudgetBlockSerializer(block).data)
        data["summary"] = _summary_for_request(request)
        return Response(data)

    @extend_schema(
        summary="Update a procurement budget block (e.g. ROV contingency rate or status)",
        request=BudgetBlockSerializer,
        responses=BudgetPlanBlockDetailResponseSerializer,
    )
    def patch(self, request, code: str):
        block = get_object_or_404(BudgetBlock.objects.select_related("project"), code=code)
        if not can_edit_plan_block(request, block):
            raise PermissionDenied("You do not have permission to modify this procurement budget block.")
        ser = BudgetBlockSerializer(block, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        data = dict(ser.data)
        data["summary"] = _summary_for_request(request)
        return Response(data)


class BudgetPlanItemListCreateView(APIView):
    """
    GET  /api/finance/plan/items/ — filtered, ordered list + live computed `summary`.
    POST /api/finance/plan/items/ — create item (computes `total_cost` server-side) + live `summary`.
    """

    permission_classes = [IsFinancePlanEditorOrReadOnly]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    @extend_schema(
        operation_id="finance_plan_items_list",
        summary="List procurement budget items with filters and live summary",
        parameters=[
            OpenApiParameter("block", str, description="Filter by block code (e.g. fs_ic_ev, mate_rov)."),
            OpenApiParameter("project", str, description="Filter by project ID or code."),
            OpenApiParameter("include_shared", bool, description="Include parent program items when filtering a child project."),
            OpenApiParameter("sub_block", enum=[v for v in BudgetSubBlock.values if v], description="Filter by ROV sub-block."),
            OpenApiParameter("category", str, description="Substring match on category."),
            OpenApiParameter("priority", enum=BudgetPriority.values, description="Filter by priority (P1 / P2)."),
            OpenApiParameter("status", enum=BudgetSponsorshipStatus.values, description="Filter by sponsorship status."),
            OpenApiParameter("search", str, description="Search in name, category, description, supplier, or raw status."),
            OpenApiParameter("has_photo", bool, description="Filter items with or without a photo."),
            OpenApiParameter("page", int, description="Page number."),
            OpenApiParameter("page_size", int, description="Items per page (max 500)."),
        ],
        responses=BudgetPlanItemListResponseSerializer,
    )
    def get(self, request):
        qs = BudgetItem.objects.select_related("block", "project", "supplier_ref").order_by(
            "block__position", "position", "id"
        )
        allowed = allowed_plan_block_ids(request)
        if allowed is not None:
            qs = qs.filter(block_id__in=allowed)
        block = request.query_params.get("block")
        if block:
            qs = qs.filter(block__code=block)
        project_param = request.query_params.get("project")
        if project_param:
            include_shared = request.query_params.get("include_shared") in ("true", "1")
            if project_param.isdigit():
                q_proj = Q(project_id=int(project_param))
                if include_shared:
                    q_proj |= Q(project__sub_projects__id=int(project_param))
                qs = qs.filter(q_proj).distinct()
            else:
                q_proj = Q(project__code=project_param)
                if include_shared:
                    q_proj |= Q(project__sub_projects__code=project_param)
                qs = qs.filter(q_proj).distinct()
        sub_block = request.query_params.get("sub_block")
        if sub_block:
            qs = qs.filter(sub_block=sub_block)
        category = request.query_params.get("category")
        if category:
            qs = qs.filter(category__icontains=category)
        priority = request.query_params.get("priority")
        if priority:
            qs = qs.filter(priority=priority.upper())
        status_param = request.query_params.get("status")
        if status_param:
            qs = qs.filter(status=status_param)
        search = request.query_params.get("search")
        if search:
            qs = qs.filter(
                Q(name__icontains=search)
                | Q(category__icontains=search)
                | Q(description__icontains=search)
                | Q(supplier__icontains=search)
                | Q(status_raw__icontains=search)
            )
        has_photo = request.query_params.get("has_photo")
        if has_photo in ("true", "1"):
            qs = qs.filter(
                (Q(photo_path__isnull=False) & ~Q(photo_path=""))
                | (Q(photo_url__isnull=False) & ~Q(photo_url=""))
            )
        elif has_photo in ("false", "0"):
            qs = qs.filter(
                (Q(photo_path__isnull=True) | Q(photo_path=""))
                & (Q(photo_url__isnull=True) | Q(photo_url=""))
            )

        paginator = BudgetPlanItemPagination()
        page = paginator.paginate_queryset(qs, request, view=self)
        ser = BudgetItemSerializer(page, many=True, context={"request": request})
        resp = paginator.get_paginated_response(ser.data)
        resp.data["summary"] = _summary_for_request(request)
        return resp

    @extend_schema(
        summary="Create a procurement budget item (computes total_cost server-side)",
        request=BudgetItemSerializer,
        responses={201: BudgetPlanItemWithSummarySerializer},
    )
    def post(self, request):
        ser = BudgetItemSerializer(data=request.data, context={"request": request})
        ser.is_valid(raise_exception=True)
        target_block = ser.validated_data["block"]
        if not can_edit_plan_block(request, target_block):
            raise PermissionDenied("You do not have permission to add items to this procurement budget block.")
        item = ser.save()
        item = BudgetItem.objects.select_related("block", "project", "supplier_ref").get(pk=item.pk)
        out = dict(BudgetItemSerializer(item, context={"request": request}).data)
        out["summary"] = _summary_for_request(request)
        return Response(out, status=status.HTTP_201_CREATED)


class BudgetPlanItemDetailView(APIView):
    """
    GET    /api/finance/plan/items/<pk>/ — single item with resolved `photo` + `summary`.
    PATCH  /api/finance/plan/items/<pk>/ — partial update (recomputes total server-side) + `summary`.
    PUT    /api/finance/plan/items/<pk>/ — full update (recomputes total server-side) + `summary`.
    DELETE /api/finance/plan/items/<pk>/ — delete item and return live recomputed `summary`.
    """

    permission_classes = [IsFinancePlanEditorOrReadOnly]
    parser_classes = [JSONParser, FormParser, MultiPartParser]

    def _get_item(self, pk: int) -> BudgetItem:
        return get_object_or_404(
            BudgetItem.objects.select_related("block__project", "project", "supplier_ref"),
            pk=pk,
        )

    @extend_schema(
        summary="Retrieve a procurement budget item with live summary",
        responses=BudgetPlanItemWithSummarySerializer,
    )
    def get(self, request, pk: int):
        item = self._get_item(pk)
        if not can_view_plan_block(request, item.block):
            raise PermissionDenied("You do not have permission to view this procurement budget item.")
        out = dict(BudgetItemSerializer(item, context={"request": request}).data)
        out["summary"] = _summary_for_request(request)
        return Response(out)

    @extend_schema(
        summary="Partially update a procurement budget item",
        request=BudgetItemSerializer,
        responses=BudgetPlanItemWithSummarySerializer,
    )
    def patch(self, request, pk: int):
        item = self._get_item(pk)
        if not can_edit_plan_block(request, item.block):
            raise PermissionDenied("You do not have permission to modify this procurement budget item.")
        ser = BudgetItemSerializer(
            item, data=request.data, partial=True, context={"request": request}
        )
        ser.is_valid(raise_exception=True)
        new_block = ser.validated_data.get("block", item.block)
        if not can_edit_plan_block(request, new_block):
            raise PermissionDenied("You do not have permission to move this item to the target budget block.")
        item = ser.save()
        item = self._get_item(item.pk)
        out = dict(BudgetItemSerializer(item, context={"request": request}).data)
        out["summary"] = _summary_for_request(request)
        return Response(out)

    @extend_schema(
        summary="Replace a procurement budget item",
        request=BudgetItemSerializer,
        responses=BudgetPlanItemWithSummarySerializer,
    )
    def put(self, request, pk: int):
        item = self._get_item(pk)
        if not can_edit_plan_block(request, item.block):
            raise PermissionDenied("You do not have permission to modify this procurement budget item.")
        ser = BudgetItemSerializer(
            item, data=request.data, partial=False, context={"request": request}
        )
        ser.is_valid(raise_exception=True)
        new_block = ser.validated_data.get("block", item.block)
        if not can_edit_plan_block(request, new_block):
            raise PermissionDenied("You do not have permission to move this item to the target budget block.")
        item = ser.save()
        item = self._get_item(item.pk)
        out = dict(BudgetItemSerializer(item, context={"request": request}).data)
        out["summary"] = _summary_for_request(request)
        return Response(out)

    @extend_schema(
        summary="Delete a procurement budget item and recompute summary",
        responses={200: BudgetPlanItemDeleteResponseSerializer},
    )
    def delete(self, request, pk: int):
        item = self._get_item(pk)
        if not can_edit_plan_block(request, item.block):
            raise PermissionDenied("You do not have permission to delete this procurement budget item.")
        deleted_id = item.pk
        BudgetPhotoService.delete_photo(item)
        item.delete()
        return Response(
            {
                "deleted_id": deleted_id,
                "summary": _summary_for_request(request),
            },
            status=status.HTTP_200_OK,
        )


class BudgetPlanItemPhotoView(APIView):
    """
    GET    /api/finance/plan/items/<pk>/photo/ — stream private stored photo (authenticated, nosniff).
    POST   /api/finance/plan/items/<pk>/photo/ — upload JPEG/PNG/WEBP (<= 5 MB), Pillow-verified.
    DELETE /api/finance/plan/items/<pk>/photo/ — remove stored local photo (falls back to photo_url).
    """

    permission_classes = [IsFinancePlanEditorOrReadOnly]
    parser_classes = [MultiPartParser, FormParser]

    @extend_schema(
        summary="Stream the authenticated private photo of a procurement budget item",
        responses={(200, "image/*"): OpenApiTypes.BINARY},
    )
    def get(self, request, pk: int):
        item = get_object_or_404(BudgetItem.objects.select_related("block__project"), pk=pk)
        if not can_view_plan_block(request, item.block):
            raise PermissionDenied("You do not have permission to view this procurement budget item.")
        opened = BudgetPhotoService.open_stored_photo(item)
        if opened is None:
            raise Http404("No stored photo for this budget item.")
        file_obj, content_type = opened
        response = FileResponse(file_obj, content_type=content_type)
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "private, max-age=300"
        return response

    @extend_schema(
        summary="Upload a Pillow-validated photo (JPEG/PNG/WEBP <= 5 MB) for a budget item",
        request=BudgetPlanPhotoUploadRequestSerializer,
        responses=BudgetPlanPhotoResponseSerializer,
    )
    def post(self, request, pk: int):
        item = get_object_or_404(BudgetItem.objects.select_related("block__project"), pk=pk)
        if not can_edit_plan_block(request, item.block):
            raise PermissionDenied("You do not have permission to modify this procurement budget item.")
        uploaded = request.FILES.get("file") or request.FILES.get("photo")
        try:
            item = BudgetPhotoService.upload_photo(item, uploaded)
        except DjangoValidationError as exc:
            detail = exc.message_dict if hasattr(exc, "message_dict") else {"file": exc.messages}
            return Response(detail, status=status.HTTP_400_BAD_REQUEST)

        resolved = BudgetPhotoService.resolve_photo_url(item, request=request)
        return Response(
            {
                "id": item.pk,
                "photo": resolved,
                "url": resolved,
                "photo_path": item.photo_path,
                "photo_url": item.photo_url,
            },
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        summary="Delete the locally stored photo of a budget item",
        responses={200: BudgetPlanPhotoResponseSerializer},
    )
    def delete(self, request, pk: int):
        item = get_object_or_404(BudgetItem.objects.select_related("block__project"), pk=pk)
        if not can_edit_plan_block(request, item.block):
            raise PermissionDenied("You do not have permission to modify this procurement budget item.")
        item = BudgetPhotoService.delete_photo(item)
        resolved = BudgetPhotoService.resolve_photo_url(item, request=request)
        return Response(
            {
                "id": item.pk,
                "photo": resolved,
                "photo_path": item.photo_path,
                "photo_url": item.photo_url,
            },
            status=status.HTTP_200_OK,
        )
