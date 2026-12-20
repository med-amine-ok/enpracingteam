from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.bom.models import (
    BomCurrency,
    BomExportRenderer,
    BomRateCatalogItem,
    BomTemplate,
    BomUnit,
    CostItemType,
)

FS_COST_BOM_SECTIONS = [
    {
        "code": "BR",
        "name": "Brake System",
        "color_hex": "#7FA6D6",
        "sort_order": 1,
        "suggested_assemblies": [
            {"code": "0001", "name": "Balance Bar"},
            {"code": "0002", "name": "Brake Discs"},
            {"code": "0003", "name": "Brake Fluid"},
            {"code": "0004", "name": "Brake Lines"},
            {"code": "0005", "name": "Brake Master Cylinder"},
            {"code": "0006", "name": "Brake Pads"},
            {"code": "0007", "name": "Calipers"},
            {"code": "0008", "name": "Pedal Assembly"},
        ],
    },
    {
        "code": "FR",
        "name": "Chassis and Body",
        "color_hex": "#F08080",
        "sort_order": 2,
        "suggested_assemblies": [
            {"code": "0051", "name": "Aerodynamic Wing"},
            {"code": "0052", "name": "Bodywork"},
            {"code": "0055", "name": "Firewall"},
            {"code": "0056", "name": "Frame / Spaceframe"},
            {"code": "0057", "name": "Impact Attenuator"},
            {"code": "0059", "name": "Seat & Harness"},
        ],
    },
    {
        "code": "DR",
        "name": "Drivetrain",
        "color_hex": "#77EE99",
        "sort_order": 3,
        "suggested_assemblies": [
            {"code": "0015", "name": "Chain / Belt"},
            {"code": "0016", "name": "Differential"},
            {"code": "0017", "name": "Halfshafts / Tripod"},
            {"code": "0018", "name": "Sprockets & Carriers"},
        ],
    },
    {
        "code": "EN",
        "name": "Engine and Tractive System",
        "color_hex": "#99CC66",
        "sort_order": 4,
        "suggested_assemblies": [
            {"code": "0029", "name": "Cooling System"},
            {"code": "0031", "name": "Engine"},
            {"code": "0032", "name": "Exhaust Manifold"},
            {"code": "0033", "name": "Fuel Tank - not the HV Battery"},
            {"code": "0034", "name": "Intake Manifold"},
            {"code": "0036", "name": "Oil / Lubrication"},
        ],
    },
    {
        "code": "EL",
        "name": "Grounded Low Voltage System",
        "color_hex": "#F59142",
        "sort_order": 5,
        "suggested_assemblies": [
            {"code": "0020", "name": "Battery (LV)"},
            {"code": "0021", "name": "Dashboard & Telemetry"},
            {"code": "0022", "name": "ECU & Sensors"},
            {"code": "0023", "name": "Wiring Harness & Switches"},
        ],
    },
    {
        "code": "MS",
        "name": "Miscellaneous",
        "color_hex": "#A88BC0",
        "sort_order": 6,
        "suggested_assemblies": [
            {"code": "0090", "name": "Safety Equipment"},
            {"code": "0092", "name": "Thermal Protection & Fasteners"},
        ],
    },
    {
        "code": "ST",
        "name": "Steering System",
        "color_hex": "#F59142",
        "sort_order": 7,
        "suggested_assemblies": [
            {"code": "0099", "name": "Steering Column & U-Joints"},
            {"code": "0100", "name": "Steering Rack"},
            {"code": "0101", "name": "Steering Wheel & Quick Release"},
            {"code": "0102", "name": "Tie Rods"},
        ],
    },
    {
        "code": "SU",
        "name": "Suspension System",
        "color_hex": "#FFFF66",
        "sort_order": 8,
        "suggested_assemblies": [
            {"code": "0108", "name": "A-Arms / Wishbones"},
            {"code": "0109", "name": "Front Uprights"},
            {"code": "0110", "name": "Rear Uprights"},
            {"code": "0111", "name": "Dampers & Springs"},
            {"code": "0112", "name": "Bellcranks & Pushrods"},
        ],
    },
    {
        "code": "WT",
        "name": "Wheels and Tyres",
        "color_hex": "#99C2D6",
        "sort_order": 9,
        "suggested_assemblies": [
            {"code": "0124", "name": "Front Wheel Hubs"},
            {"code": "0125", "name": "Rear Wheel Hubs"},
            {"code": "0126", "name": "Wheels & Rims"},
            {"code": "0127", "name": "Tyres"},
        ],
    },
]

