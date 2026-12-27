"""
Unidirectional BOM -> Purchasing & Inventory bridge service.

Keeps domain boundaries strictly clean:
  - Reads live warehouse stock from `apps.inventory.StockItem` (never duplicated in BOM).
  - Reads live open requests from `apps.purchasing.PurchaseRequest` across all 4 active
    Project A workflow statuses (`a_valider_chef`, `a_valider_operations`, `a_commander`, `en_commande`).
  - Explicitly creates `purchasing.PurchaseRequest` records routed through Project A's
    `apps.purchasing.workflow.submit()` (creating `PurchaseRequestEvent`, auto-advancing
    approval steps the caller authorizes, and dispatching notifications), while preserving
    approved BOM immutability.
"""
from __future__ import annotations

import math
from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

from django.db import transaction
from django.db.models import Sum

from apps.bom.models import (
    BomCostItem,
    BomDocument,
    BomLine,
    BomSection,
    BomStatus,
    CostItemType,
    MakeOrBuy,
)
from apps.bom.services.exceptions import BomValidationError
from apps.inventory.models import StockItem
from apps.purchasing import workflow as purchasing_workflow
from apps.purchasing.access import OPEN as OPEN_PURCHASE_STATUSES
from apps.purchasing.access import PurchasingAccess
from apps.purchasing.models import (
    Part,
    PartCategory,
    PurchasePriority,
    PurchaseRequest,
    PurchaseStatus,
)

SECTION_CODE_TO_PART_CATEGORY = {
    "BR": PartCategory.BRAKES,
    "FR": PartCategory.CHASSIS_BODY,
    "DR": PartCategory.DRIVETRAIN,
    "EN": PartCategory.ENGINE_TRACTIVE,
    "EL": PartCategory.LOW_VOLTAGE,
    "ST": PartCategory.STEERING,
    "SU": PartCategory.SUSPENSION,
    "WT": PartCategory.WHEELS_TYRES,
}

PURCHASABLE_COST_ITEM_TYPES = (
    CostItemType.MATERIAL,
    CostItemType.FASTENER,
    CostItemType.TOOLING,
)


