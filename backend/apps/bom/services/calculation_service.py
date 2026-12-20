"""
Exact Decimal bottom-up calculation engine and competition ID generators for apps.bom.

All intermediate sums use full Decimal precision (never rounded mid-chain); display
rounding (2 decimals on detail tables, 6 decimals on cover page & carbon totals) is
applied strictly at serialization/export time.
"""
from __future__ import annotations

from decimal import Decimal

from django.db import transaction
from django.db.models import Max, Sum

from apps.bom.models import (
    BomAssembly,
    BomCostItem,
    BomDocument,
    BomLine,
    BomSection,
    MakeOrBuy,
)

ZERO = Decimal("0.000000")
SIX_DP = Decimal("0.000001")


def _quantize_6(val: Decimal) -> Decimal:
    return val.quantize(SIX_DP)


class BomCalculationService:
    """Deterministic bottom-up rollup engine for BOM costs and carbon footprints."""

    @staticmethod
    def generate_assembly_code(section: BomSection) -> str:
        """Generate the next 4-digit zero-padded assembly code within `section`."""
        existing_codes = set(
            BomAssembly.objects.filter(section=section).values_list("code", flat=True)
        )
        seq = len(existing_codes) + 1
        while f"{seq:04d}" in existing_codes:
            seq += 1
        return f"{seq:04d}"

    @staticmethod
    def next_line_sequence(assembly: BomAssembly) -> int:
        max_seq = (
            BomLine.objects.filter(assembly=assembly).aggregate(m=Max("sequence_number"))["m"]
            or 0
        )
        return max_seq + 1

    @staticmethod
    def generate_line_code(assembly: BomAssembly, sequence_number: int) -> str:
        """Format competition part code: `<SYS>-<ASM>-<SEQ:03d>` (e.g., `BR-0005-001`)."""
        return f"{assembly.section.code}-{assembly.code}-{sequence_number:03d}"

    @staticmethod
    def next_cost_item_sequence(bom_line: BomLine) -> int:
        max_seq = (
            BomCostItem.objects.filter(bom_line=bom_line).aggregate(m=Max("sequence_number"))["m"]
            or 0
        )
        return max_seq + 1

    @staticmethod
    def generate_cost_item_code(bom_line: BomLine, sequence_number: int) -> str:
        """Format P/M/F/T breakdown code: `<PART_ID>-<SEQ:04d>` (e.g., `EN-0032-002-0011`)."""
        prefix = bom_line.line_code or BomCalculationService.generate_line_code(
            bom_line.assembly, bom_line.sequence_number
        )
        return f"{prefix}-{sequence_number:04d}"

    @staticmethod
    def compute_cost_item_totals(item: BomCostItem) -> tuple[Decimal, Decimal]:
        ext_cost = _quantize_6(item.quantity * (item.unit_cost if item.unit_cost is not None else ZERO))
        ext_carbon = _quantize_6(
            item.quantity * (item.unit_carbon_kg if item.unit_carbon_kg is not None else ZERO)
        )
        return ext_cost, ext_carbon

    @classmethod
    def recalculate_cost_item(cls, item: BomCostItem, *, cascade_up: bool = True) -> BomCostItem:
        ext_cost, ext_carbon = cls.compute_cost_item_totals(item)
        item.extended_cost = ext_cost
        item.extended_carbon_kg = ext_carbon
        item.save(update_fields=["extended_cost", "extended_carbon_kg", "updated_at"])
        if cascade_up:
            cls.recalculate_line(item.bom_line, cascade_up=True)
        return item

    @classmethod
    def recalculate_line(cls, line: BomLine, *, cascade_up: bool = True) -> BomLine:
        """
        Recompute a single BomLine's unit and extended cost/carbon totals.

        Approved FSUK Rule for Made ('m') parts:
          - Child P/M/F/T `BomCostItem` quantities represent inputs per 1 parent unit.
          - `line.unit_cost = sum(ci.extended_cost for ci in line.cost_items)`
            (or `None` when no cost items carry a unit_cost yet).
          - `line.extended_cost = line.quantity * (line.unit_cost or 0)`.
          - Identical formula for `unit_carbon_kg` / `extended_carbon_kg`.
        """
        if line.make_or_buy == MakeOrBuy.MADE:
            items = list(line.cost_items.all())
            has_any_cost = False
            has_any_carbon = False
            unit_cost_sum = ZERO
            unit_carbon_sum = ZERO
            for ci in items:
                ext_c, ext_cb = cls.compute_cost_item_totals(ci)
                if ci.extended_cost != ext_c or ci.extended_carbon_kg != ext_cb:
                    ci.extended_cost = ext_c
                    ci.extended_carbon_kg = ext_cb
                    ci.save(update_fields=["extended_cost", "extended_carbon_kg", "updated_at"])
                if ci.unit_cost is not None:
                    has_any_cost = True
                    unit_cost_sum += ext_c
                if ci.unit_carbon_kg is not None:
                    has_any_carbon = True
                    unit_carbon_sum += ext_cb

            line.unit_cost = _quantize_6(unit_cost_sum) if has_any_cost else None
            line.unit_carbon_kg = _quantize_6(unit_carbon_sum) if has_any_carbon else None

        line.extended_cost = _quantize_6(
            line.quantity * (line.unit_cost if line.unit_cost is not None else ZERO)
        )
        line.extended_carbon_kg = _quantize_6(
            line.quantity * (line.unit_carbon_kg if line.unit_carbon_kg is not None else ZERO)
        )
        line.save(
            update_fields=[
                "unit_cost",
                "unit_carbon_kg",
                "extended_cost",
                "extended_carbon_kg",
                "updated_at",
            ]
        )
        if cascade_up:
            cls.recalculate_assembly(line.assembly, cascade_up=True)
        return line

    @classmethod
    def recalculate_assembly(cls, assembly: BomAssembly, *, cascade_up: bool = True) -> BomAssembly:
        agg = BomLine.objects.filter(assembly=assembly).aggregate(
            total_cost=Sum("extended_cost"),
            total_carbon=Sum("extended_carbon_kg"),
        )
        assembly.total_cost = _quantize_6(agg["total_cost"] or ZERO)
        assembly.total_carbon_kg = _quantize_6(agg["total_carbon"] or ZERO)
        assembly.save(update_fields=["total_cost", "total_carbon_kg", "updated_at"])
        if cascade_up:
            cls.recalculate_section(assembly.section, cascade_up=True)
        return assembly

    @classmethod
    def recalculate_section(cls, section: BomSection, *, cascade_up: bool = True) -> BomSection:
        agg = BomAssembly.objects.filter(section=section).aggregate(
            total_cost=Sum("total_cost"),
            total_carbon=Sum("total_carbon_kg"),
        )
        section.total_cost = _quantize_6(agg["total_cost"] or ZERO)
        section.total_carbon_kg = _quantize_6(agg["total_carbon"] or ZERO)
        section.save(update_fields=["total_cost", "total_carbon_kg", "updated_at"])
        if cascade_up:
            cls.recalculate_document(section.bom)
        return section

    @classmethod
    def recalculate_document(cls, bom: BomDocument) -> BomDocument:
        agg = BomSection.objects.filter(bom=bom).aggregate(
            total_cost=Sum("total_cost"),
            total_carbon=Sum("total_carbon_kg"),
        )
        bom.total_cost = _quantize_6(agg["total_cost"] or ZERO)
        bom.total_carbon_kg = _quantize_6(agg["total_carbon"] or ZERO)
        bom.save(update_fields=["total_cost", "total_carbon_kg", "updated_at"])
        return bom

    @classmethod
    @transaction.atomic
    def recalculate_full_bom(cls, bom: BomDocument) -> BomDocument:
        """
        Recompute every cost item, line, assembly, section, and grand total on `bom`
        in a single atomic bottom-up pass (used after deep-clone or PDF import).
        """
        sections = list(
            BomSection.objects.filter(bom=bom).prefetch_related("assemblies__lines__cost_items")
        )
        bom_cost = ZERO
        bom_carbon = ZERO

        items_to_update: list[BomCostItem] = []
        lines_to_update: list[BomLine] = []
        assemblies_to_update: list[BomAssembly] = []
        sections_to_update: list[BomSection] = []

        for sec in sections:
            sec_cost = ZERO
            sec_carbon = ZERO
            for asm in sec.assemblies.all():
                asm_cost = ZERO
                asm_carbon = ZERO
                for line in asm.lines.all():
                    if line.make_or_buy == MakeOrBuy.MADE:
                        has_c = False
                        has_cb = False
                        u_cost = ZERO
                        u_carbon = ZERO
                        for ci in line.cost_items.all():
                            ec, ecb = cls.compute_cost_item_totals(ci)
                            if ci.extended_cost != ec or ci.extended_carbon_kg != ecb:
                                ci.extended_cost = ec
                                ci.extended_carbon_kg = ecb
                                items_to_update.append(ci)
                            if ci.unit_cost is not None:
                                has_c = True
                                u_cost += ec
                            if ci.unit_carbon_kg is not None:
                                has_cb = True
                                u_carbon += ecb
                        line.unit_cost = _quantize_6(u_cost) if has_c else None
                        line.unit_carbon_kg = _quantize_6(u_carbon) if has_cb else None

                    line.extended_cost = _quantize_6(
                        line.quantity * (line.unit_cost if line.unit_cost is not None else ZERO)
                    )
                    line.extended_carbon_kg = _quantize_6(
                        line.quantity
                        * (line.unit_carbon_kg if line.unit_carbon_kg is not None else ZERO)
                    )
                    lines_to_update.append(line)
                    asm_cost += line.extended_cost
                    asm_carbon += line.extended_carbon_kg

                asm.total_cost = _quantize_6(asm_cost)
                asm.total_carbon_kg = _quantize_6(asm_carbon)
                assemblies_to_update.append(asm)
                sec_cost += asm.total_cost
                sec_carbon += asm.total_carbon_kg

            sec.total_cost = _quantize_6(sec_cost)
            sec.total_carbon_kg = _quantize_6(sec_carbon)
            sections_to_update.append(sec)
            bom_cost += sec.total_cost
            bom_carbon += sec.total_carbon_kg

        if items_to_update:
            BomCostItem.objects.bulk_update(items_to_update, ["extended_cost", "extended_carbon_kg"])
        if lines_to_update:
            BomLine.objects.bulk_update(
                lines_to_update,
                ["unit_cost", "unit_carbon_kg", "extended_cost", "extended_carbon_kg"],
            )
        if assemblies_to_update:
            BomAssembly.objects.bulk_update(assemblies_to_update, ["total_cost", "total_carbon_kg"])
        if sections_to_update:
            BomSection.objects.bulk_update(sections_to_update, ["total_cost", "total_carbon_kg"])

        bom.total_cost = _quantize_6(bom_cost)
        bom.total_carbon_kg = _quantize_6(bom_carbon)
        bom.save(update_fields=["total_cost", "total_carbon_kg", "updated_at"])
        return bom