TEMPLATES = [
    {
        "code": "fs_cost_bom_v1",
        "name": "Formula Student Cost & Carbon BOM (IMechE FSUK)",
        "description": (
            "Official 9-system Formula Student Cost & Manufacturing Bill of Materials "
            "with Make/Buy classification, P/M/F/T breakdown, Carbon Footprint (Kg CO2e), "
            "and Landscape A4 Cover + Detail PDF export."
        ),
        "export_renderer": BomExportRenderer.FS_COST_PDF,
        "default_currency": BomCurrency.EUR,
        "enable_make_buy": True,
        "enable_pmft_breakdown": True,
        "enable_carbon_footprint": True,
        "enable_cover_page": True,
        "default_sections_json": FS_COST_BOM_SECTIONS,
        "is_system_seeded": True,
        "is_active": True,
    },
    {
        "code": "generic_bom_v1",
        "name": "Generic Technical / Project BOM",
        "description": (
            "Flexible Bill of Materials template for ROV, complementary competitions, "
            "and club projects with custom user-defined sections and clean landscape PDF export."
        ),
        "export_renderer": BomExportRenderer.GENERIC_PDF,
        "default_currency": BomCurrency.EUR,
        "enable_make_buy": True,
        "enable_pmft_breakdown": True,
        "enable_carbon_footprint": False,
        "enable_cover_page": True,
        "default_sections_json": [],
        "is_system_seeded": True,
        "is_active": True,
    },
]