class BomProcurementBridgeService:
    """Live stock shortage preview and explicit PurchaseRequest handoff from a BOM."""

    @classmethod
    def preview(cls, bom: BomDocument) -> dict[str, Any]:
        """
        Return live availability, existing open purchase requests, and recommended order
        quantities for all Bought ('b') parts and Material/Fastener/Tooling ('M'/'F'/'T') cost items.
        """
        sections = list(
            BomSection.objects.filter(bom=bom)
            .order_by("sort_order", "id")
            .prefetch_related("assemblies__lines__cost_items")
        )

        line_ids: list[int] = []
        cost_item_ids: list[int] = []
        part_ids: set[int] = set()
        candidates: list[dict[str, Any]] = []

        for sec in sections:
            for asm in sec.assemblies.all():
                for line in asm.lines.all():
                    if line.make_or_buy == MakeOrBuy.BOUGHT:
                        line_ids.append(line.id)
                        if line.catalog_part_id:
                            part_ids.add(line.catalog_part_id)
                        candidates.append(
                            {
                                "source_type": "line",
                                "source_id": line.id,
                                "code": line.line_code,
                                "section_code": sec.code,
                                "assembly_name": asm.name,
                                "parent_part_name": None,
                                "name": line.name,
                                "classification": "b",
                                "required_qty": line.quantity,
                                "unit": line.unit,
                                "catalog_part_id": line.catalog_part_id,
                                "estimated_unit_cost": (
                                    f"{line.unit_cost:.6f}" if line.unit_cost is not None else None
                                ),
                            }
                        )
                    else:
                        for ci in line.cost_items.all():
                            if ci.item_type not in PURCHASABLE_COST_ITEM_TYPES:
                                continue
                            cost_item_ids.append(ci.id)
                            if ci.catalog_part_id:
                                part_ids.add(ci.catalog_part_id)
                            # Approved FSUK per-unit rule: total needed = parent line qty * sub-item qty
                            total_req = line.quantity * ci.quantity
                            candidates.append(
                                {
                                    "source_type": "cost_item",
                                    "source_id": ci.id,
                                    "code": ci.item_code,
                                    "section_code": sec.code,
                                    "assembly_name": asm.name,
                                    "parent_part_name": line.name,
                                    "name": ci.name,
                                    "classification": ci.item_type,
                                    "required_qty": total_req,
                                    "unit": ci.unit,
                                    "catalog_part_id": ci.catalog_part_id,
                                    "estimated_unit_cost": (
                                        f"{ci.unit_cost:.6f}" if ci.unit_cost is not None else None
                                    ),
                                }
                            )

        # Live warehouse stock map (1 query)
        stock_map: dict[int, int] = {}
        if part_ids:
            for row in (
                StockItem.objects.filter(part_id__in=part_ids)
                .values("part_id")
                .annotate(avail=Sum("quantity_available"))
            ):
                stock_map[row["part_id"]] = int(row["avail"] or 0)

        # Live open PurchaseRequest map across all 4 active Project A statuses (up to 2 queries)
        open_pr_by_line: dict[int, int] = {}
        if line_ids:
            for row in (
                PurchaseRequest.objects.filter(
                    bom_line_id__in=line_ids, status__in=OPEN_PURCHASE_STATUSES
                )
                .values("bom_line_id")
                .annotate(total_qty=Sum("quantity"))
            ):
                open_pr_by_line[row["bom_line_id"]] = int(row["total_qty"] or 0)

        open_pr_by_ci: dict[int, int] = {}
        if cost_item_ids:
            for row in (
                PurchaseRequest.objects.filter(
                    bom_cost_item_id__in=cost_item_ids, status__in=OPEN_PURCHASE_STATUSES
                )
                .values("bom_cost_item_id")
                .annotate(total_qty=Sum("quantity"))
            ):
                open_pr_by_ci[row["bom_cost_item_id"]] = int(row["total_qty"] or 0)

        items_out: list[dict[str, Any]] = []
        total_shortage_items = 0
        for c in candidates:
            avail = stock_map.get(c["catalog_part_id"], 0) if c["catalog_part_id"] else 0
            open_pr = (
                open_pr_by_line.get(c["source_id"], 0)
                if c["source_type"] == "line"
                else open_pr_by_ci.get(c["source_id"], 0)
            )
            net_needed = c["required_qty"] - Decimal(avail) - Decimal(open_pr)
            recommended = int(math.ceil(net_needed)) if net_needed > 0 else 0
            if recommended > 0:
                total_shortage_items += 1
            items_out.append(
                {
                    **c,
                    "required_qty": f"{c['required_qty']:.4f}",
                    "stock_available_qty": avail,
                    "existing_open_pr_qty": open_pr,
                    "recommended_order_qty": recommended,
                }
            )

        return {
            "bom_id": bom.id,
            "revision_label": bom.revision_label,
            "currency": bom.currency,
            "total_purchasable_items": len(items_out),
            "items_with_shortage": total_shortage_items,
            "items": items_out,
        }

    @classmethod
    def _ensure_catalog_part(
        cls,
        *,
        bom: BomDocument,
        section_code: str,
        name: str,
        reference: str,
        comments: str,
        subsystem_id: int | None,
        org_unit_id: int | None,
        existing_part: Part | None,
    ) -> Part:
        if existing_part is not None:
            return existing_part
        category = SECTION_CODE_TO_PART_CATEGORY.get(section_code.upper(), PartCategory.OTHER)
        return Part.objects.create(
            category=category,
            name=name[:255],
            description=comments or "",
            reference=(reference or "")[:150],
            subsystem_id=subsystem_id,
            org_unit_id=org_unit_id,
        )

    @classmethod
    @transaction.atomic
    def generate_purchase_requests(
        cls,
        bom: BomDocument,
        *,
        actor,
        selections: list[dict[str, Any]],
        priority: str | None = None,
        requested_date: date | None = None,
        default_notes: str = "",
    ) -> list[PurchaseRequest]:
        if not selections:
            raise BomValidationError("At least one BOM item must be selected to generate purchase requests.")
        if priority is not None and priority not in PurchasePriority.values:
            raise BomValidationError(f"Invalid priority '{priority}'.")

        preview_data = cls.preview(bom)
        rec_map = {
            (row["source_type"], row["source_id"]): row["recommended_order_qty"]
            for row in preview_data["items"]
        }

        access = PurchasingAccess(SimpleNamespace(user=actor))
        created_prs: list[PurchaseRequest] = []
        bom_is_draft = bom.status == BomStatus.DRAFT

        for sel in selections:
            src_type = sel.get("source_type")
            src_id = sel.get("source_id")
            if src_type not in ("line", "cost_item") or not isinstance(src_id, int):
                raise BomValidationError(
                    "Each selection requires source_type ('line'|'cost_item') and integer source_id."
                )

            qty = sel.get("quantity")
            if qty is None:
                qty = rec_map.get((src_type, src_id), 0)
            if not isinstance(qty, int) or qty <= 0:
                raise BomValidationError(
                    f"Order quantity for {src_type} #{src_id} must be a positive integer "
                    f"(recommended={rec_map.get((src_type, src_id), 0)})."
                )

            item_notes = (sel.get("notes") or default_notes or "").strip()

            if src_type == "line":
                line = (
                    BomLine.objects.select_related(
                        "assembly", "assembly__section", "catalog_part", "subsystem", "assembly__subsystem"
                    )
                    .filter(pk=src_id, assembly__section__bom_id=bom.id)
                    .first()
                )
                if line is None:
                    raise BomValidationError(f"BOM line #{src_id} does not belong to BOM #{bom.id}.")
                if line.make_or_buy != MakeOrBuy.BOUGHT:
                    raise BomValidationError(
                        f"BOM line #{src_id} ('{line.name}') is Made ('m'). Select its M/F/T breakdown items instead."
                    )
                subsystem = line.subsystem or line.assembly.subsystem
                org_unit_id = (
                    line.owner_org_unit_id
                    or line.assembly.owner_org_unit_id
                    or (subsystem.org_unit_id if subsystem else None)
                    or bom.project.org_unit_id
                )
                part = cls._ensure_catalog_part(
                    bom=bom,
                    section_code=line.assembly.section.code,
                    name=line.name,
                    reference=line.line_code,
                    comments=line.comments,
                    subsystem_id=subsystem.id if subsystem else None,
                    org_unit_id=org_unit_id,
                    existing_part=line.catalog_part,
                )
                if bom_is_draft and line.catalog_part_id is None:
                    line.catalog_part = part
                    line.save(update_fields=["catalog_part", "updated_at"])

                pr = PurchaseRequest.objects.create(
                    part=part,
                    requested_by=actor,
                    quantity=qty,
                    priority=priority,
                    requested_date=requested_date,
                    status=PurchaseStatus.A_VALIDER_CHEF,
                    org_unit_id=org_unit_id,
                    subsystem=subsystem,
                    notes=item_notes or f"Generated from BOM {bom.code} ({bom.revision_label}) line {line.line_code}",
                    bom_line=line,
                )
                purchasing_workflow.submit(pr, access)
                created_prs.append(pr)
            else:
                ci = (
                    BomCostItem.objects.select_related(
                        "bom_line",
                        "bom_line__assembly",
                        "bom_line__assembly__section",
                        "bom_line__subsystem",
                        "bom_line__assembly__subsystem",
                        "catalog_part",
                    )
                    .filter(pk=src_id, bom_line__assembly__section__bom_id=bom.id)
                    .first()
                )
                if ci is None:
                    raise BomValidationError(f"BOM cost item #{src_id} does not belong to BOM #{bom.id}.")
                if ci.item_type not in PURCHASABLE_COST_ITEM_TYPES:
                    raise BomValidationError(
                        f"BOM cost item #{src_id} ('{ci.name}') is a Process ('P') and cannot be turned into a material PurchaseRequest."
                    )
                line = ci.bom_line
                subsystem = line.subsystem or line.assembly.subsystem
                org_unit_id = (
                    line.owner_org_unit_id
                    or line.assembly.owner_org_unit_id
                    or (subsystem.org_unit_id if subsystem else None)
                    or bom.project.org_unit_id
                )
                part = cls._ensure_catalog_part(
                    bom=bom,
                    section_code=line.assembly.section.code,
                    name=f"{ci.name} ({line.name})",
                    reference=ci.item_code,
                    comments=ci.comments,
                    subsystem_id=subsystem.id if subsystem else None,
                    org_unit_id=org_unit_id,
                    existing_part=ci.catalog_part,
                )
                if bom_is_draft and ci.catalog_part_id is None:
                    ci.catalog_part = part
                    ci.save(update_fields=["catalog_part", "updated_at"])

                pr = PurchaseRequest.objects.create(
                    part=part,
                    requested_by=actor,
                    quantity=qty,
                    priority=priority,
                    requested_date=requested_date,
                    status=PurchaseStatus.A_VALIDER_CHEF,
                    org_unit_id=org_unit_id,
                    subsystem=subsystem,
                    notes=item_notes or f"Generated from BOM {bom.code} ({bom.revision_label}) item {ci.item_code}",
                    bom_cost_item=ci,
                )
                purchasing_workflow.submit(pr, access)
                created_prs.append(pr)

        return created_prs
