"""
Core CRUD, deep-cloning, validation, and completeness-audit service for apps.bom.
"""
from __future__ import annotations

import io
import re
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.db import transaction
from django.db.models import Max
from django.utils.text import slugify
from PIL import Image, UnidentifiedImageError

from apps.bom.models import (
    BomApprovalLog,
    BomAssembly,
    BomCostItem,
    BomCurrency,
    BomDocument,
    BomExportRenderer,
    BomLine,
    BomRateCatalogItem,
    BomSection,
    BomStatus,
    BomTemplate,
    BomUnit,
    CostItemType,
    MakeOrBuy,
)
from apps.bom.services.calculation_service import BomCalculationService
from apps.bom.services.exceptions import BomValidationError
from apps.members.models import OrgUnit, OrgUnitType
from apps.projects.models import Project
from apps.subsystems.models import Subsystem

HEX_COLOR_RE = re.compile(r"^#[0-9A-Fa-f]{6}$")
VALID_COVER_BACKDROP_MODES = {"readable_card", "transparent"}
ALLOWED_BOM_IMAGE_FORMATS = {"JPEG", "PNG", "WEBP"}


def _validate_uploaded_image(uploaded_file, field_label: str) -> None:
    """Validate uploaded cover/logo images via Pillow (SEC-07): JPEG/PNG/WEBP <= 5 MB."""
    if uploaded_file is None:
        return
    max_bytes = getattr(settings, "BUDGET_ITEM_PHOTO_MAX_BYTES", 5 * 1024 * 1024)
    size = getattr(uploaded_file, "size", None)
    if size is not None and size > max_bytes:
        raise BomValidationError(
            f"{field_label} exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB."
        )
    pos = uploaded_file.tell() if hasattr(uploaded_file, "tell") else None
    try:
        raw = uploaded_file.read()
        if len(raw) > max_bytes:
            raise BomValidationError(
                f"{field_label} exceeds maximum allowed size of {max_bytes // (1024 * 1024)} MB."
            )
        with Image.open(io.BytesIO(raw)) as img:
            fmt = (img.format or "").upper()
            img.verify()
        if fmt not in ALLOWED_BOM_IMAGE_FORMATS:
            raise BomValidationError(
                f"{field_label} must be a valid JPEG, PNG, or WEBP image."
            )
    except BomValidationError:
        raise
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise BomValidationError(
            f"{field_label} is not a valid image file."
        ) from exc
    finally:
        if hasattr(uploaded_file, "seek"):
            uploaded_file.seek(pos or 0)


