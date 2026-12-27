"""DRF API views for the Procurement Budget Planner (/api/finance/plan/*).

Mounted cleanly under /api/finance/plan/ to avoid any route collision with Project A's
accounting module (/api/finance/{summary,budgets,expenses,sponsorships}/*).

There is one plan per season: `?season=<id>` chooses it, the current season by default.
"""
from __future__ import annotations

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from django.db.models import Q
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from django.utils.translation import gettext as _
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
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
    BudgetPlanSeasonListSerializer,
    BudgetPlanStartSerializer,
    BudgetPlanSummarySerializer,
    PurchasePlanSerializer,
    PurchasePlanWriteSerializer,
    PurchasesWithoutLineSerializer,
)
from apps.finance.models import (
    BudgetBlock,
    BudgetBlockCode,
    BudgetItem,
    BudgetPriority,
    BudgetSponsorshipStatus,
    BudgetSubBlock,
    FinanceAuditLog,
)
from apps.finance.permissions import (
    IsFinancePlanAccess,
    IsFinancePlanEditorOrReadOnly,
    allowed_plan_block_ids,
    can_edit_plan,
    can_edit_plan_block,
    can_start_plans,
    can_view_plan_block,
    plan_unit_ids,
)
from apps.finance.services import plan_seasons
from apps.finance.services.budget_service import (
    BudgetCalculationService,
    BudgetPhotoService,
)
from apps.finance.services.plan_purchases import (
    amounts_of,
    figures,
    has_purchases,
    lines_to_choose,
    with_purchases,
    without_line,
)
from apps.purchasing.access import purchasing_access_for
from apps.purchasing.models import PurchaseRequest, PurchaseStatus
from apps.task_management.models import Season

SEASON_PARAMETER = OpenApiParameter("season", int, description="Season id (default: the current season).")


class BudgetPlanItemPagination(PageNumberPagination):
    page_size = 200
    page_size_query_param = "page_size"
    max_page_size = 500


def _season_of(request) -> Season | None:
    """The season asked for with `?season=`, else the current one."""
    value = request.query_params.get("season")
    if not value:
        return plan_seasons.current_season()
    if not value.isdigit():
        raise ValidationError({"season": "A season id is expected."})
    return get_object_or_404(Season, pk=value)


def _season_data(season: Season) -> dict:
    return {
        "id": season.pk,
        "label": season.label,
        "is_current": season.is_active,
        "is_past": plan_seasons.is_past(season),
    }


def _summary_for_request(request, season: Season | None) -> dict:
    summary = BudgetCalculationService.compute_summary(season, allowed_block_ids=allowed_plan_block_ids(request))
    summary["season"] = _season_data(season) if season is not None else None
    summary["can_edit"] = can_edit_plan(request, season)
    return summary


class BudgetPlanSeasonsView(APIView):
    """
    GET  /api/finance/plan/seasons/ — the seasons whose plan the viewer sees, and those an admin may start.
    POST /api/finance/plan/seasons/ — start the plan of a season, empty or copied from another (club admins).
    """

    permission_classes = [IsFinancePlanAccess]

    def _payload(self, request) -> dict:
        allowed = allowed_plan_block_ids(request)
        blocks = BudgetBlock.objects.all() if allowed is None else BudgetBlock.objects.filter(pk__in=allowed)
        current = plan_seasons.current_season()
        seen = Season.objects.filter(
            Q(pk__in=blocks.values("season_id")) | Q(pk=current.pk if current is not None else None)
        )
        can_start = can_start_plans(request)
        to_start = []
        if can_start:
            for season in plan_seasons.seasons_to_start():
                to_start.append((season.pk, season.label, plan_seasons.suggested_projects(season)))
            year = plan_seasons.next_season_year()
            if year is not None:
                to_start.append((None, plan_seasons.season_label(year), plan_seasons.suggested_projects(None)))
        return {
            "results": [
                {**_season_data(season), "item_count": season.line_count}
                for season in plan_seasons.with_line_counts(seen, allowed).order_by("-year", "-id")
            ],
            "can_start": can_start,
            "to_start": [
                {
                    "id": pk,
                    "label": label,
                    "fs_project": projects[BudgetBlockCode.FS_IC_EV],
                    "rov_project": projects[BudgetBlockCode.MATE_ROV],
                }
                for pk, label, projects in to_start
            ],
        }

    @extend_schema(
        operation_id="finance_plan_seasons_list",
        summary="List the seasons with a procurement budget plan",
        responses=BudgetPlanSeasonListSerializer,
    )
    def get(self, request):
        return Response(self._payload(request))

    @extend_schema(
        operation_id="finance_plan_seasons_start",
        summary="Start the procurement budget plan of a season, empty or copied from another (club admins)",
        request=BudgetPlanStartSerializer,
        responses={201: BudgetPlanSummarySerializer},
    )
    def post(self, request):
        if not can_start_plans(request):
            raise PermissionDenied("Only the club admins start the budget plan of a season.")
        ser = BudgetPlanStartSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        data = ser.validated_data
        try:
            season = plan_seasons.start_plan(
                data["season"],
                copy_from=data.get("copy_from"),
                projects={
                    BudgetBlockCode.FS_IC_EV.value: data.get("fs_project"),
                    BudgetBlockCode.MATE_ROV.value: data.get("rov_project"),
                },
            )
        except plan_seasons.PlanNotEmpty:
            raise ValidationError({"season": "The plan of this season already has lines."}) from None
        return Response(_summary_for_request(request, season), status=status.HTTP_201_CREATED)