GLOBAL_RATES = [
    {
        "code": "mat-aluminium-raw",
        "item_type": CostItemType.MATERIAL,
        "name": "Aluminium (Al-2017A / 6061)",
        "default_unit": BomUnit.KG,
        "default_unit_cost": Decimal("12.000000"),
        "currency": BomCurrency.EUR,
        "default_unit_carbon_kg": Decimal("8.240000"),
        "default_cost_comment": "Qty in (Kg), Cost (€/Kg)",
        "default_carbon_comment": "carbon footprint (Kg CO2e / Kg raw material)",
    },
    {
        "code": "mat-steel-raw",
        "item_type": CostItemType.MATERIAL,
        "name": "Steel (S235JR / S355 / 4130)",
        "default_unit": BomUnit.KG,
        "default_unit_cost": Decimal("2.500000"),
        "currency": BomCurrency.EUR,
        "default_unit_carbon_kg": Decimal("2.000000"),
        "default_cost_comment": "Qty in (Kg), Cost (€/Kg)",
        "default_carbon_comment": "carbon footprint (Kg CO2e / Kg raw material)",
    },
    {
        "code": "mat-abs-filament",
        "item_type": CostItemType.MATERIAL,
        "name": "ABS Filament / Sheet",
        "default_unit": BomUnit.KG,
        "default_unit_cost": Decimal("25.000000"),
        "currency": BomCurrency.EUR,
        "default_unit_carbon_kg": Decimal("3.800000"),
        "default_cost_comment": "Qty in (Kg), Cost (€/Kg)",
        "default_carbon_comment": "carbon footprint (Kg CO2e / Kg raw material)",
    },
    {
        "code": "proc-tig-welding",
        "item_type": CostItemType.PROCESS,
        "name": "TIG Welding",
        "default_unit": BomUnit.H,
        "default_unit_cost": Decimal("15.580000"),
        "currency": BomCurrency.EUR,
        "default_unit_carbon_kg": Decimal("2.200000"),
        "default_cost_comment": "Qty per Hours, Cost (€/Hours)",
        "default_carbon_comment": "(Kg CO2e / h)",
    },
    {
        "code": "proc-laser-cut",
        "item_type": CostItemType.PROCESS,
        "name": "Laser Cut",
        "default_unit": BomUnit.H,
        "default_unit_cost": Decimal("28.680000"),
        "currency": BomCurrency.EUR,
        "default_unit_carbon_kg": Decimal("11.000000"),
        "default_cost_comment": "Qty per Hours, Cost (€/Hours)",
        "default_carbon_comment": "(Kg CO2e / h)",
    },
    {
        "code": "proc-cnc-machining",
        "item_type": CostItemType.PROCESS,
        "name": "CNC Machining",
        "default_unit": BomUnit.H,
        "default_unit_cost": Decimal("28.000000"),
        "currency": BomCurrency.EUR,
        "default_unit_carbon_kg": Decimal("5.500000"),
        "default_cost_comment": "Qty per Hours, Cost (€/Hours)",
        "default_carbon_comment": "(Kg CO2e / h)",
    },
    {
        "code": "proc-3d-printing",
        "item_type": CostItemType.PROCESS,
        "name": "3D Printing",
        "default_unit": BomUnit.H,
        "default_unit_cost": Decimal("8.000000"),
        "currency": BomCurrency.EUR,
        "default_unit_carbon_kg": Decimal("0.900000"),
        "default_cost_comment": "Qty per Hours, Cost (€/Hours)",
        "default_carbon_comment": "(Kg CO2e / h)",
    },
    {
        "code": "proc-sheet-metal-bending",
        "item_type": CostItemType.PROCESS,
        "name": "Sheet Metal Bending / Forming",
        "default_unit": BomUnit.H,
        "default_unit_cost": Decimal("14.000000"),
        "currency": BomCurrency.EUR,
        "default_unit_carbon_kg": Decimal("1.500000"),
        "default_cost_comment": "Qty per Hours, Cost (€/Hours)",
        "default_carbon_comment": "(Kg CO2e / h)",
    },
    {
        "code": "fast-m8-bolt-88",
        "item_type": CostItemType.FASTENER,
        "name": "M8 Grade 8.8 Hex Bolt",
        "default_unit": BomUnit.PCS,
        "default_unit_cost": Decimal("0.250000"),
        "currency": BomCurrency.EUR,
        "default_unit_carbon_kg": Decimal("0.040000"),
        "default_cost_comment": "Cost (€/piece)",
        "default_carbon_comment": "(Kg CO2e / piece)",
    },
    {
        "code": "fast-m8-nyloc-nut",
        "item_type": CostItemType.FASTENER,
        "name": "M8 Nyloc Nut",
        "default_unit": BomUnit.PCS,
        "default_unit_cost": Decimal("0.150000"),
        "currency": BomCurrency.EUR,
        "default_unit_carbon_kg": Decimal("0.020000"),
        "default_cost_comment": "Cost (€/piece)",
        "default_carbon_comment": "(Kg CO2e / piece)",
    },
    {
        "code": "fast-m8-washer",
        "item_type": CostItemType.FASTENER,
        "name": "M8 Flat Washer",
        "default_unit": BomUnit.PCS,
        "default_unit_cost": Decimal("0.050000"),
        "currency": BomCurrency.EUR,
        "default_unit_carbon_kg": Decimal("0.010000"),
        "default_cost_comment": "Cost (€/piece)",
        "default_carbon_comment": "(Kg CO2e / piece)",
    },
    {
        "code": "tool-welding-jig",
        "item_type": CostItemType.TOOLING,
        "name": "Welding / Assembly Jig",
        "default_unit": BomUnit.SET,
        "default_unit_cost": Decimal("50.000000"),
        "currency": BomCurrency.EUR,
        "default_unit_carbon_kg": Decimal("12.000000"),
        "default_cost_comment": "Amortized tooling cost (€/set)",
        "default_carbon_comment": "(Kg CO2e / set)",
    },
]


class Command(BaseCommand):
    help = "Seed default BOM templates (fs_cost_bom_v1, generic_bom_v1) and starter P/M/F/T rates (idempotent)."

    @transaction.atomic
    def handle(self, *args, **options):
        tpl_created = 0
        for item in TEMPLATES:
            defaults = {k: v for k, v in item.items() if k != "code"}
            _, created = BomTemplate.objects.update_or_create(
                code=item["code"],
                defaults=defaults,
            )
            if created:
                tpl_created += 1

        rate_created = 0
        for item in GLOBAL_RATES:
            defaults = {k: v for k, v in item.items() if k != "code"}
            defaults["is_active"] = True
            _, created = BomRateCatalogItem.objects.update_or_create(
                code=item["code"],
                project=None,
                defaults=defaults,
            )
            if created:
                rate_created += 1

        self.stdout.write(
            self.style.SUCCESS(
                f"BOM templates seeded ({len(TEMPLATES)} total, {tpl_created} created); "
                f"global rate catalog items seeded ({len(GLOBAL_RATES)} total, {rate_created} created)."
            )
        )