class BomService:
    """Transactional business-logic service for BOM documents and their 4-level tree."""

    @staticmethod
    def assert_draft(bom: BomDocument) -> None:
        live_status = (
            BomDocument.objects.select_for_update()
            .values_list("status", flat=True)
            .get(pk=bom.pk)
        )
        bom.status = live_status
        if live_status != BomStatus.DRAFT:
            raise BomValidationError(
                f"BOM '{bom.title}' ({bom.revision_label}) is '{live_status}' and cannot be modified. "
                "Create a new revision or return it to draft first."
            )

    @staticmethod
    def _validate_metadata(metadata: dict[str, Any] | None) -> dict[str, Any]:
        if metadata is None:
            return {}
        if not isinstance(metadata, dict):
            raise BomValidationError("metadata must be a JSON object.")
        cleaned = dict(metadata)
        mode = cleaned.get("cover_backdrop_mode")
        if mode is not None and mode not in VALID_COVER_BACKDROP_MODES:
            raise BomValidationError(
                f"cover_backdrop_mode must be one of {sorted(VALID_COVER_BACKDROP_MODES)}."
            )
        return cleaned

    @staticmethod
    def _default_metadata_for_template(template: BomTemplate, metadata: dict[str, Any]) -> dict[str, Any]:
        merged = dict(metadata)
        if template.export_renderer == BomExportRenderer.FS_COST_PDF:
            if not merged.get("team_name"):
                root = OrgUnit.objects.filter(type=OrgUnitType.ROOT, is_active=True).first()
                merged["team_name"] = root.name if root else "Enp Racing Team"
            merged.setdefault("university", "National polytechnic school of Algiers")
            merged.setdefault("cover_backdrop_mode", "readable_card")
        else:
            merged.setdefault("cover_backdrop_mode", "readable_card")
        return merged

    @staticmethod
    def _validate_color_hex(color_hex: str) -> str:
        if not HEX_COLOR_RE.match(color_hex or ""):
            raise BomValidationError("color_hex must be a valid 6-digit hex color (e.g. '#7FA6D6').")
        return color_hex.upper()

    @staticmethod
    def _validate_org_unit_for_project(project: Project, org_unit: OrgUnit | None) -> None:
        if org_unit is None:
            return
        if not org_unit.is_active:
            raise BomValidationError(f"OrgUnit '{org_unit.name}' is inactive.")
        proj_team = project.org_unit.owning_technical_team() if project.org_unit_id else None
        unit_team = org_unit.owning_technical_team()
        if proj_team is not None and unit_team is not None and proj_team.id != unit_team.id:
            raise BomValidationError(
                f"OrgUnit '{org_unit.name}' belongs to '{unit_team.name}', not project team '{proj_team.name}'."
            )

    @staticmethod
    def _validate_subsystem_for_project(project: Project, subsystem: Subsystem | None) -> None:
        if subsystem is None:
            return
        if subsystem.project_id != project.id:
            raise BomValidationError(
                f"Subsystem '{subsystem.name}' belongs to a different project and cannot be linked to '{project.name}'."
            )

    @classmethod
    @transaction.atomic
    def clone_tree(
        cls,
        source_bom: BomDocument,
        target_bom: BomDocument,
        actor=None,
    ) -> BomDocument:
        """
        Deep-clone every BomSection -> BomAssembly -> BomLine -> BomCostItem from
        `source_bom` into `target_bom` (which should have no sections yet) and
        recompute all totals cleanly.
        """
        same_project = source_bom.project_id == target_bom.project_id
        source_sections = (
            BomSection.objects.filter(bom=source_bom)
            .prefetch_related("assemblies__lines__cost_items")
            .order_by("sort_order", "id")
        )

        for src_sec in source_sections:
            new_sec = BomSection.objects.create(
                bom=target_bom,
                code=src_sec.code,
                name=src_sec.name,
                color_hex=src_sec.color_hex,
                sort_order=src_sec.sort_order,
            )
            for src_asm in src_sec.assemblies.all():
                new_asm = BomAssembly.objects.create(
                    section=new_sec,
                    code=src_asm.code,
                    name=src_asm.name,
                    sort_order=src_asm.sort_order,
                    owner_org_unit_id=src_asm.owner_org_unit_id if same_project else None,
                    subsystem_id=src_asm.subsystem_id if same_project else None,
                )
                for src_line in src_asm.lines.all():
                    new_line = BomLine.objects.create(
                        assembly=new_asm,
                        line_code=src_line.line_code,
                        sequence_number=src_line.sequence_number,
                        name=src_line.name,
                        make_or_buy=src_line.make_or_buy,
                        comments=src_line.comments,
                        quantity=src_line.quantity,
                        unit=src_line.unit,
                        unit_cost=src_line.unit_cost,
                        cost_comments=src_line.cost_comments,
                        unit_carbon_kg=src_line.unit_carbon_kg,
                        carbon_comments=src_line.carbon_comments,
                        catalog_part_id=src_line.catalog_part_id,
                        owner_org_unit_id=src_line.owner_org_unit_id if same_project else None,
                        subsystem_id=src_line.subsystem_id if same_project else None,
                        needs_review=src_line.needs_review,
                        review_note=src_line.review_note,
                        created_by=actor or src_line.created_by,
                        updated_by=actor or src_line.updated_by,
                    )
                    cost_item_objs = [
                        BomCostItem(
                            bom_line=new_line,
                            item_code=ci.item_code,
                            sequence_number=ci.sequence_number,
                            item_type=ci.item_type,
                            name=ci.name,
                            comments=ci.comments,
                            quantity=ci.quantity,
                            unit=ci.unit,
                            unit_cost=ci.unit_cost,
                            cost_comments=ci.cost_comments,
                            unit_carbon_kg=ci.unit_carbon_kg,
                            carbon_comments=ci.carbon_comments,
                            rate_catalog_item_id=ci.rate_catalog_item_id,
                            catalog_part_id=ci.catalog_part_id,
                            needs_review=ci.needs_review,
                            review_note=ci.review_note,
                        )
                        for ci in src_line.cost_items.all()
                    ]
                    if cost_item_objs:
                        BomCostItem.objects.bulk_create(cost_item_objs)

        return BomCalculationService.recalculate_full_bom(target_bom)

    @classmethod
    @transaction.atomic
    def create_bom(
        cls,
        *,
        project: Project,
        template: BomTemplate,
        title: str,
        created_by,
        code: str | None = None,
        currency: str | None = None,
        metadata: dict[str, Any] | None = None,
        clone_from_bom: BomDocument | None = None,
        populate_default_sections: bool = True,
    ) -> BomDocument:
        if not template.is_active:
            raise BomValidationError(f"BOM template '{template.code}' is inactive.")
        cleaned_title = (title or "").strip()
        if not cleaned_title:
            raise BomValidationError("BOM title is required.")

        resolved_code = slugify(code or "")[:100] if code else slugify(cleaned_title)[:90]
        if not resolved_code:
            resolved_code = f"bom-{project.id}"

        if BomDocument.objects.filter(
            project=project, code=resolved_code, revision_number=1
        ).exists():
            raise BomValidationError(
                f"A BOM with code '{resolved_code}' (r1) already exists on project '{project.name}'."
            )

        resolved_currency = currency or template.default_currency
        if resolved_currency not in BomCurrency.values:
            raise BomValidationError(f"Unsupported currency '{resolved_currency}'.")

        base_meta = dict(clone_from_bom.metadata) if clone_from_bom else {}
        base_meta.update(cls._validate_metadata(metadata))
        final_meta = cls._default_metadata_for_template(template, base_meta)

        bom = BomDocument.objects.create(
            project=project,
            template=template,
            code=resolved_code,
            title=cleaned_title,
            revision_number=1,
            status=BomStatus.DRAFT,
            currency=resolved_currency,
            metadata=final_meta,
            created_by=created_by,
        )

        if clone_from_bom is not None:
            cls.clone_tree(clone_from_bom, bom, actor=created_by)
        elif populate_default_sections and template.default_sections_json:
            sections = [
                BomSection(
                    bom=bom,
                    code=sec["code"],
                    name=sec["name"],
                    color_hex=sec.get("color_hex", "#7FA6D6"),
                    sort_order=sec.get("sort_order", idx + 1),
                )
                for idx, sec in enumerate(template.default_sections_json)
            ]
            BomSection.objects.bulk_create(sections)

        BomApprovalLog.objects.create(
            bom=bom,
            from_status=None,
            to_status=BomStatus.DRAFT,
            actor=created_by,
            comment=(
                f"Created from template '{template.code}'"
                + (
                    f" (cloned from BOM #{clone_from_bom.id} {clone_from_bom.revision_label})"
                    if clone_from_bom
                    else ""
                )
            ),
        )
        return bom

    @classmethod
    @transaction.atomic
    def update_bom_header(cls, bom: BomDocument, **fields) -> BomDocument:
        cls.assert_draft(bom)
        update_fields: list[str] = []

        if "title" in fields and fields["title"] is not None:
            cleaned = fields["title"].strip()
            if not cleaned:
                raise BomValidationError("BOM title cannot be empty.")
            bom.title = cleaned
            update_fields.append("title")

        if "currency" in fields and fields["currency"] is not None:
            if fields["currency"] not in BomCurrency.values:
                raise BomValidationError(f"Unsupported currency '{fields['currency']}'.")
            bom.currency = fields["currency"]
            update_fields.append("currency")

        if "metadata" in fields and fields["metadata"] is not None:
            validated_meta = cls._validate_metadata(fields["metadata"])
            merged = dict(bom.metadata or {})
            merged.update(validated_meta)
            bom.metadata = merged
            update_fields.append("metadata")

        if "cover_image" in fields:
            _validate_uploaded_image(fields["cover_image"], "cover_image")
            bom.cover_image = fields["cover_image"]
            update_fields.append("cover_image")

        if "competition_logo" in fields:
            _validate_uploaded_image(fields["competition_logo"], "competition_logo")
            bom.competition_logo = fields["competition_logo"]
            update_fields.append("competition_logo")

        if update_fields:
            update_fields.append("updated_at")
            bom.save(update_fields=update_fields)
        return bom

    @classmethod
    @transaction.atomic
    def delete_bom(cls, bom: BomDocument) -> None:
        cls.assert_draft(bom)
        bom.delete()

    # ── Sections (Level 1) ────────────────────────────────────────────────────

    @classmethod
    @transaction.atomic
    def create_section(
        cls,
        *,
        bom: BomDocument,
        code: str,
        name: str,
        color_hex: str = "#7FA6D6",
        sort_order: int | None = None,
    ) -> BomSection:
        cls.assert_draft(bom)
        cleaned_code = (code or "").strip().upper()
        cleaned_name = (name or "").strip()
        if not cleaned_code or not cleaned_name:
            raise BomValidationError("Section code and name are required.")
        if BomSection.objects.filter(bom=bom, code=cleaned_code).exists():
            raise BomValidationError(f"Section code '{cleaned_code}' already exists in this BOM.")
        color = cls._validate_color_hex(color_hex)
        if sort_order is None:
            max_order = BomSection.objects.filter(bom=bom).aggregate(m=Max("sort_order"))["m"] or 0
            sort_order = max_order + 1
        return BomSection.objects.create(
            bom=bom,
            code=cleaned_code,
            name=cleaned_name,
            color_hex=color,
            sort_order=sort_order,
        )

    @classmethod
    @transaction.atomic
    def update_section(cls, section: BomSection, **fields) -> BomSection:
        cls.assert_draft(section.bom)
        update_fields: list[str] = []
        if "code" in fields and fields["code"] is not None:
            new_code = fields["code"].strip().upper()
            if not new_code:
                raise BomValidationError("Section code cannot be empty.")
            if (
                new_code != section.code
                and BomSection.objects.filter(bom=section.bom, code=new_code).exists()
            ):
                raise BomValidationError(f"Section code '{new_code}' already exists in this BOM.")
            section.code = new_code
            update_fields.append("code")
        if "name" in fields and fields["name"] is not None:
            cleaned = fields["name"].strip()
            if not cleaned:
                raise BomValidationError("Section name cannot be empty.")
            section.name = cleaned
            update_fields.append("name")
        if "color_hex" in fields and fields["color_hex"] is not None:
            section.color_hex = cls._validate_color_hex(fields["color_hex"])
            update_fields.append("color_hex")
        if "sort_order" in fields and fields["sort_order"] is not None:
            section.sort_order = fields["sort_order"]
            update_fields.append("sort_order")
        if update_fields:
            update_fields.append("updated_at")
            section.save(update_fields=update_fields)
        return section

    @classmethod
    @transaction.atomic
    def delete_section(cls, section: BomSection) -> None:
        bom = section.bom
        cls.assert_draft(bom)
        section.delete()
        BomCalculationService.recalculate_document(bom)

    # ── Assemblies (Level 2) ──────────────────────────────────────────────────

    @classmethod
    @transaction.atomic
    def create_assembly(
        cls,
        *,
        section: BomSection,
        name: str,
        code: str | None = None,
        sort_order: int | None = None,
        owner_org_unit: OrgUnit | None = None,
        subsystem: Subsystem | None = None,
    ) -> BomAssembly:
        bom = section.bom
        cls.assert_draft(bom)
        cleaned_name = (name or "").strip()
        if not cleaned_name:
            raise BomValidationError("Assembly name is required.")
        cls._validate_org_unit_for_project(bom.project, owner_org_unit)
        cls._validate_subsystem_for_project(bom.project, subsystem)
        if owner_org_unit is None and subsystem is not None:
            owner_org_unit = subsystem.org_unit

        resolved_code = (code or "").strip() or BomCalculationService.generate_assembly_code(section)
        if BomAssembly.objects.filter(section=section, code=resolved_code).exists():
            raise BomValidationError(
                f"Assembly code '{resolved_code}' already exists in section '{section.code}'."
            )
        if sort_order is None:
            max_order = (
                BomAssembly.objects.filter(section=section).aggregate(m=Max("sort_order"))["m"] or 0
            )
            sort_order = max_order + 1

        return BomAssembly.objects.create(
            section=section,
            code=resolved_code,
            name=cleaned_name,
            sort_order=sort_order,
            owner_org_unit=owner_org_unit,
            subsystem=subsystem,
        )

    @classmethod
    @transaction.atomic
    def update_assembly(cls, assembly: BomAssembly, **fields) -> BomAssembly:
        bom = assembly.section.bom
        cls.assert_draft(bom)
        update_fields: list[str] = []

        if "code" in fields and fields["code"] is not None:
            new_code = fields["code"].strip()
            if not new_code:
                raise BomValidationError("Assembly code cannot be empty.")
            if (
                new_code != assembly.code
                and BomAssembly.objects.filter(section=assembly.section, code=new_code).exists()
            ):
                raise BomValidationError(
                    f"Assembly code '{new_code}' already exists in section '{assembly.section.code}'."
                )
            assembly.code = new_code
            update_fields.append("code")
        if "name" in fields and fields["name"] is not None:
            cleaned = fields["name"].strip()
            if not cleaned:
                raise BomValidationError("Assembly name cannot be empty.")
            assembly.name = cleaned
            update_fields.append("name")
        if "sort_order" in fields and fields["sort_order"] is not None:
            assembly.sort_order = fields["sort_order"]
            update_fields.append("sort_order")
        if "owner_org_unit" in fields:
            cls._validate_org_unit_for_project(bom.project, fields["owner_org_unit"])
            assembly.owner_org_unit = fields["owner_org_unit"]
            update_fields.append("owner_org_unit")
        if "subsystem" in fields:
            cls._validate_subsystem_for_project(bom.project, fields["subsystem"])
            assembly.subsystem = fields["subsystem"]
            update_fields.append("subsystem")

        if update_fields:
            update_fields.append("updated_at")
            assembly.save(update_fields=update_fields)
        return assembly

    @classmethod
    @transaction.atomic
    def delete_assembly(cls, assembly: BomAssembly) -> None:
        section = assembly.section
        cls.assert_draft(section.bom)
        assembly.delete()
        BomCalculationService.recalculate_section(section, cascade_up=True)

    # ── Lines (Level 3 — Parts) ───────────────────────────────────────────────

    @classmethod
    def _validate_line_payload(
        cls,
        *,
        bom: BomDocument,
        make_or_buy: str,
        quantity: Decimal,
        unit: str,
        unit_cost: Decimal | None,
        unit_carbon_kg: Decimal | None,
        owner_org_unit: OrgUnit | None,
        subsystem: Subsystem | None,
    ) -> None:
        if make_or_buy not in MakeOrBuy.values:
            raise BomValidationError("make_or_buy must be 'b' (Bought) or 'm' (Made).")
        if quantity is None or quantity <= 0:
            raise BomValidationError("quantity must be strictly greater than 0.")
        if unit not in BomUnit.values:
            raise BomValidationError(f"Unsupported unit '{unit}'.")
        if unit_cost is not None and unit_cost < 0:
            raise BomValidationError("unit_cost cannot be negative.")
        if unit_carbon_kg is not None and unit_carbon_kg < 0:
            raise BomValidationError("unit_carbon_kg cannot be negative.")
        if make_or_buy == MakeOrBuy.MADE and (unit_cost is not None or unit_carbon_kg is not None):
            raise BomValidationError(
                "Made ('m') parts derive unit_cost and unit_carbon_kg automatically from their "
                "P/M/F/T cost items and cannot accept manual unit_cost or unit_carbon_kg."
            )
        cls._validate_org_unit_for_project(bom.project, owner_org_unit)
        cls._validate_subsystem_for_project(bom.project, subsystem)

    @classmethod
    @transaction.atomic
    def create_line(
        cls,
        *,
        assembly: BomAssembly,
        name: str,
        actor=None,
        make_or_buy: str = MakeOrBuy.BOUGHT,
        quantity: Decimal = Decimal("1.0000"),
        unit: str = BomUnit.PCS,
        unit_cost: Decimal | None = None,
        cost_comments: str = "",
        unit_carbon_kg: Decimal | None = None,
        carbon_comments: str = "",
        comments: str = "",
        line_code: str | None = None,
        sequence_number: int | None = None,
        catalog_part=None,
        owner_org_unit: OrgUnit | None = None,
        subsystem: Subsystem | None = None,
        needs_review: bool = False,
        review_note: str = "",
        cascade_up: bool = True,
    ) -> BomLine:
        bom = assembly.section.bom
        cls.assert_draft(bom)
        cleaned_name = (name or "").strip()
        if not cleaned_name:
            raise BomValidationError("Part name is required.")
        cls._validate_line_payload(
            bom=bom,
            make_or_buy=make_or_buy,
            quantity=quantity,
            unit=unit,
            unit_cost=unit_cost,
            unit_carbon_kg=unit_carbon_kg,
            owner_org_unit=owner_org_unit,
            subsystem=subsystem,
        )
        seq = sequence_number or BomCalculationService.next_line_sequence(assembly)
        resolved_code = (line_code or "").strip() or BomCalculationService.generate_line_code(
            assembly, seq
        )
        line = BomLine.objects.create(
            assembly=assembly,
            line_code=resolved_code,
            sequence_number=seq,
            name=cleaned_name,
            make_or_buy=make_or_buy,
            comments=comments or "",
            quantity=quantity,
            unit=unit,
            unit_cost=unit_cost,
            cost_comments=cost_comments or "",
            unit_carbon_kg=unit_carbon_kg,
            carbon_comments=carbon_comments or "",
            catalog_part=catalog_part,
            owner_org_unit=owner_org_unit,
            subsystem=subsystem,
            needs_review=needs_review,
            review_note=review_note or "",
            created_by=actor,
            updated_by=actor,
        )
        return BomCalculationService.recalculate_line(line, cascade_up=cascade_up)

    @classmethod
    @transaction.atomic
    def bulk_create_lines(
        cls,
        *,
        assembly: BomAssembly,
        items: list[dict[str, Any]],
        actor=None,
    ) -> list[BomLine]:
        bom = assembly.section.bom
        cls.assert_draft(bom)
        if not items:
            raise BomValidationError("At least one line item is required.")
        created: list[BomLine] = []
        for payload in items:
            line = cls.create_line(
                assembly=assembly,
                actor=actor,
                cascade_up=False,
                **payload,
            )
            created.append(line)
        BomCalculationService.recalculate_assembly(assembly, cascade_up=True)
        return created

    @classmethod
    @transaction.atomic
    def update_line(cls, line: BomLine, actor=None, **fields) -> BomLine:
        bom = line.assembly.section.bom
        cls.assert_draft(bom)

        new_mb = fields.get("make_or_buy", line.make_or_buy)
        if new_mb != line.make_or_buy:
            if new_mb == MakeOrBuy.BOUGHT and line.cost_items.exists():
                raise BomValidationError(
                    "Remove all P/M/F/T cost items before switching a Made ('m') part to Bought ('b')."
                )
            if new_mb == MakeOrBuy.MADE:
                # Clear manual cost/carbon when switching to Made unless caller illegally supplied them
                if fields.get("unit_cost") is not None or fields.get("unit_carbon_kg") is not None:
                    raise BomValidationError(
                        "Made ('m') parts derive unit_cost and unit_carbon_kg from their P/M/F/T cost items."
                    )
                line.unit_cost = None
                line.unit_carbon_kg = None

        if new_mb == MakeOrBuy.MADE and (
            ("unit_cost" in fields and fields["unit_cost"] is not None)
            or ("unit_carbon_kg" in fields and fields["unit_carbon_kg"] is not None)
        ):
            raise BomValidationError(
                "Made ('m') parts derive unit_cost and unit_carbon_kg automatically from their P/M/F/T cost items."
            )

        new_qty = fields.get("quantity", line.quantity)
        new_unit = fields.get("unit", line.unit)
        new_unit_cost = (
            fields.get("unit_cost", line.unit_cost) if new_mb == MakeOrBuy.BOUGHT else None
        )
        new_unit_carbon = (
            fields.get("unit_carbon_kg", line.unit_carbon_kg) if new_mb == MakeOrBuy.BOUGHT else None
        )
        new_org = fields.get("owner_org_unit", line.owner_org_unit)
        new_sub = fields.get("subsystem", line.subsystem)

        cls._validate_line_payload(
            bom=bom,
            make_or_buy=new_mb,
            quantity=new_qty,
            unit=new_unit,
            unit_cost=new_unit_cost,
            unit_carbon_kg=new_unit_carbon,
            owner_org_unit=new_org,
            subsystem=new_sub,
        )

        simple_fields = [
            "line_code",
            "sequence_number",
            "name",
            "make_or_buy",
            "comments",
            "quantity",
            "unit",
            "cost_comments",
            "carbon_comments",
            "catalog_part",
            "owner_org_unit",
            "subsystem",
            "needs_review",
            "review_note",
        ]
        for fname in simple_fields:
            if fname in fields:
                val = fields[fname]
                if fname == "name":
                    val = (val or "").strip()
                    if not val:
                        raise BomValidationError("Part name cannot be empty.")
                setattr(line, fname, val)

        if new_mb == MakeOrBuy.BOUGHT:
            if "unit_cost" in fields:
                line.unit_cost = fields["unit_cost"]
            if "unit_carbon_kg" in fields:
                line.unit_carbon_kg = fields["unit_carbon_kg"]

        if actor is not None:
            line.updated_by = actor
        line.save()
        return BomCalculationService.recalculate_line(line, cascade_up=True)

    @classmethod
    @transaction.atomic
    def delete_line(cls, line: BomLine) -> None:
        assembly = line.assembly
        cls.assert_draft(assembly.section.bom)
        line.delete()
        BomCalculationService.recalculate_assembly(assembly, cascade_up=True)

    # ── Cost Items (Level 4 — P/M/F/T) ────────────────────────────────────────

    @classmethod
    @transaction.atomic
    def create_cost_item(
        cls,
        *,
        bom_line: BomLine,
        item_type: str | None = None,
        name: str | None = None,
        quantity: Decimal = Decimal("1.0000"),
        unit: str | None = None,
        unit_cost: Decimal | None = None,
        cost_comments: str | None = None,
        unit_carbon_kg: Decimal | None = None,
        carbon_comments: str | None = None,
        comments: str = "",
        item_code: str | None = None,
        sequence_number: int | None = None,
        rate_catalog_item: BomRateCatalogItem | None = None,
        catalog_part=None,
        needs_review: bool = False,
        review_note: str = "",
    ) -> BomCostItem:
        bom = bom_line.assembly.section.bom
        cls.assert_draft(bom)
        if not bom.template.enable_pmft_breakdown:
            raise BomValidationError(
                f"Template '{bom.template.code}' does not enable P/M/F/T breakdown items."
            )
        if bom_line.make_or_buy != MakeOrBuy.MADE:
            raise BomValidationError(
                "P/M/F/T cost items can only be added under Made ('m') parts, not Bought ('b') parts."
            )

        # Auto-fill snapshot defaults from rate_catalog_item when omitted
        if rate_catalog_item is not None:
            if (
                rate_catalog_item.project_id is not None
                and rate_catalog_item.project_id != bom.project_id
            ):
                raise BomValidationError(
                    "Selected rate catalog item belongs to a different project."
                )
            item_type = item_type or rate_catalog_item.item_type
            name = name or rate_catalog_item.name
            unit = unit or rate_catalog_item.default_unit
            if unit_cost is None:
                unit_cost = rate_catalog_item.default_unit_cost
            if unit_carbon_kg is None:
                unit_carbon_kg = rate_catalog_item.default_unit_carbon_kg
            if cost_comments is None:
                cost_comments = rate_catalog_item.default_cost_comment
            if carbon_comments is None:
                carbon_comments = rate_catalog_item.default_carbon_comment

        resolved_unit = unit or BomUnit.PCS
        cleaned_name = (name or "").strip()
        if item_type not in CostItemType.values:
            raise BomValidationError("item_type must be one of P, M, F, T.")
        if not cleaned_name:
            raise BomValidationError("Cost item name is required.")
        if quantity is None or quantity <= 0:
            raise BomValidationError("quantity must be strictly greater than 0.")
        if resolved_unit not in BomUnit.values:
            raise BomValidationError(f"Unsupported unit '{resolved_unit}'.")
        if unit_cost is not None and unit_cost < 0:
            raise BomValidationError("unit_cost cannot be negative.")
        if unit_carbon_kg is not None and unit_carbon_kg < 0:
            raise BomValidationError("unit_carbon_kg cannot be negative.")

        seq = sequence_number or BomCalculationService.next_cost_item_sequence(bom_line)
        resolved_code = (item_code or "").strip() or BomCalculationService.generate_cost_item_code(
            bom_line, seq
        )

        item = BomCostItem.objects.create(
            bom_line=bom_line,
            item_code=resolved_code,
            sequence_number=seq,
            item_type=item_type,
            name=cleaned_name,
            comments=comments or "",
            quantity=quantity,
            unit=resolved_unit,
            unit_cost=unit_cost,
            cost_comments=cost_comments or "",
            unit_carbon_kg=unit_carbon_kg,
            carbon_comments=carbon_comments or "",
            rate_catalog_item=rate_catalog_item,
            catalog_part=catalog_part,
            needs_review=needs_review,
            review_note=review_note or "",
        )
        return BomCalculationService.recalculate_cost_item(item, cascade_up=True)

    @classmethod
    @transaction.atomic
    def update_cost_item(cls, item: BomCostItem, **fields) -> BomCostItem:
        bom = item.bom_line.assembly.section.bom
        cls.assert_draft(bom)

        if "item_type" in fields and fields["item_type"] not in CostItemType.values:
            raise BomValidationError("item_type must be one of P, M, F, T.")
        if "quantity" in fields and (fields["quantity"] is None or fields["quantity"] <= 0):
            raise BomValidationError("quantity must be strictly greater than 0.")
        if "unit" in fields and fields["unit"] not in BomUnit.values:
            raise BomValidationError(f"Unsupported unit '{fields['unit']}'.")
        if "unit_cost" in fields and fields["unit_cost"] is not None and fields["unit_cost"] < 0:
            raise BomValidationError("unit_cost cannot be negative.")
        if (
            "unit_carbon_kg" in fields
            and fields["unit_carbon_kg"] is not None
            and fields["unit_carbon_kg"] < 0
        ):
            raise BomValidationError("unit_carbon_kg cannot be negative.")
        if "rate_catalog_item" in fields and fields["rate_catalog_item"] is not None:
            rci = fields["rate_catalog_item"]
            if rci.project_id is not None and rci.project_id != bom.project_id:
                raise BomValidationError("Selected rate catalog item belongs to a different project.")

        for fname in (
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
            "rate_catalog_item",
            "catalog_part",
            "needs_review",
            "review_note",
        ):
            if fname in fields:
                val = fields[fname]
                if fname == "name":
                    val = (val or "").strip()
                    if not val:
                        raise BomValidationError("Cost item name cannot be empty.")
                setattr(item, fname, val)

        item.save()
        return BomCalculationService.recalculate_cost_item(item, cascade_up=True)

    @classmethod
    @transaction.atomic
    def delete_cost_item(cls, item: BomCostItem) -> None:
        line = item.bom_line
        cls.assert_draft(line.assembly.section.bom)
        item.delete()
        BomCalculationService.recalculate_line(line, cascade_up=True)

    # ── Completeness Audit ────────────────────────────────────────────────────

    @classmethod
    def check_completeness(cls, bom: BomDocument) -> dict[str, Any]:
        """
        Inspect every line, P/M/F/T item, and cover metadata field to highlight
        missing prices, empty Made parts, and flagged rows before submission/export.
        """
        sections = (
            BomSection.objects.filter(bom=bom)
            .prefetch_related("assemblies__lines__cost_items")
            .order_by("sort_order", "id")
        )
        total_lines = 0
        bought_lines = 0
        made_lines = 0
        priced_lines = 0
        unpriced_bought_line_ids: list[int] = []
        empty_made_line_ids: list[int] = []
        unpriced_made_line_ids: list[int] = []
        unpriced_cost_item_ids: list[int] = []
        flagged_review_line_ids: list[int] = []
        flagged_review_cost_item_ids: list[int] = []

        for sec in sections:
            for asm in sec.assemblies.all():
                for line in asm.lines.all():
                    total_lines += 1
                    if line.needs_review:
                        flagged_review_line_ids.append(line.id)
                    if line.make_or_buy == MakeOrBuy.BOUGHT:
                        bought_lines += 1
                        if line.unit_cost is None:
                            unpriced_bought_line_ids.append(line.id)
                        else:
                            priced_lines += 1
                    else:
                        made_lines += 1
                        items = list(line.cost_items.all())
                        if not items:
                            empty_made_line_ids.append(line.id)
                        else:
                            missing_ci = [ci.id for ci in items if ci.unit_cost is None]
                            unpriced_cost_item_ids.extend(missing_ci)
                            flagged_review_cost_item_ids.extend(
                                ci.id for ci in items if ci.needs_review
                            )
                            if line.unit_cost is None or missing_ci:
                                unpriced_made_line_ids.append(line.id)
                            else:
                                priced_lines += 1

        missing_metadata_fields: list[str] = []
        meta = bom.metadata or {}
        if bom.template.export_renderer == BomExportRenderer.FS_COST_PDF:
            for key in ("car_number", "university", "team_name"):
                if not str(meta.get(key, "")).strip():
                    missing_metadata_fields.append(key)

        completion_pct = (
            round((priced_lines / total_lines) * 100, 2) if total_lines > 0 else 0.0
        )
        is_ready = (
            total_lines > 0
            and not unpriced_bought_line_ids
            and not empty_made_line_ids
            and not unpriced_cost_item_ids
            and not missing_metadata_fields
        )
        return {
            "bom_id": bom.id,
            "revision_label": bom.revision_label,
            "status": bom.status,
            "total_lines": total_lines,
            "bought_lines": bought_lines,
            "made_lines": made_lines,
            "priced_lines": priced_lines,
            "unpriced_bought_line_ids": unpriced_bought_line_ids,
            "empty_made_line_ids": empty_made_line_ids,
            "unpriced_made_line_ids": unpriced_made_line_ids,
            "unpriced_cost_item_ids": unpriced_cost_item_ids,
            "flagged_review_line_ids": flagged_review_line_ids,
            "flagged_review_cost_item_ids": flagged_review_cost_item_ids,
            "missing_metadata_fields": missing_metadata_fields,
            "completion_pct": completion_pct,
            "is_ready_for_submission": is_ready,
            "total_cost": f"{bom.total_cost:.6f}",
            "total_carbon_kg": f"{bom.total_carbon_kg:.6f}",
        }