class BudgetPlanSummaryView(APIView):
    """GET /api/finance/plan/summary/ — live computed totals scoped to the viewer's blocks."""

    permission_classes = [IsFinancePlanAccess]

    @extend_schema(
        summary="Live computed procurement budget summary of a season (FS, ROV + contingency, secured ratio)",
        parameters=[SEASON_PARAMETER],
        responses=BudgetPlanSummarySerializer,
    )
    def get(self, request):
        return Response(_summary_for_request(request, _season_of(request)))


class BudgetPlanBlockListView(APIView):
    """GET /api/finance/plan/blocks/ — list budget blocks within the viewer's scope."""

    permission_classes = [IsFinancePlanAccess]

    @extend_schema(
        operation_id="finance_plan_blocks_list",
        summary="List procurement budget blocks and contingency configuration",
        parameters=[SEASON_PARAMETER],
        responses=BudgetPlanBlockListResponseSerializer,
    )
    def get(self, request):
        season = _season_of(request)
        blocks = BudgetBlock.objects.filter(season=season).select_related("project").order_by("position", "id")
        allowed = allowed_plan_block_ids(request)
        if allowed is not None:
            blocks = blocks.filter(pk__in=allowed)
        return Response(
            {
                "results": BudgetBlockSerializer(blocks, many=True).data,
                "summary": _summary_for_request(request, season),
            }
        )


