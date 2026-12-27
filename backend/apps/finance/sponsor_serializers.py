"""The sponsors as the API shows them: the contacts and the amounts are null for those who may not see them."""

from datetime import timedelta
from decimal import Decimal

from django.utils import timezone
from django.utils.translation import gettext as _, gettext_lazy
from drf_spectacular.utils import extend_schema_field
from rest_framework import serializers

from apps.documents.serializers import drive_link
from apps.members.models import Member
from apps.members.serializers import MemberSummarySerializer
from apps.projects.models import Project
from apps.projects.serializers import ProjectSummarySerializer
from apps.purchasing.models import Currency

from . import sponsors
from .access import finance_access_for
from .models import SponsorPack, Sponsorship, SponsorshipStatus, SponsorshipType

AMOUNT_FIELDS = ("amount", "estimated_value", "total_value")
MONEY = {"max_digits": 14, "decimal_places": 2}


class SponsorPackSerializer(serializers.ModelSerializer):
    """A pack: what the team offers for a level of support. What is not decided yet is empty."""

    can_delete = serializers.SerializerMethodField(help_text="Added by the team, and no sponsor has it.")

    class Meta:
        model = SponsorPack
        fields = ["id", "code", "minimum_value", "currency", "benefits", "notes", "updated_at", "can_delete"]
        read_only_fields = ["id", "code", "updated_at"]
        extra_kwargs = {"minimum_value": {"min_value": 0}, "benefits": {"max_length": 5000}, "notes": {"max_length": 5000}}

    def get_can_delete(self, pack) -> bool:
        return pack.code not in SponsorPack.FIRST_CODES and not pack.sponsorships.exists()


class SponsorPackCreateSerializer(SponsorPackSerializer):
    """A new pack: only its name is required. The name is in the address of the pack, and is not changed later."""

    code = serializers.RegexField(
        r"^\w+(?:[ +-]\w+)*$", max_length=20,
        error_messages={"invalid": gettext_lazy("Use letters and digits only, such as V16 or Partner Gold.")},
    )

    class Meta(SponsorPackSerializer.Meta):
        read_only_fields = ["id", "updated_at"]

    def validate_code(self, code):
        # "none" is the filter of the sponsors without a pack.
        if code.lower() == "none" or SponsorPack.objects.filter(code__iexact=code).exists():
            raise serializers.ValidationError(_("This pack name is already taken."))
        return code


class SponsorshipPermissionsSerializer(serializers.Serializer):
    edit = serializers.BooleanField(help_text="May change it, link what it gave, add its agreements, remove it.")
    see_amounts = serializers.BooleanField(help_text="False: the amounts are null.")


class SponsorshipSerializer(serializers.ModelSerializer):
    """A sponsor as listed. `total_value` = the money + the estimated value of the rest, in its currency."""

    types = serializers.ListField(child=serializers.ChoiceField(choices=SponsorshipType.choices), read_only=True)
    pack = serializers.CharField(source="pack.code", read_only=True, allow_null=True)
    total_value = serializers.SerializerMethodField()
    managed_by = MemberSummarySerializer(read_only=True, allow_null=True)
    projects = ProjectSummarySerializer(many=True, read_only=True)
    ends_soon = serializers.SerializerMethodField()
    follow_up_due = serializers.SerializerMethodField()
    permissions = serializers.SerializerMethodField()

    class Meta:
        model = Sponsorship
        fields = [
            "id", "sponsor_name", "types", "pack", "status", "amount", "in_kind_description", "estimated_value",
            "currency", "total_value", "contact_name", "contact_email", "contact_phone", "managed_by",
            "managed_by_name", "projects", "notes", "confirmed_at", "agreement_ends_at", "next_follow_up_at",
            "ends_soon", "follow_up_due", "created_at", "updated_at", "permissions",
        ]
        read_only_fields = fields  # output only: every field is always present
        extra_kwargs = {"amount": {"allow_null": True}, "estimated_value": {"allow_null": True}}

    def sees_amounts(self):
        return finance_access_for(self.context["request"]).can_manage_sponsors()

    def to_representation(self, sponsorship):
        data = super().to_representation(sponsorship)
        if not self.sees_amounts():
            for field in AMOUNT_FIELDS:
                data[field] = None
        return data

    @extend_schema_field(serializers.DecimalField(**MONEY, allow_null=True))
    def get_total_value(self, sponsorship):
        if sponsorship.amount is None and sponsorship.estimated_value is None:
            return None
        return str((sponsorship.amount or Decimal("0.00")) + (sponsorship.estimated_value or Decimal("0.00")))

    @extend_schema_field(serializers.BooleanField(help_text="Its agreement ends within 60 days, or ended without having been closed."))
    def get_ends_soon(self, sponsorship):
        last = timezone.localdate() + timedelta(days=sponsors.EXPIRING_DAYS)
        ends = sponsorship.agreement_ends_at
        return ends is not None and ends <= last and sponsorship.status in sponsors.FOLLOWED

    @extend_schema_field(serializers.BooleanField(help_text="To contact again, today or before."))
    def get_follow_up_due(self, sponsorship):
        day = sponsorship.next_follow_up_at
        return day is not None and day <= timezone.localdate() and sponsorship.status in sponsors.FOLLOWED

    @extend_schema_field(SponsorshipPermissionsSerializer)
    def get_permissions(self, sponsorship):
        return {"edit": self.sees_amounts(), "see_amounts": self.sees_amounts()}


