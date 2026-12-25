"""
Idempotent management command that seeds draft r1 BOM documents linked directly to their
corresponding projects:
  - ic-2027  -> ic-2027-bom  (Formula Student IC 2027, fs_cost_bom_v1, EUR — from BillOfMaterials-r1.pdf)
  - ev-2027  -> ev-2027-bom  (Formula Student EV 2027, fs_cost_bom_v1, DZD — from 2027 Budget XLSX EV + Commun IC+EV items)
  - rov-2027 -> rov-2027-bom (MATE ROV Pioneer 2027, generic_bom_v1, DZD — from 2027 Budget XLSX MATE ROV items)

Safe to re-run: never duplicates documents, sections, assemblies, or lines.
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.bom.models import (
    BomAssembly,
    BomCurrency,
    BomDocument,
    BomLine,
    BomSection,
    BomStatus,
    BomTemplate,
    BomUnit,
    MakeOrBuy,
)
from apps.bom.services.calculation_service import BomCalculationService
from apps.bom.services.pdf_import_service import FsBomPdfImportService
from apps.finance.models import BudgetBlockCode, BudgetItem, BudgetSponsorshipStatus, BudgetSubBlock
from apps.finance.services.xlsx_importer import BudgetXlsxImporter, default_xlsx_path
from apps.members.models import Member
from apps.projects.models import Project

DEFAULT_IC_PDF_PATH = Path(settings.BASE_DIR).parent / "documentation" / "BillOfMaterials-r1.pdf"

# Map Formula Student XLSX category labels (EV + Commun IC+EV) -> official 9 FSUK section codes
EV_CATEGORY_TO_FSUK_SECTION: list[tuple[str, str]] = [
    ("freinage", "BR"),
    ("châssis", "FR"),
    ("chassis", "FR"),
    ("aérodynamique", "FR"),
    ("aerodynamique", "FR"),
    ("sécurité", "FR"),  # "Commun IC + EV – Sécurité" (Impact attenuator); EV HV safety checked first below
    ("commandes", "FR"),
    ("transmission", "DR"),
    ("motorisation", "EN"),
    ("accumulateur", "EN"),
    ("sécurité hv", "EN"),
    ("câblage hv", "EN"),
    ("charge", "EN"),
    ("refroidissement", "EN"),
    ("électronique lv", "EL"),
    ("basse tension", "EL"),
    ("direction", "ST"),
    ("suspension", "SU"),
    ("roues", "WT"),
    ("pneumatiques", "WT"),
    ("roulements", "WT"),
    ("équipement de sécurité du pilote", "MS"),
]

ROV_SECTION_META = {
    BudgetSubBlock.ROV: ("ROV", "ROV (véhicule + électricité 48 V + station)", "#3B82F6", 1),
    BudgetSubBlock.FLOTTEUR: ("FLT", "Flotteur profileur vertical (MATE Floats)", "#10B981", 2),
    BudgetSubBlock.EXCELLENCE: ("EXC", "Excellence (rechange, prototype, impression 3D)", "#8B5CF6", 3),
}


def _resolve_actor(project: Project) -> Member:
    if project.project_manager_id:
        return project.project_manager
    actor = Member.objects.filter(is_superuser=True).order_by("id").first()
    if actor is None:
        actor = Member.objects.order_by("id").first()
    if actor is None:
        raise CommandError("No Member exists in the database to attribute seeded BOM documents.")
    return actor


def _map_ev_section_code(category: str) -> str:
    low = category.lower()
    if "sécurité hv" in low or "securite hv" in low:
        return "EN"
    if "équipement de sécurité du pilote" in low:
        return "MS"
    for needle, code in EV_CATEGORY_TO_FSUK_SECTION:
        if needle in low:
            return code
    return "MS"


def _assembly_name_from_category(category: str) -> str:
    for sep in ("–", "—", "-"):
        if sep in category:
            part = category.split(sep, 1)[1].strip()
            if part:
                return part
    return category.strip() or "General"


def _infer_make_or_buy(item: BudgetItem) -> str:
    if item.status == BudgetSponsorshipStatus.TO_BUILD:
        return MakeOrBuy.MADE
    low_supp = (item.supplier or "").lower()
    if any(k in low_supp for k in ("usinage local", "fabrication enp", "fabrication locale", "atelier local")):
        return MakeOrBuy.MADE
    return MakeOrBuy.BOUGHT


def _build_line_comments(item: BudgetItem, scope_tag: str) -> str:
    parts = [f"[{scope_tag}]"]
    if item.description:
        parts.append(item.description)
    if item.supplier:
        parts.append(f"Supplier: {item.supplier}")
    return " | ".join(parts)


def _build_cost_comments(item: BudgetItem) -> str:
    bits = [f"Priority: {item.priority}", f"Sponsoring: {item.get_status_display()}"]
    if item.delivery_fee and item.delivery_fee > 0:
        bits.append(f"Delivery fee (excluded from unit_cost): {item.delivery_fee:.2f} DA")
    return " | ".join(bits)[:255]


class Command(BaseCommand):
    help = (
        "Idempotently seed draft r1 BOM documents for ic-2027, ev-2027, and rov-2027 "
        "linked to their corresponding projects."
    )

    def add_arguments(self, parser):
        parser.add_argument(
            "--ic-pdf",
            default=str(DEFAULT_IC_PDF_PATH),
            help="Path to Formula Student IC BillOfMaterials-r1.pdf.",
        )
        parser.add_argument(
            "--xlsx",
            help="Path to 2027 Detailed Budget XLSX, used to populate EV and ROV draft BOMs "
            "(default: settings.BUDGET_XLSX_PATH; when absent, these BOMs start without parts).",
        )

    def handle(self, *args, **options):
        # Ensure templates & budget items exist first
        if not BomTemplate.objects.filter(code="fs_cost_bom_v1").exists():
            call_command("seed_bom_templates")
        if not BudgetItem.objects.exists():
            xlsx_path = Path(options["xlsx"] or default_xlsx_path())
            if xlsx_path.is_file():
                BudgetXlsxImporter.import_from_xlsx(xlsx_path)

        # 1. Formula Student IC 2027 BOM (linked to ic-2027) from BillOfMaterials-r1.pdf
        ic_project = Project.objects.filter(code="ic-2027").first()
        ic_pdf = Path(options["ic_pdf"])
        if ic_project and ic_pdf.is_file():
            ic_report = FsBomPdfImportService.import_pdf(
                pdf_path=ic_pdf,
                project_code="ic-2027",
                bom_code="ic-2027-bom",
                title="Formula Student IC 2027 — Bill of Materials",
                revision_number=1,
                dry_run=False,
            )
            ic_bom = BomDocument.objects.get(
                project=ic_project, code="ic-2027-bom", revision_number=1
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"  [ic-2027] {ic_bom.code} (r{ic_bom.revision_number}, {ic_bom.currency}): "
                    f"{BomLine.objects.filter(assembly__section__bom=ic_bom).count()} parts "
                    f"(created={ic_report['counts']['parts_created']}, "
                    f"skipped={ic_report['counts']['parts_skipped']}, total={ic_bom.total_cost:.2f} {ic_bom.currency})"
                )
            )
        else:
            self.stdout.write(
                self.style.WARNING("  [ic-2027] Skipped IC PDF import (missing project or PDF).")
            )

        # 2. Formula Student EV 2027 BOM (linked to ev-2027) from 2027 Budget XLSX (EV + Commun IC+EV)
        ev_project = Project.objects.filter(code="ev-2027").first()
        if ev_project:
            ev_bom, ev_created, ev_skipped = self._seed_ev_bom(ev_project)
            self.stdout.write(
                self.style.SUCCESS(
                    f"  [ev-2027] {ev_bom.code} (r{ev_bom.revision_number}, {ev_bom.currency}): "
                    f"{BomLine.objects.filter(assembly__section__bom=ev_bom).count()} parts "
                    f"(created={ev_created}, skipped={ev_skipped}, total={ev_bom.total_cost:.2f} {ev_bom.currency})"
                )
            )

        # 3. MATE ROV Pioneer 2027 BOM (linked to rov-2027) from 2027 Budget XLSX (MATE ROV block)
        rov_project = Project.objects.filter(code="rov-2027").first()
        if rov_project:
            rov_bom, rov_created, rov_skipped = self._seed_rov_bom(rov_project)
            self.stdout.write(
                self.style.SUCCESS(
                    f"  [rov-2027] {rov_bom.code} (r{rov_bom.revision_number}, {rov_bom.currency}): "
                    f"{BomLine.objects.filter(assembly__section__bom=rov_bom).count()} parts "
                    f"(created={rov_created}, skipped={rov_skipped}, total={rov_bom.total_cost:.2f} {rov_bom.currency})"
                )
            )
        else:
            self.stdout.write(
                self.style.WARNING("  [rov-2027] Skipped ROV BOM (project 'rov-2027' not seeded).")
            )

    @transaction.atomic
    def _seed_ev_bom(self, ev_project: Project) -> tuple[BomDocument, int, int]:
        tpl = BomTemplate.objects.get(code="fs_cost_bom_v1")
        actor = _resolve_actor(ev_project)

        bom, _ = BomDocument.objects.get_or_create(
            project=ev_project,
            code="ev-2027-bom",
            revision_number=1,
            defaults={
                "template": tpl,
                "title": "Formula Student EV 2027 — Bill of Materials",
                "status": BomStatus.DRAFT,
                "currency": BomCurrency.DZD,
                "created_by": actor,
                "metadata": {
                    "team_name": "ENP Racing Team",
                    "vehicle_class": "EV",
                    "season": "2026-2027",
                    "source": "ENP Racing Team 2027 Detailed Budget XLSX (EV + Commun IC+EV)",
                },
            },
        )

        # Ensure all 9 official FSUK sections exist on ev-2027-bom
        sections_by_code: dict[str, BomSection] = {}
        for sec_spec in tpl.default_sections_json or []:
            sec, _ = BomSection.objects.get_or_create(
                bom=bom,
                code=sec_spec["code"],
                defaults={
                    "name": sec_spec["name"],
                    "color_hex": sec_spec.get("color_hex", "#7FA6D6"),
                    "sort_order": sec_spec.get("sort_order", 1),
                },
            )
            sections_by_code[sec.code] = sec

        # Gather all EV-specific items + shared Commun IC+EV items (exclude IC-only rows)
        ev_items = list(
            BudgetItem.objects.filter(block__code=BudgetBlockCode.FS_IC_EV)
            .select_related("project")
            .exclude(project__code="ic-2027")
            .order_by("position", "id")
        )

        grouped: dict[tuple[str, str], list[BudgetItem]] = defaultdict(list)
        for item in ev_items:
            sec_code = _map_ev_section_code(item.category)
            asm_name = _assembly_name_from_category(item.category)
            grouped[(sec_code, asm_name)].append(item)

        created_count = 0
        skipped_count = 0

        for (sec_code, asm_name), group_items in grouped.items():
            section = sections_by_code[sec_code]
            asm = BomAssembly.objects.filter(section=section, name=asm_name).first()
            if asm is None:
                next_sort = section.assemblies.count() + 1
                asm = BomAssembly.objects.create(
                    section=section,
                    code=BomCalculationService.generate_assembly_code(section),
                    name=asm_name,
                    sort_order=next_sort,
                )

            for item in group_items:
                line_code = f"EV-XLSX-{item.source_row or item.position:03d}"
                if BomLine.objects.filter(assembly__section__bom=bom, line_code=line_code).exists():
                    skipped_count += 1
                    continue

                seq = BomCalculationService.next_line_sequence(asm)
                scope_tag = "EV" if (item.project and item.project.code == "ev-2027") else "Commun IC + EV"
                needs_review = item.status in (
                    BudgetSponsorshipStatus.ESTIMATE,
                    BudgetSponsorshipStatus.TO_CONFIRM,
                )
                BomLine.objects.create(
                    assembly=asm,
                    line_code=line_code,
                    sequence_number=seq,
                    name=item.name,
                    make_or_buy=MakeOrBuy.BOUGHT,
                    comments=_build_line_comments(item, scope_tag),
                    quantity=item.quantity,
                    unit=BomUnit.PCS,
                    unit_cost=item.unit_price,
                    cost_comments=_build_cost_comments(item),
                    needs_review=needs_review,
                    review_note=f"Status: {item.get_status_display()}" if needs_review else "",
                    created_by=actor,
                    updated_by=actor,
                )
                created_count += 1

        BomCalculationService.recalculate_full_bom(bom)
        bom.refresh_from_db()
        return bom, created_count, skipped_count

    @transaction.atomic
    def _seed_rov_bom(self, rov_project: Project) -> tuple[BomDocument, int, int]:
        tpl = BomTemplate.objects.get(code="generic_bom_v1")
        actor = _resolve_actor(rov_project)

        bom, _ = BomDocument.objects.get_or_create(
            project=rov_project,
            code="rov-2027-bom",
            revision_number=1,
            defaults={
                "template": tpl,
                "title": "MATE ROV Pioneer 2027 — Bill of Materials",
                "status": BomStatus.DRAFT,
                "currency": BomCurrency.DZD,
                "created_by": actor,
                "metadata": {
                    "team_name": "ENP Racing Team — MATE ROV",
                    "competition": "MATE ROV Pioneer 2027",
                    "electrical_spec": "48 V / 30 A",
                    "source": "ENP Racing Team 2027 Detailed Budget XLSX (MATE ROV block)",
                },
            },
        )

        sections_by_sub: dict[str, BomSection] = {}
        for sub_key, (sec_code, sec_name, color, sort_order) in ROV_SECTION_META.items():
            sec, _ = BomSection.objects.get_or_create(
                bom=bom,
                code=sec_code,
                defaults={
                    "name": sec_name,
                    "color_hex": color,
                    "sort_order": sort_order,
                },
            )
            sections_by_sub[sub_key] = sec

        rov_items = list(
            BudgetItem.objects.filter(block__code=BudgetBlockCode.MATE_ROV).order_by(
                "position", "id"
            )
        )

        grouped: dict[tuple[str, str], list[BudgetItem]] = defaultdict(list)
        for item in rov_items:
            sub_key = item.sub_block or BudgetSubBlock.ROV
            asm_name = _assembly_name_from_category(item.category)
            grouped[(sub_key, asm_name)].append(item)

        created_count = 0
        skipped_count = 0

        for (sub_key, asm_name), group_items in grouped.items():
            section = sections_by_sub.get(sub_key, sections_by_sub[BudgetSubBlock.ROV])
            asm = BomAssembly.objects.filter(section=section, name=asm_name).first()
            if asm is None:
                next_sort = section.assemblies.count() + 1
                asm = BomAssembly.objects.create(
                    section=section,
                    code=BomCalculationService.generate_assembly_code(section),
                    name=asm_name,
                    sort_order=next_sort,
                )

            for item in group_items:
                line_code = f"ROV-XLSX-{item.source_row or item.position:03d}"
                if BomLine.objects.filter(assembly__section__bom=bom, line_code=line_code).exists():
                    skipped_count += 1
                    continue

                seq = BomCalculationService.next_line_sequence(asm)
                needs_review = item.status in (
                    BudgetSponsorshipStatus.ESTIMATE,
                    BudgetSponsorshipStatus.TO_CONFIRM,
                )
                BomLine.objects.create(
                    assembly=asm,
                    line_code=line_code,
                    sequence_number=seq,
                    name=item.name,
                    make_or_buy=MakeOrBuy.BOUGHT,
                    comments=_build_line_comments(item, section.code),
                    quantity=item.quantity,
                    unit=BomUnit.PCS,
                    unit_cost=item.unit_price,
                    cost_comments=_build_cost_comments(item),
                    needs_review=needs_review,
                    review_note=f"Status: {item.get_status_display()}" if needs_review else "",
                    created_by=actor,
                    updated_by=actor,
                )
                created_count += 1

        BomCalculationService.recalculate_full_bom(bom)
        bom.refresh_from_db()
        return bom, created_count, skipped_count