class BudgetPlanBlockDetailView(APIView):
    """GET / PATCH /api/finance/plan/blocks/<code>/ — inspect or update block config."""

    permission_classes = [IsFinancePlanEditorOrReadOnly]

    @extend_schema(
        summary="Retrieve a procurement budget block with live summary",
        parameters=[SEASON_PARAMETER],
        responses=BudgetPlanBlockDetailResponseSerializer,
    )
    def get(self, request, code: str):
        block = get_object_or_404(BudgetBlock.objects.select_related("season", "project"), season=_season_of(request), code=code)
        if not can_view_plan_block(request, block):
            raise PermissionDenied("You do not have permission to view this procurement budget block.")
        data = dict(BudgetBlockSerializer(block).data)
        data["summary"] = _summary_for_request(request, block.season)
        return Response(data)

    @extend_schema(
        summary="Update a procurement budget block (e.g. ROV contingency rate or status)",
        parameters=[SEASON_PARAMETER],
        request=BudgetBlockSerializer,
        responses=BudgetPlanBlockDetailResponseSerializer,
    )
    def patch(self, request, code: str):
        block = get_object_or_404(BudgetBlock.objects.select_related("season", "project"), season=_season_of(request), code=code)
        if not can_edit_plan_block(request, block):
            raise PermissionDenied("You do not have permission to modify this procurement budget block.")
        ser = BudgetBlockSerializer(block, data=request.data, partial=True)
        ser.is_valid(raise_exception=True)
        ser.save()
        data = dict(ser.data)
        data["summary"] = _summary_for_request(request, block.season)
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
            SEASON_PARAMETER,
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
        season = _season_of(request)
        qs = with_purchases(BudgetItem.objects.filter(block__season=season)).select_related("block", "project", "supplier_ref", "sponsorship").order_by(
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
        resp.data["summary"] = _summary_for_request(request, season)
        return resp

    @extend_schema(
        summary="Create a procurement budget item (computes total_cost server-side)",
        parameters=[SEASON_PARAMETER],
        request=BudgetItemSerializer,
        responses={201: BudgetPlanItemWithSummarySerializer},
    )
    def post(self, request):
        season = _season_of(request)
        ser = BudgetItemSerializer(data=request.data, context={"request": request, "season": season})
        ser.is_valid(raise_exception=True)
        target_block = ser.validated_data["block"]
        if not can_edit_plan_block(request, target_block):
            raise PermissionDenied("You do not have permission to add items to this procurement budget block.")
        item = ser.save()
        item = BudgetItem.objects.select_related("block", "project", "supplier_ref", "sponsorship").get(pk=item.pk)
        out = dict(BudgetItemSerializer(item, context={"request": request}).data)
        out["summary"] = _summary_for_request(request, season)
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
            with_purchases(BudgetItem.objects.select_related(
                "block__season", "block__project", "project", "supplier_ref", "sponsorship"
            )),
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
        out["summary"] = _summary_for_request(request, item.block.season)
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
            item, data=request.data, partial=True, context={"request": request, "season": item.block.season}
        )
        ser.is_valid(raise_exception=True)
        new_block = ser.validated_data.get("block", item.block)
        if not can_edit_plan_block(request, new_block):
            raise PermissionDenied("You do not have permission to move this item to the target budget block.")
        item = ser.save()
        item = self._get_item(item.pk)
        out = dict(BudgetItemSerializer(item, context={"request": request}).data)
        out["summary"] = _summary_for_request(request, item.block.season)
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
            item, data=request.data, partial=False, context={"request": request, "season": item.block.season}
        )
        ser.is_valid(raise_exception=True)
        new_block = ser.validated_data.get("block", item.block)
        if not can_edit_plan_block(request, new_block):
            raise PermissionDenied("You do not have permission to move this item to the target budget block.")
        item = ser.save()
        item = self._get_item(item.pk)
        out = dict(BudgetItemSerializer(item, context={"request": request}).data)
        out["summary"] = _summary_for_request(request, item.block.season)
        return Response(out)

    @extend_schema(
        summary="Delete a procurement budget item and recompute summary",
        responses={200: BudgetPlanItemDeleteResponseSerializer},
    )
    def delete(self, request, pk: int):
        item = self._get_item(pk)
        if not can_edit_plan_block(request, item.block):
            raise PermissionDenied("You do not have permission to delete this procurement budget item.")
        if has_purchases(item):
            raise ValidationError({"detail": _("Purchases are on this line: put them on another one first.")})
        deleted_id, season = item.pk, item.block.season
        BudgetPhotoService.delete_photo(item)
        item.delete()
        return Response(
            {
                "deleted_id": deleted_id,
                "summary": _summary_for_request(request, season),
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
        item = get_object_or_404(BudgetItem.objects.select_related("block__season", "block__project"), pk=pk)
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
        item = get_object_or_404(BudgetItem.objects.select_related("block__season", "block__project"), pk=pk)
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
        item = get_object_or_404(BudgetItem.objects.select_related("block__season", "block__project"), pk=pk)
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


# --- The purchases on the lines of the plan ---

LISTED = 50  # purchases without a line shown at once


def _changeable_blocks(request) -> set[int]:
    """The blocks the viewer may put purchases on: those they see for the staff of purchasing, those they edit for
    the others. Never those of a past season."""
    allowed = allowed_plan_block_ids(request)
    blocks = BudgetBlock.objects.select_related("season", "project__parent_project")
    if allowed is not None:
        blocks = blocks.filter(pk__in=allowed)
    buys = purchasing_access_for(request).can_manage()
    current = plan_seasons.current_season()
    return {
        block.pk for block in blocks
        if not plan_seasons.is_past(block.season, current) and (buys or can_edit_plan_block(request, block))
    }


def _choices(blocks: set[int]):
    season = plan_seasons.current_season()
    return lines_to_choose(season, blocks) if season is not None and blocks else BudgetItem.objects.none()


class BudgetPlanPurchaseView(APIView):
    """
    GET /api/finance/plan/purchases/<purchase request>/ — the line of the plan the purchase is on.
    PUT /api/finance/plan/purchases/<purchase request>/ — put it on a line, or on none (`{"line": null}`).
    """

    permission_classes = [IsFinancePlanAccess]

    def _answer(self, request, purchase, blocks):
        item = None
        if purchase.budget_item_id is not None:
            item = with_purchases(BudgetItem.objects.select_related("block__season")).get(pk=purchase.budget_item_id)
        seen = item is not None and can_view_plan_block(request, item.block)
        line = None
        if seen:
            line = {
                "id": item.pk, "name": item.name, "category": item.category, "block_name": item.block.name,
                "season": item.block.season.label, "season_id": item.block.season_id, "planned": item.total_cost,
                **{name: value for name, value in figures(item).items() if name != "purchases"},
            }
        can_change = self._can_change(purchase, item, blocks)
        return Response(PurchasePlanSerializer({
            "line": line, "is_elsewhere": item is not None and not seen, "can_change": can_change,
            "options": _choices(blocks) if can_change else [],
        }).data)

    @staticmethod
    def _can_change(purchase, item, blocks) -> bool:
        if item is not None:
            return item.block_id in blocks  # off this line: its own rights first
        return bool(blocks) and purchase.status != PurchaseStatus.ANNULE

    @extend_schema(
        operation_id="finance_plan_purchase_retrieve",
        summary="The line of the budget plan a purchase is on",
        responses=PurchasePlanSerializer,
    )
    def get(self, request, pk: int):
        return self._answer(request, get_object_or_404(PurchaseRequest, pk=pk), _changeable_blocks(request))

    @extend_schema(
        operation_id="finance_plan_purchase_update",
        summary="Put a purchase on a line of the budget plan, or on none",
        request=PurchasePlanWriteSerializer,
        responses=PurchasePlanSerializer,
    )
    def put(self, request, pk: int):
        blocks = _changeable_blocks(request)
        ser = PurchasePlanWriteSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        line = ser.validated_data["line"]
        with transaction.atomic():
            purchase = get_object_or_404(PurchaseRequest.objects.select_for_update(of=("self",)), pk=pk)
            before = BudgetItem.objects.filter(pk=purchase.budget_item_id).first()
            if not self._can_change(purchase, before, blocks) or (line is not None and line.block_id not in blocks):
                raise PermissionDenied(_("You cannot put this purchase on this line of the budget plan."))
            if line is not None and purchase.status == PurchaseStatus.ANNULE:
                raise ValidationError({"line": _("This purchase was cancelled.")})
            if (line.pk if line else None) != purchase.budget_item_id:
                purchase.budget_item = line
                purchase.save(update_fields=["budget_item", "updated_at"])
                FinanceAuditLog.objects.create(
                    actor=request.user, action="PUT_ON_PLAN_LINE", entity_type="PurchaseRequest", entity_id=purchase.pk,
                    before_json={"budget_item_id": before.pk if before else None},
                    after_json={"budget_item_id": line.pk if line else None},
                )
        return self._answer(request, purchase, blocks)


class BudgetPlanPurchasesView(APIView):
    """GET /api/finance/plan/purchases/ — the purchases of the season that are on no line of its plan."""

    permission_classes = [IsFinancePlanAccess]

    @extend_schema(
        operation_id="finance_plan_purchases_without_line",
        summary="The purchases of a season on no line of the budget plan",
        parameters=[SEASON_PARAMETER],
        responses=PurchasesWithoutLineSerializer,
    )
    def get(self, request):
        season = _season_of(request)
        found = []
        if season is not None:
            found = list(without_line(season, plan_unit_ids(request)))
        rows, total = [], 0
        for purchase in found:
            ordered, paid, priced = amounts_of(purchase)
            total += ordered + paid
            order = next(iter(purchase.orders.all()), None)
            rows.append({
                "id": purchase.pk, "part": purchase.part.name, "quantity": purchase.quantity, "status": purchase.status,
                "ordered": ordered, "paid": paid, "priced": priced, "ordered_at": order.ordered_at if order else None,
            })
        # The plan of a past season does not change any more.
        blocks = _changeable_blocks(request) if season is not None and not plan_seasons.is_past(season) else set()
        options = _choices(blocks) if rows else []
        return Response(PurchasesWithoutLineSerializer({
            "count": len(rows), "amount": total, "can_change": bool(blocks), "results": rows[:LISTED], "options": options,
        }).data)