class SponsorLinkSerializer(serializers.Serializer):
    """Something that may come from a sponsor, or does: an equipment item, a stock entry, a line of the budget plan."""

    id = serializers.IntegerField()
    label = serializers.CharField(help_text="The item, the part, or the line of the plan.")
    quantity = serializers.CharField(allow_null=True, help_text="How many parts, for a stock entry ('12 pcs').")
    date = serializers.DateField(allow_null=True, help_text="The day of the stock entry.")
    season = serializers.CharField(allow_null=True, help_text="The season of the line of the plan.")
    cost = serializers.DecimalField(**MONEY, allow_null=True, help_text="The planned cost of the line, in dinars.")
    page_id = serializers.IntegerField(allow_null=True, help_text="The equipment item or the stock line to open.")


def link_row(kind, found):
    row = {"id": found.pk, "label": "", "quantity": None, "date": None, "season": None, "cost": None, "page_id": None}
    if kind == sponsors.EQUIPMENT:
        return {**row, "label": found.name, "page_id": found.pk}
    if kind == sponsors.STOCK_ENTRY:
        line = found.stock_item
        return {
            **row, "label": line.part.name, "quantity": f"{found.quantity} {line.unit}".strip(), "page_id": line.pk,
            "date": timezone.localtime(found.moved_at).date(),
        }
    return {**row, "label": found.name, "season": found.block.season.label, "cost": found.total_cost}


class SponsorAgreementSerializer(serializers.Serializer):
    """An agreement: a document of the Documents module, seen only by those who follow the sponsors."""

    id = serializers.IntegerField()
    title = serializers.CharField()
    link = serializers.CharField(source="drive_url")
    updated_at = serializers.DateTimeField()


class SponsorshipDetailSerializer(SponsorshipSerializer):
    agreements = serializers.SerializerMethodField(help_text="Empty for those who do not see the amounts.")
    equipment = serializers.SerializerMethodField()
    stock_entries = serializers.SerializerMethodField()
    budget_lines = serializers.SerializerMethodField(help_text="Empty for those who do not see the amounts.")

    class Meta(SponsorshipSerializer.Meta):
        fields = [*SponsorshipSerializer.Meta.fields, "agreements", "equipment", "stock_entries", "budget_lines"]
        read_only_fields = fields

    def rows(self, kind, sponsorship):
        return SponsorLinkSerializer(
            [link_row(kind, found) for found in sponsors.linked(kind, sponsorship)], many=True
        ).data

    @extend_schema_field(SponsorAgreementSerializer(many=True))
    def get_agreements(self, sponsorship):
        if not self.sees_amounts():
            return []
        return SponsorAgreementSerializer(sponsorship.documents.order_by("-updated_at", "-id"), many=True).data

    @extend_schema_field(SponsorLinkSerializer(many=True))
    def get_equipment(self, sponsorship):
        return self.rows(sponsors.EQUIPMENT, sponsorship)

    @extend_schema_field(SponsorLinkSerializer(many=True))
    def get_stock_entries(self, sponsorship):
        return self.rows(sponsors.STOCK_ENTRY, sponsorship)

    @extend_schema_field(SponsorLinkSerializer(many=True))
    def get_budget_lines(self, sponsorship):
        return self.rows(sponsors.BUDGET_LINE, sponsorship) if self.sees_amounts() else []


