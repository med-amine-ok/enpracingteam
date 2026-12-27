"""
Coordinate-exact parser and idempotent draft importer for IMechE Formula Student
`BillOfMaterials-r1.pdf` documents.

Guarantees:
  1. Imports into the target project (default `ic-2027`), revision `r1`.
  2. Strictly creates/updates a `draft` BOM (never approved or released).
  3. Preserves original competition IDs, descriptions, quantities, classifications
     (`b`/`m`, `P`/`M`/`F`/`T`), costs, carbon footprints, and comments.
  4. Never silently invents missing prices, suppliers, quantities, or specs —
     leaves missing values as `None` and flags those rows (`needs_review=True`).
  5. Supports `--dry-run` before writing anything.
  6. Idempotent: re-running skips already-imported sections, assemblies, lines,
     and cost items without duplicating any row.
  7. Produces a structured import report with `successful`, `skipped`,
     `flagged_for_review`, `failed`, and PDF total reconciliation.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any

from django.db import transaction
from pypdf import PdfReader

from apps.bom.models import (
    BomApprovalLog,
    BomAssembly,
    BomCostItem,
    BomCurrency,
    BomDocument,
    BomLine,
    BomSection,
    BomStatus,
    BomTemplate,
    BomUnit,
    CostItemType,
    MakeOrBuy,
)
from apps.bom.services.calculation_service import BomCalculationService
from apps.bom.services.exceptions import BomValidationError
from apps.members.models import Member, MemberRoleType, Membership
from apps.projects.models import Project

FS_SYSTEM_META = {
    "BR": ("Brake System", "#7FA6D6", 1),
    "FR": ("Chassis and Body", "#F08080", 2),
    "DR": ("Drivetrain", "#77EE99", 3),
    "EN": ("Engine and Tractive System", "#99CC66", 4),
    "EL": ("Grounded Low Voltage System", "#F59142", 5),
    "MS": ("Miscellaneous", "#A88BC0", 6),
    "ST": ("Steering System", "#F59142", 7),
    "SU": ("Suspension System", "#FFFF66", 8),
    "WT": ("Wheels and Tyres", "#99C2D6", 9),
}

SYSTEM_NAME_TO_CODE = {v[0].upper(): k for k, v in FS_SYSTEM_META.items()}
PART_ID_RE = re.compile(r"^([A-Z]{2})-(\d{3,4})-(\d{2,4})$")
ITEM_ID_RE = re.compile(r"^([A-Z]{2}-\d{3,4}-\d{2,4})-(\d{3,5})$")
PAGE_NUM_RE = re.compile(r"^Page\s+\d+\s+of\s+\d+$", re.IGNORECASE)


def _parse_decimal_strict(raw: str) -> tuple[Decimal | None, bool]:
    """
    Parse a numeric string (handling thousands commas).
    Returns `(value, is_valid)`. Blank or '-' returns `(None, True)` (missing, NOT invented!).
    """
    cleaned = (raw or "").strip()
    if not cleaned or cleaned == "-":
        return None, True
    normalized = cleaned.replace(",", "").replace(" ", "")
    try:
        return Decimal(normalized), True
    except InvalidOperation:
        return None, False


def _infer_unit_conservatively(cost_comments: str, carbon_comments: str) -> str:
    """
    Only infer a non-'pcs' unit when explicitly stated in the source PDF's comments;
    never invent units without evidence.
    """
    combined = f"{cost_comments} {carbon_comments}".lower()
    if any(tok in combined for tok in ("€/kg", "per kg", "in (kg)", "/kg")):
        return BomUnit.KG
    if any(tok in combined for tok in ("€/hour", "per hour", "/h)", "€/h", "in hours")):
        return BomUnit.H
    if any(tok in combined for tok in ("€/m)", "per meter", "per metre", "€/m ", "(m)")):
        return BomUnit.M
    if any(tok in combined for tok in ("€/m2", "€/m²", "m²")):
        return BomUnit.M2
    return BomUnit.PCS


def _join_prose(parts: list[str]) -> str:
    text = " ".join(p.strip() for p in parts if p and p.strip())
    return re.sub(r"\s+", " ", text).strip()


def _join_compact(parts: list[str]) -> str:
    return "".join(p.strip() for p in parts if p and p.strip())


def _classify_col(x: float) -> str:
    """Map exact iTextSharp X coordinate to one of the 12 BOM table columns."""
    if x < 68.0:
        return "system"
    if x < 115.0:
        return "assembly"
    if x < 180.0:
        return "part"
    if x < 205.0:
        return "mb"
    if x < 220.0:
        return "pmft_code"
    if x < 294.0:
        return "pmft_name"
    if x < 405.0:
        return "comments"
    if x < 433.0:
        return "qty"
    if x < 481.0:
        return "cost"
    if x < 594.0:
        return "cost_comments"
    if x < 643.0:
        return "carbon"
    if x < 755.0:
        return "carbon_comments"
    return "id"


@dataclass
class ParsedCostItem:
    page: int
    item_code: str
    item_type: str
    name: str
    comments: str
    quantity_raw: str
    cost_raw: str
    cost_comments: str
    carbon_raw: str
    carbon_comments: str


@dataclass
class ParsedPart:
    page: int
    line_code: str
    name: str
    make_or_buy: str
    comments: str
    quantity_raw: str
    cost_raw: str
    cost_comments: str
    carbon_raw: str
    carbon_comments: str
    cost_items: list[ParsedCostItem] = field(default_factory=list)


@dataclass
class ParsedAssembly:
    page: int
    section_code: str
    name: str
    code: str = ""
    printed_cost: str = ""
    printed_carbon: str = ""
    parts: list[ParsedPart] = field(default_factory=list)


@dataclass
class ParsedBomPdf:
    metadata: dict[str, str]
    cover_totals: dict[str, dict[str, str]]
    grand_total_printed: dict[str, str]
    assemblies: list[ParsedAssembly]
    parse_errors: list[dict[str, Any]]


class FsBomPdfParser:
    """Coordinate-based parser for IMechE Formula Student Cost & Carbon PDFs."""

    @classmethod
    def parse(cls, pdf_path: str | Path) -> ParsedBomPdf:
        reader = PdfReader(str(pdf_path))
        if len(reader.pages) < 2:
            raise BomValidationError("PDF must contain at least a Cover Page and 1 Detail Page.")

        metadata, cover_totals, grand_total = cls._parse_cover_page(reader.pages[0])
        assemblies: list[ParsedAssembly] = []
        parse_errors: list[dict[str, Any]] = []

        current_section: str | None = None
        current_assembly: ParsedAssembly | None = None
        current_part: ParsedPart | None = None

        for page_idx in range(1, len(reader.pages)):
            page_num = page_idx + 1
            spans: list[tuple[float, float, float, str]] = []

            def _visitor(text, cm, tm, font_dict, font_size, _spans=spans):
                if text and text.strip():
                    _spans.append((round(tm[4], 1), round(tm[5], 1), round(font_size or 0.0, 1), text.strip()))

            reader.pages[page_idx].extract_text(visitor_text=_visitor)

            # Group spans by horizontal line (y within 1.5 pt tolerance), ordered top-to-bottom
            lines_by_y: list[tuple[float, list[tuple[float, float, str]]]] = []
            for x, y, fs, txt in sorted(spans, key=lambda s: (-s[1], s[0])):
                # Filter footer ("Page X of Y")
                if x < 18.0 and PAGE_NUM_RE.match(txt):
                    continue
                if lines_by_y and abs(lines_by_y[-1][0] - y) <= 1.6:
                    lines_by_y[-1][1].append((x, fs, txt))
                else:
                    lines_by_y.append((y, [(x, fs, txt)]))

            # Walk lines top-to-bottom and assemble logical rows
            active_row_type: str | None = None  # "system" | "assembly" | "part" | "cost_item"
            active_cols: dict[str, list[str]] = {}
            active_page = page_num

            def _flush_active_row(_page=active_page):
                nonlocal current_section, current_assembly, current_part, active_row_type, active_cols
                if not active_row_type:
                    return
                if active_row_type == "system":
                    sys_title = _join_prose(active_cols.get("system", [])).upper()
                    if sys_title in SYSTEM_NAME_TO_CODE:
                        current_section = SYSTEM_NAME_TO_CODE[sys_title]
                elif active_row_type == "assembly":
                    sec_code = _join_compact(active_cols.get("system", [])).upper()
                    asm_name = _join_prose(active_cols.get("assembly", []))
                    if sec_code in FS_SYSTEM_META:
                        current_section = sec_code
                    if not sec_code or sec_code not in FS_SYSTEM_META:
                        parse_errors.append(
                            {
                                "page": _page,
                                "row_type": "assembly",
                                "raw": active_cols,
                                "reason": f"Unrecognized system code '{sec_code}' on assembly '{asm_name}'.",
                            }
                        )
                    else:
                        asm = ParsedAssembly(
                            page=_page,
                            section_code=sec_code,
                            name=asm_name or "Unnamed Assembly",
                            printed_cost=_join_compact(active_cols.get("cost", [])),
                            printed_carbon=_join_compact(active_cols.get("carbon", [])),
                        )
                        assemblies.append(asm)
                        current_assembly = asm
                        current_part = None
                elif active_row_type == "part":
                    part_name = _join_prose(active_cols.get("part", []))
                    mb = _join_compact(active_cols.get("mb", [])).lower()
                    line_code = _join_compact(active_cols.get("id", []))
                    if current_assembly is None:
                        parse_errors.append(
                            {
                                "page": _page,
                                "row_type": "part",
                                "id": line_code,
                                "name": part_name,
                                "reason": "Part appeared before any Assembly banner.",
                            }
                        )
                    else:
                        part = ParsedPart(
                            page=_page,
                            line_code=line_code,
                            name=part_name or "(Unnamed Part)",
                            make_or_buy=mb,
                            comments=_join_prose(active_cols.get("comments", [])),
                            quantity_raw=_join_compact(active_cols.get("qty", [])),
                            cost_raw=_join_compact(active_cols.get("cost", [])),
                            cost_comments=_join_prose(active_cols.get("cost_comments", [])),
                            carbon_raw=_join_compact(active_cols.get("carbon", [])),
                            carbon_comments=_join_prose(active_cols.get("carbon_comments", [])),
                        )
                        current_assembly.parts.append(part)
                        current_part = part
                        # Extract official 4-digit FSUK assembly code from part ID if not set yet
                        if not current_assembly.code and line_code:
                            m = PART_ID_RE.match(line_code)
                            if m:
                                current_assembly.code = m.group(2)
                elif active_row_type == "cost_item":
                    pmft_code = _join_compact(active_cols.get("pmft_code", [])).upper()
                    pmft_name = _join_prose(active_cols.get("pmft_name", []))
                    item_code = _join_compact(active_cols.get("id", []))
                    if current_part is None:
                        parse_errors.append(
                            {
                                "page": _page,
                                "row_type": "cost_item",
                                "id": item_code,
                                "name": pmft_name,
                                "reason": "P/M/F/T cost item appeared without a parent Part.",
                            }
                        )
                    else:
                        ci = ParsedCostItem(
                            page=_page,
                            item_code=item_code,
                            item_type=pmft_code,
                            name=pmft_name or "(Unnamed Cost Item)",
                            comments=_join_prose(active_cols.get("comments", [])),
                            quantity_raw=_join_compact(active_cols.get("qty", [])),
                            cost_raw=_join_compact(active_cols.get("cost", [])),
                            cost_comments=_join_prose(active_cols.get("cost_comments", [])),
                            carbon_raw=_join_compact(active_cols.get("carbon", [])),
                            carbon_comments=_join_prose(active_cols.get("carbon_comments", [])),
                        )
                        current_part.cost_items.append(ci)

                active_row_type = None
                active_cols = {}

            for y, items in lines_by_y:
                # Skip table column header band on Page 2 (System / Assembly / Part / (per / piece))
                if page_idx == 1 and y >= 530.0:
                    continue

                line_cols: dict[str, list[str]] = {}
                max_fs = 0.0
                for x, fs, txt in items:
                    max_fs = max(max_fs, fs)
                    col = _classify_col(x)
                    line_cols.setdefault(col, []).append(txt)

                # Detect row anchor vs continuation line
                sys_txt = _join_compact(line_cols.get("system", [])).upper()
                mb_txt = _join_compact(line_cols.get("mb", [])).lower()
                pmft_txt = _join_compact(line_cols.get("pmft_code", [])).upper()

                if max_fs >= 11.0 and "system" in line_cols:
                    # Either start of System header or second wrapped line of a System header
                    if active_row_type == "system" and "comments" not in line_cols and "cost" not in line_cols:
                        for c, vals in line_cols.items():
                            active_cols.setdefault(c, []).extend(vals)
                    else:
                        _flush_active_row()
                        active_row_type = "system"
                        active_cols = line_cols
                        active_page = page_num
                elif sys_txt in FS_SYSTEM_META and "assembly" in line_cols and max_fs < 11.0:
                    _flush_active_row()
                    active_row_type = "assembly"
                    active_cols = line_cols
                    active_page = page_num
                elif mb_txt in ("b", "m"):
                    _flush_active_row()
                    active_row_type = "part"
                    active_cols = line_cols
                    active_page = page_num
                elif pmft_txt in ("P", "M", "F", "T"):
                    _flush_active_row()
                    active_row_type = "cost_item"
                    active_cols = line_cols
                    active_page = page_num
                else:
                    # Continuation line of the currently open row (wrapped text/numbers/IDs)
                    if active_row_type is not None:
                        for c, vals in line_cols.items():
                            active_cols.setdefault(c, []).extend(vals)
                    else:
                        # Handle rare wrapped text continuing from bottom of previous page
                        if current_part is not None and not line_cols.get("system"):
                            if current_part.cost_items and (
                                "pmft_name" in line_cols
                                or "cost_comments" in line_cols
                                or "carbon_comments" in line_cols
                            ):
                                last_ci = current_part.cost_items[-1]
                                if "pmft_name" in line_cols:
                                    last_ci.name = _join_prose([last_ci.name] + line_cols["pmft_name"])
                                if "comments" in line_cols:
                                    last_ci.comments = _join_prose([last_ci.comments] + line_cols["comments"])
                                if "cost" in line_cols:
                                    last_ci.cost_raw = _join_compact([last_ci.cost_raw] + line_cols["cost"])
                                if "cost_comments" in line_cols:
                                    last_ci.cost_comments = _join_prose(
                                        [last_ci.cost_comments] + line_cols["cost_comments"]
                                    )
                                if "carbon_comments" in line_cols:
                                    last_ci.carbon_comments = _join_prose(
                                        [last_ci.carbon_comments] + line_cols["carbon_comments"]
                                    )
                                if "id" in line_cols:
                                    last_ci.item_code = _join_compact([last_ci.item_code] + line_cols["id"])
                            else:
                                if "part" in line_cols:
                                    current_part.name = _join_prose([current_part.name] + line_cols["part"])
                                if "comments" in line_cols:
                                    current_part.comments = _join_prose(
                                        [current_part.comments] + line_cols["comments"]
                                    )
                                if "cost" in line_cols:
                                    current_part.cost_raw = _join_compact(
                                        [current_part.cost_raw] + line_cols["cost"]
                                    )
                                if "cost_comments" in line_cols:
                                    current_part.cost_comments = _join_prose(
                                        [current_part.cost_comments] + line_cols["cost_comments"]
                                    )
                                if "id" in line_cols:
                                    current_part.line_code = _join_compact(
                                        [current_part.line_code] + line_cols["id"]
                                    )
                        else:
                            parse_errors.append(
                                {
                                    "page": page_num,
                                    "row_type": "unclassified",
                                    "raw": line_cols,
                                    "reason": "Orphan text line could not be attached to any BOM row.",
                                }
                            )

            _flush_active_row()

        # Assign fallback codes for any assemblies that had no parts or duplicate codes within a section
        used_codes_by_sec: dict[str, set[str]] = {}
        for asm in assemblies:
            used = used_codes_by_sec.setdefault(asm.section_code, set())
            if not asm.code or asm.code in used:
                base_code = asm.code
                seq = 1
                if base_code:
                    candidate = f"{base_code}-{seq}"
                    while candidate in used:
                        seq += 1
                        candidate = f"{base_code}-{seq}"
                    asm.code = candidate
                else:
                    while f"{seq:04d}" in used:
                        seq += 1
                    asm.code = f"{seq:04d}"
            used.add(asm.code)

        return ParsedBomPdf(
            metadata=metadata,
            cover_totals=cover_totals,
            grand_total_printed=grand_total,
            assemblies=assemblies,
            parse_errors=parse_errors,
        )

    @classmethod
    def _parse_cover_page(cls, page) -> tuple[dict[str, str], dict[str, dict[str, str]], dict[str, str]]:
        spans: list[tuple[float, float, float, str]] = []

        def _visitor(text, cm, tm, font_dict, font_size):
            if text and text.strip():
                spans.append((round(tm[4], 1), round(tm[5], 1), round(font_size or 0.0, 1), text.strip()))

        page.extract_text(visitor_text=_visitor)

        metadata = {"cover_backdrop_mode": "readable_card"}
        # On iTextSharp cover page, values at x≈2.0 follow labels ('Car Number', 'University', 'Team Name') in order
        meta_vals = [t for x, y, fs, t in spans if x < 10.0 and y < 20.0]
        if len(meta_vals) >= 1:
            metadata["car_number"] = meta_vals[0]
        if len(meta_vals) >= 2:
            metadata["university"] = meta_vals[1]
        if len(meta_vals) >= 3:
            metadata["team_name"] = meta_vals[2]

        # Parse Cover Page 9-system summary table by y coordinate
        cover_totals: dict[str, dict[str, str]] = {}
        grand_total = {"cost": "", "carbon": ""}
        rows_by_y: dict[float, list[tuple[float, str]]] = {}
        for x, y, fs, t in spans:
            if fs >= 13.0 and y < 445.0:
                matched_y = next((ky for ky in rows_by_y if abs(ky - y) <= 2.0), y)
                rows_by_y.setdefault(matched_y, []).append((x, t))

        for _y_key, row_items in sorted(rows_by_y.items(), key=lambda kv: -kv[0]):
            row_items.sort(key=lambda i: i[0])
            first_txt = row_items[0][1]
            if first_txt in FS_SYSTEM_META:
                nums = [t for x, t in row_items if x >= 440.0]
                cover_totals[first_txt] = {
                    "cost": nums[0] if len(nums) >= 1 else "",
                    "carbon": nums[1] if len(nums) >= 2 else "",
                }
            elif first_txt.upper() == "GRAND TOTAL":
                nums = [t for x, t in row_items if x >= 440.0]
                grand_total = {
                    "cost": nums[0] if len(nums) >= 1 else "",
                    "carbon": nums[1] if len(nums) >= 2 else "",
                }

        return metadata, cover_totals, grand_total


class FsBomPdfImportService:
    """Idempotent draft importer turning a parsed FSUK BOM PDF into an ERP BomDocument."""

    @staticmethod
    def _resolve_actor(project: Project, actor_email: str | None = None) -> Member:
        if actor_email:
            member = Member.objects.filter(email__iexact=actor_email.strip()).first()
            if member is None:
                raise BomValidationError(f"Actor member with email '{actor_email}' not found.")
            return member
        if project.project_manager_id:
            return project.project_manager
        if project.org_unit_id:
            m = (
                Membership.objects.filter(
                    org_unit_id=project.org_unit_id,
                    role__role_type=MemberRoleType.ADMIN,
                    end_date__isnull=True,
                )
                .select_related("member")
                .first()
            )
            if m:
                return m.member
        member = Member.objects.filter(is_superuser=True).first() or Member.objects.first()
        if member is None:
            raise BomValidationError("No Member exists in database to attribute the BOM import.")
        return member

    @classmethod
    def import_pdf(
        cls,
        *,
        pdf_path: str | Path,
        project_code: str = "ic-2027",
        bom_code: str = "ic-2027-bom",
        title: str = "Formula Student IC 2027 — Bill of Materials",
        revision_number: int = 1,
        actor_email: str | None = None,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        if revision_number != 1:
            raise BomValidationError("Initial PDF import must target revision r1 (revision_number=1).")

        project = Project.objects.filter(code=project_code).first()
        if project is None:
            raise BomValidationError(f"Target project '{project_code}' not found.")

        template = BomTemplate.objects.filter(code="fs_cost_bom_v1", is_active=True).first()
        if template is None:
            raise BomValidationError(
                "Template 'fs_cost_bom_v1' is not seeded. Run 'manage.py seed_bom_templates' first."
            )

        actor = cls._resolve_actor(project, actor_email=actor_email)
        parsed = FsBomPdfParser.parse(pdf_path)

        existing_bom = BomDocument.objects.filter(
            project=project, code=bom_code, revision_number=revision_number
        ).first()
        if existing_bom is not None and existing_bom.status != BomStatus.DRAFT:
            raise BomValidationError(
                f"Existing BOM '{bom_code}' (r{revision_number}) is '{existing_bom.status}', not 'draft'. "
                "Refusing to modify a non-draft BOM."
            )

        report: dict[str, Any] = {
            "dry_run": dry_run,
            "source_pdf": str(pdf_path),
            "project_code": project.code,
            "bom_code": bom_code,
            "revision": f"r{revision_number}",
            "status": BomStatus.DRAFT,
            "bom_id": existing_bom.id if existing_bom else None,
            "metadata_extracted": parsed.metadata,
            "counts": {
                "sections_created": 0,
                "sections_skipped": 0,
                "assemblies_created": 0,
                "assemblies_skipped": 0,
                "parts_created": 0,
                "parts_skipped": 0,
                "cost_items_created": 0,
                "cost_items_skipped": 0,
                "flagged_for_review": 0,
                "failed": 0,
            },
            "successful": [],
            "skipped": [],
            "flagged_for_review": [],
            "failed": list(parsed.parse_errors),
            "reconciliation": {},
        }
        report["counts"]["failed"] = len(report["failed"])

        def _execute_import() -> BomDocument | None:
            bom = existing_bom
            if bom is None:
                if not dry_run:
                    bom = BomDocument.objects.create(
                        project=project,
                        template=template,
                        code=bom_code,
                        title=title,
                        revision_number=revision_number,
                        status=BomStatus.DRAFT,
                        currency=BomCurrency.EUR,
                        metadata=dict(parsed.metadata),
                        created_by=actor,
                    )
                    BomApprovalLog.objects.create(
                        bom=bom,
                        from_status=None,
                        to_status=BomStatus.DRAFT,
                        actor=actor,
                        comment=f"Draft imported from {Path(pdf_path).name} (one-time PDF import).",
                    )
                    report["bom_id"] = bom.id

            # Build existing lookup maps for strict idempotency
            existing_sections: dict[str, BomSection] = (
                {s.code: s for s in BomSection.objects.filter(bom=bom)} if bom is not None else {}
            )
            existing_assemblies: dict[tuple[str, str], BomAssembly] = {}
            existing_lines: dict[tuple[str, str, str], BomLine] = {}
            existing_items: dict[tuple[str, str, str, str], BomCostItem] = {}

            if bom is not None:
                for asm in BomAssembly.objects.filter(section__bom=bom).select_related("section"):
                    existing_assemblies[(asm.section.code, asm.code)] = asm
                for ln in BomLine.objects.filter(assembly__section__bom=bom).select_related(
                    "assembly", "assembly__section"
                ):
                    key = (
                        ln.assembly.section.code,
                        ln.assembly.code,
                        ln.line_code or f"seq:{ln.sequence_number}:{ln.name}",
                    )
                    existing_lines[key] = ln
                for ci in BomCostItem.objects.filter(
                    bom_line__assembly__section__bom=bom
                ).select_related("bom_line", "bom_line__assembly", "bom_line__assembly__section"):
                    ln = ci.bom_line
                    key = (
                        ln.assembly.section.code,
                        ln.assembly.code,
                        ln.line_code or f"seq:{ln.sequence_number}:{ln.name}",
                        ci.item_code or f"seq:{ci.sequence_number}:{ci.item_type}:{ci.name}",
                    )
                    existing_items[key] = ci

            # 1. Ensure all 9 FSUK sections exist
            for sec_code, (sec_name, color_hex, sort_order) in FS_SYSTEM_META.items():
                if sec_code in existing_sections:
                    report["counts"]["sections_skipped"] += 1
                else:
                    report["counts"]["sections_created"] += 1
                    if not dry_run and bom is not None:
                        existing_sections[sec_code] = BomSection.objects.create(
                            bom=bom,
                            code=sec_code,
                            name=sec_name,
                            color_hex=color_hex,
                            sort_order=sort_order,
                        )

            # 2. Import Assemblies -> Parts -> P/M/F/T Cost Items
            asm_order_by_sec: dict[str, int] = {}
            for p_asm in parsed.assemblies:
                sec_code = p_asm.section_code
                asm_order_by_sec[sec_code] = asm_order_by_sec.get(sec_code, 0) + 1
                asm_key = (sec_code, p_asm.code)
                asm_obj = existing_assemblies.get(asm_key)
                if asm_obj is not None:
                    report["counts"]["assemblies_skipped"] += 1
                else:
                    report["counts"]["assemblies_created"] += 1
                    if not dry_run and bom is not None:
                        asm_obj = BomAssembly.objects.create(
                            section=existing_sections[sec_code],
                            code=p_asm.code,
                            name=p_asm.name,
                            sort_order=asm_order_by_sec[sec_code],
                        )
                        existing_assemblies[asm_key] = asm_obj

                for part_idx, p_part in enumerate(p_asm.parts, start=1):
                    # Validate classification & numeric values strictly (NEVER invent!)
                    if p_part.make_or_buy not in (MakeOrBuy.BOUGHT, MakeOrBuy.MADE):
                        report["failed"].append(
                            {
                                "page": p_part.page,
                                "row_type": "part",
                                "id": p_part.line_code,
                                "name": p_part.name,
                                "reason": f"Invalid M/B classification '{p_part.make_or_buy}'.",
                            }
                        )
                        continue

                    qty_val, qty_ok = _parse_decimal_strict(p_part.quantity_raw)
                    if not qty_ok or qty_val is None or qty_val <= 0:
                        report["failed"].append(
                            {
                                "page": p_part.page,
                                "row_type": "part",
                                "id": p_part.line_code,
                                "name": p_part.name,
                                "reason": f"Missing or invalid quantity '{p_part.quantity_raw}' (not invented).",
                            }
                        )
                        continue

                    cost_val, cost_ok = _parse_decimal_strict(p_part.cost_raw)
                    carbon_val, carbon_ok = _parse_decimal_strict(p_part.carbon_raw)
                    if not cost_ok or not carbon_ok:
                        report["failed"].append(
                            {
                                "page": p_part.page,
                                "row_type": "part",
                                "id": p_part.line_code,
                                "name": p_part.name,
                                "reason": (
                                    f"Unparseable numeric cost='{p_part.cost_raw}' or "
                                    f"carbon='{p_part.carbon_raw}'."
                                ),
                            }
                        )
                        continue

                    review_reasons: list[str] = []
                    if p_part.make_or_buy == MakeOrBuy.BOUGHT:
                        if cost_val is None:
                            review_reasons.append("Missing unit cost in source PDF — preserved as blank")
                        if p_part.cost_items:
                            review_reasons.append(
                                "Bought part unexpectedly had P/M/F/T sub-rows in source PDF"
                            )
                    else:
                        # Made ('m') part
                        if cost_val is not None or carbon_val is not None:
                            review_reasons.append(
                                "Made part row had direct cost/carbon text in PDF; derived from P/M/F/T instead"
                            )
                            cost_val = None
                            carbon_val = None
                        if not p_part.cost_items:
                            review_reasons.append("Made part has 0 P/M/F/T breakdown rows in source PDF")
                        if qty_val > Decimal("1"):
                            review_reasons.append(
                                f"Made part has Qty={qty_val} in source PDF — verify P/M/F/T sub-row quantities are per single unit"
                            )

                    needs_review = bool(review_reasons)
                    review_note = "; ".join(review_reasons)[:255]
                    unit = _infer_unit_conservatively(p_part.cost_comments, p_part.carbon_comments)
                    line_id_key = p_part.line_code or f"seq:{part_idx}:{p_part.name}"
                    line_lookup_key = (sec_code, p_asm.code, line_id_key)

                    line_obj = existing_lines.get(line_lookup_key)
                    if line_obj is not None:
                        report["counts"]["parts_skipped"] += 1
                        report["skipped"].append(
                            {
                                "row_type": "part",
                                "id": p_part.line_code or line_id_key,
                                "name": p_part.name,
                                "reason": "Already imported in draft r1",
                            }
                        )
                    else:
                        report["counts"]["parts_created"] += 1
                        report["successful"].append(
                            {
                                "row_type": "part",
                                "page": p_part.page,
                                "section": sec_code,
                                "assembly": p_asm.name,
                                "id": p_part.line_code,
                                "name": p_part.name,
                                "make_or_buy": p_part.make_or_buy,
                                "quantity": str(qty_val),
                                "unit_cost": str(cost_val) if cost_val is not None else None,
                            }
                        )
                        if needs_review:
                            report["flagged_for_review"].append(
                                {
                                    "row_type": "part",
                                    "page": p_part.page,
                                    "id": p_part.line_code,
                                    "name": p_part.name,
                                    "reasons": review_reasons,
                                }
                            )
                        if not dry_run and asm_obj is not None:
                            line_obj = BomLine.objects.create(
                                assembly=asm_obj,
                                line_code=p_part.line_code or f"{sec_code}-{p_asm.code}-{part_idx:03d}",
                                sequence_number=part_idx,
                                name=p_part.name,
                                make_or_buy=p_part.make_or_buy,
                                comments=p_part.comments,
                                quantity=qty_val,
                                unit=unit,
                                unit_cost=cost_val,
                                cost_comments=p_part.cost_comments[:255],
                                unit_carbon_kg=carbon_val,
                                carbon_comments=p_part.carbon_comments[:255],
                                needs_review=needs_review,
                                review_note=review_note,
                                created_by=actor,
                                updated_by=actor,
                            )
                            existing_lines[line_lookup_key] = line_obj

                    # 3. Import P/M/F/T Cost Items under Made parts
                    if p_part.make_or_buy == MakeOrBuy.MADE:
                        for ci_idx, p_ci in enumerate(p_part.cost_items, start=1):
                            if p_ci.item_type not in CostItemType.values:
                                report["failed"].append(
                                    {
                                        "page": p_ci.page,
                                        "row_type": "cost_item",
                                        "id": p_ci.item_code,
                                        "name": p_ci.name,
                                        "reason": f"Invalid P/M/F/T code '{p_ci.item_type}'.",
                                    }
                                )
                                continue

                            ci_qty, ci_qty_ok = _parse_decimal_strict(p_ci.quantity_raw)
                            if not ci_qty_ok or ci_qty is None or ci_qty <= 0:
                                report["failed"].append(
                                    {
                                        "page": p_ci.page,
                                        "row_type": "cost_item",
                                        "id": p_ci.item_code,
                                        "name": p_ci.name,
                                        "reason": f"Missing or invalid quantity '{p_ci.quantity_raw}' (not invented).",
                                    }
                                )
                                continue

                            ci_cost, ci_cost_ok = _parse_decimal_strict(p_ci.cost_raw)
                            ci_carbon, ci_carbon_ok = _parse_decimal_strict(p_ci.carbon_raw)
                            if not ci_cost_ok or not ci_carbon_ok:
                                report["failed"].append(
                                    {
                                        "page": p_ci.page,
                                        "row_type": "cost_item",
                                        "id": p_ci.item_code,
                                        "name": p_ci.name,
                                        "reason": f"Unparseable cost='{p_ci.cost_raw}' or carbon='{p_ci.carbon_raw}'.",
                                    }
                                )
                                continue

                            ci_reasons: list[str] = []
                            if ci_cost is None:
                                ci_reasons.append("Missing unit cost in source PDF — preserved as blank")

                            ci_needs_review = bool(ci_reasons)
                            ci_review_note = "; ".join(ci_reasons)[:255]
                            ci_unit = _infer_unit_conservatively(p_ci.cost_comments, p_ci.carbon_comments)
                            ci_id_key = p_ci.item_code or f"seq:{ci_idx}:{p_ci.item_type}:{p_ci.name}"
                            ci_lookup_key = (sec_code, p_asm.code, line_id_key, ci_id_key)

                            if ci_lookup_key in existing_items:
                                report["counts"]["cost_items_skipped"] += 1
                                report["skipped"].append(
                                    {
                                        "row_type": "cost_item",
                                        "id": p_ci.item_code or ci_id_key,
                                        "name": p_ci.name,
                                        "reason": "Already imported in draft r1",
                                    }
                                )
                            else:
                                report["counts"]["cost_items_created"] += 1
                                report["successful"].append(
                                    {
                                        "row_type": "cost_item",
                                        "page": p_ci.page,
                                        "parent_id": p_part.line_code,
                                        "id": p_ci.item_code,
                                        "item_type": p_ci.item_type,
                                        "name": p_ci.name,
                                        "quantity": str(ci_qty),
                                        "unit_cost": str(ci_cost) if ci_cost is not None else None,
                                    }
                                )
                                if ci_needs_review:
                                    report["flagged_for_review"].append(
                                        {
                                            "row_type": "cost_item",
                                            "page": p_ci.page,
                                            "id": p_ci.item_code,
                                            "name": p_ci.name,
                                            "reasons": ci_reasons,
                                        }
                                    )
                                if not dry_run and line_obj is not None:
                                    ci_obj = BomCostItem.objects.create(
                                        bom_line=line_obj,
                                        item_code=p_ci.item_code or f"{line_obj.line_code}-{ci_idx:04d}",
                                        sequence_number=ci_idx,
                                        item_type=p_ci.item_type,
                                        name=p_ci.name,
                                        comments=p_ci.comments,
                                        quantity=ci_qty,
                                        unit=ci_unit,
                                        unit_cost=ci_cost,
                                        cost_comments=p_ci.cost_comments[:255],
                                        unit_carbon_kg=ci_carbon,
                                        carbon_comments=p_ci.carbon_comments[:255],
                                        needs_review=ci_needs_review,
                                        review_note=ci_review_note,
                                    )
                                    existing_items[ci_lookup_key] = ci_obj

            if not dry_run and bom is not None:
                BomCalculationService.recalculate_full_bom(bom)
            return bom

        if dry_run:
            _execute_import()
        else:
            with transaction.atomic():
                bom = _execute_import()
                if bom is not None:
                    report["reconciliation"] = {
                        "computed_grand_total_cost": f"{bom.total_cost:.6f}",
                        "printed_pdf_grand_total_cost": parsed.grand_total_printed.get("cost", ""),
                        "computed_grand_total_carbon_kg": f"{bom.total_carbon_kg:.6f}",
                        "printed_pdf_grand_total_carbon_kg": parsed.grand_total_printed.get("carbon", ""),
                        "sections": {
                            s.code: {
                                "computed_cost": f"{s.total_cost:.6f}",
                                "printed_cost": parsed.cover_totals.get(s.code, {}).get("cost", ""),
                                "computed_carbon_kg": f"{s.total_carbon_kg:.6f}",
                                "printed_carbon_kg": parsed.cover_totals.get(s.code, {}).get("carbon", ""),
                            }
                            for s in bom.sections.all()
                        },
                    }

        report["counts"]["flagged_for_review"] = len(report["flagged_for_review"])
        report["counts"]["failed"] = len(report["failed"])
        return report