class SponsorshipWriteSerializer(serializers.ModelSerializer):
    """Add or change a sponsor (Operations, admins). The answer is the sponsor as SponsorshipDetailSerializer
    shows it."""

    types = serializers.ListField(
        child=serializers.ChoiceField(choices=SponsorshipType.choices), required=False,
        help_text="What it gives: one or several.",
    )
    pack = serializers.SlugRelatedField(
        slug_field="code", queryset=SponsorPack.objects.all(), allow_null=True, required=False,
        help_text="The name of a pack, such as V8.",
    )
    status = serializers.ChoiceField(choices=SponsorshipStatus.choices, required=False)
    currency = serializers.ChoiceField(choices=Currency.choices, required=False)
    managed_by_id = serializers.PrimaryKeyRelatedField(
        source="managed_by", queryset=Member.objects.filter(is_active=True), allow_null=True, required=False,
        help_text="The member in charge (the author when nobody is given).",
    )
    project_ids = serializers.PrimaryKeyRelatedField(
        source="projects", queryset=Project.objects.all(), many=True, required=False
    )

    class Meta:
        model = Sponsorship
        fields = [
            "sponsor_name", "types", "pack", "status", "amount", "in_kind_description", "estimated_value", "currency",
            "contact_name", "contact_email", "contact_phone", "managed_by_id", "managed_by_name", "project_ids",
            "notes", "confirmed_at", "agreement_ends_at", "next_follow_up_at",
        ]
        extra_kwargs = {
            "amount": {"min_value": 0}, "estimated_value": {"min_value": 0}, "notes": {"max_length": 5000},
            "in_kind_description": {"max_length": 5000},
        }

    def validate_sponsor_name(self, name):
        return " ".join(name.split())

    def validate_managed_by_name(self, name):
        return " ".join(name.split())

    def validate_types(self, types):
        return [kind for kind in SponsorshipType.values if kind in types]  # each once, always in the same order

    def validate_status(self, status):
        if status == SponsorshipStatus.DECLINED and getattr(self.instance, "status", None) != status:
            raise serializers.ValidationError(_("This status is no longer used: choose “Ended”."))
        return status

    def validate(self, attrs):
        def value(name, default=None):
            return attrs[name] if name in attrs else getattr(self.instance, name, default)

        types = value("types", [])
        # A value never repeats the other: that is what keeps the totals right.
        if value("amount") and SponsorshipType.FINANCES not in types:
            raise serializers.ValidationError({"amount": _("An amount of money goes with the type “Finances”: add it.")})
        if value("estimated_value") and types == [SponsorshipType.FINANCES]:
            raise serializers.ValidationError({"estimated_value": _(
                "The estimated value is for what is not money: the money goes in the amount only."
            )})
        if attrs.get("managed_by") is not None:
            attrs["managed_by_name"] = ""
        elif attrs.get("managed_by_name"):
            attrs["managed_by"] = None

        status = value("status", SponsorshipStatus.PROSPECT)
        if status not in sponsors.AGREED:
            attrs["confirmed_at"] = None  # nothing is agreed (yet)
        elif value("confirmed_at") is None and status != SponsorshipStatus.ENDED:
            attrs["confirmed_at"] = timezone.localdate()
        confirmed, ends = value("confirmed_at"), value("agreement_ends_at")
        if confirmed is not None and ends is not None and ends < confirmed:
            raise serializers.ValidationError(
                {"agreement_ends_at": _("The agreement cannot end before the day it was confirmed.")}
            )
        return attrs


class AgreementCreateSerializer(serializers.Serializer):
    title = serializers.CharField(max_length=255)
    link = drive_link()


class SponsorLinkWriteSerializer(serializers.Serializer):
    kind = serializers.ChoiceField(choices=sponsors.LINK_KINDS)
    id = serializers.IntegerField(min_value=1)
    linked = serializers.BooleanField(help_text="False: it does not come from this sponsor after all.")


# --- Totals ---


class SponsorAmountsSerializer(serializers.Serializer):
    """In one currency: two currencies are never added up."""

    currency = serializers.ChoiceField(choices=Currency.choices)
    agreed = serializers.DecimalField(**MONEY, help_text="Confirmed, received and ended.")
    in_hand = serializers.DecimalField(**MONEY, help_text="Among it, what was received.")
    expected = serializers.DecimalField(**MONEY, help_text="Still under discussion: not agreed.")


class SponsorPackTotalSerializer(serializers.Serializer):
    pack = serializers.CharField(allow_null=True, help_text="Null: the sponsors without a pack.")
    count = serializers.IntegerField()
    amounts = SponsorAmountsSerializer(many=True)


class SponsorTypeTotalSerializer(serializers.Serializer):
    type = serializers.CharField(allow_null=True, help_text=(
        "A type; 'several': the value of what is not money, of the sponsors that give several other things; null: "
        "the type is not said."
    ))
    count = serializers.IntegerField(help_text="The sponsors that give it: one with two types is in both.")
    amounts = SponsorAmountsSerializer(many=True)


class SponsorshipSummarySerializer(serializers.Serializer):
    """The sponsors the viewer sees, with the filters of the list. The amounts are empty for those who do not see
    them. The packs, like the types, add up to `amounts`."""

    can_manage = serializers.BooleanField()
    count = serializers.IntegerField()
    agreed_count = serializers.IntegerField(help_text="Confirmed, received and ended.")
    by_status = serializers.DictField(child=serializers.IntegerField(), help_text="How many sponsors at each stage.")
    amounts = SponsorAmountsSerializer(many=True)
    by_pack = SponsorPackTotalSerializer(many=True)
    by_type = SponsorTypeTotalSerializer(many=True)


