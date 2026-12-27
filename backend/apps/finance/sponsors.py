"""
The sponsors: how they are searched, what they are worth, what they gave (decided with the user on 27/12/2026).

What a sponsor gives is worth its money (`amount`) + the estimated value of the rest (`estimated_value`), in its
currency. Never counted twice:

- the money goes with "finances", the rest with the other type given; with several of them, in a line of its own
  ("several"), so that the types add up to the total;
- two currencies are never added up;
- an equipment item, a stock entry or a line of the budget plan has one sponsor at most, and is only a mention: it
  changes neither the value of the sponsor nor the cost of the line.
"""

from collections import defaultdict
from datetime import timedelta
from decimal import Decimal

from django.db.models import Case, F, IntegerField, Q, Value, When
from django.db.models.functions import Coalesce, Lower
from django.utils import timezone

from apps.equipment.models import Equipment, EquipmentStatus
from apps.inventory.models import StockMovement, StockMovementType

from .models import BudgetItem, SponsorPack, Sponsorship, SponsorshipStatus, SponsorshipType
from .services.plan_seasons import current_season
from .years import fiscal_year_bounds

ZERO = Decimal("0.00")
Status = SponsorshipStatus

# Where a sponsor stands: the money of the first ones is hoped for, that of the others was agreed.
EXPECTED = (Status.PROSPECT, Status.CONTACTED, Status.NEGOTIATING)
AGREED = (Status.CONFIRMED, Status.RECEIVED, Status.ENDED)
IN_HAND = (Status.RECEIVED, Status.ENDED)
# Those still followed: an ended or declined one is not reminded.
FOLLOWED = (*EXPECTED, Status.CONFIRMED, Status.RECEIVED)
# "declined" is kept for the sponsors saved with it, and not chosen any more.
CHOSEN = [status for status in Status.values if status != Status.DECLINED]

EXPIRING_DAYS = 60  # "ends soon" in the table
SEVERAL = "several"
ORDERINGS = (
    "sponsor_name", "status", "pack", "value", "confirmed_at", "agreement_ends_at", "next_follow_up_at", "managed_by",
    "updated_at",
)
# Sorting by the value would show who gives the most to those who may not see the amounts.
AMOUNT_ORDERINGS = ("value",)


def value_of():
    return Coalesce(F("amount"), Value(ZERO)) + Coalesce(F("estimated_value"), Value(ZERO))


def searched(sponsors, text):
    """The sponsors with every word of `text` in their name, what they give, their contact, who follows them."""
    for word in text.split():
        sponsors = sponsors.filter(
            Q(sponsor_name__icontains=word) | Q(in_kind_description__icontains=word) | Q(notes__icontains=word)
            | Q(managed_by__first_name__icontains=word) | Q(managed_by__last_name__icontains=word)
            | Q(managed_by_name__icontains=word) | Q(contact_name__icontains=word)
            | Q(contact_email__icontains=word) | Q(contact_phone__icontains=word)
        )
    return sponsors


def confirmed_in(sponsors, fiscal_year):
    return sponsors.filter(confirmed_at__range=fiscal_year_bounds(fiscal_year))


def needing_attention(sponsors, what, today=None):
    """`follow_up`: to contact again, today or before; `expiring`: whose agreement ends soon or ended without having
    been closed."""
    today = today or timezone.localdate()
    if what == "follow_up":
        return sponsors.filter(status__in=FOLLOWED, next_follow_up_at__lte=today)
    return sponsors.filter(
        status__in=FOLLOWED, agreement_ends_at__lte=today + timedelta(days=EXPIRING_DAYS)
    )


def ordered(sponsors, ordering):
    """Sorted by `ordering` ("-" before: the other way round), the empty ones last, then by name."""
    descending, name = ordering.startswith("-"), ordering.lstrip("-")
    if name == "value":
        # By currency first: 1 000 € and 1 000 DA are not worth the same.
        sponsors = sponsors.alias(order_value=value_of())
        columns = [F("order_value").desc() if descending else F("order_value").asc()]
        return sponsors.order_by("currency", *columns, Lower("sponsor_name"), "id")
    expression = {
        "sponsor_name": Lower("sponsor_name"),
        "status": Case(
            *[When(status=status, then=Value(rank)) for rank, status in enumerate(Status.values)],
            output_field=IntegerField(),
        ),
        "pack": F("pack__position"),
        "managed_by": Lower(Coalesce("managed_by__first_name", "managed_by_name")),
    }.get(name, F(name))
    column = expression.desc(nulls_last=True) if descending else expression.asc(nulls_last=True)
    return sponsors.order_by(column, Lower("sponsor_name"), "id")


def followed():
    """The sponsors still followed, for the reminders."""
    return Sponsorship.objects.filter(status__in=FOLLOWED).select_related("managed_by").order_by("id")


# --- Totals ---


class Amounts:
    """What some sponsors are worth, by currency: agreed (of which in hand) and still under discussion."""

    def __init__(self):
        self.by_currency = defaultdict(lambda: {"agreed": ZERO, "in_hand": ZERO, "expected": ZERO})

    def add(self, sponsor, value):
        if not value:
            return
        row = self.by_currency[sponsor.currency]
        if sponsor.status in AGREED:
            row["agreed"] += value
        if sponsor.status in IN_HAND:
            row["in_hand"] += value
        if sponsor.status in EXPECTED:
            row["expected"] += value

    def rows(self):
        # The dinars first, then the other currencies.
        order = sorted(self.by_currency, key=lambda currency: (currency != "DZD", currency))
        return [
            {"currency": currency, **self.by_currency[currency]}
            for currency in order if any(self.by_currency[currency].values())
        ]


def kind_of_the_rest(sponsor):
    """The type the estimated value goes with: the one given besides the money, "several", or None (not said)."""
    others = [kind for kind in sponsor.types if kind != SponsorshipType.FINANCES]
    if len(others) > 1:
        return SEVERAL
    return others[0] if others else None


def totals(sponsors):
    """The totals of `sponsors`, by stage, by pack and by type. Each table adds up to the same total."""
    everything = Amounts()
    stages = dict.fromkeys(Status.values, 0)
    packs = {code: {"count": 0, "amounts": Amounts()} for code in [*SponsorPack.objects.values_list("code", flat=True), None]}
    kinds = {kind: {"count": 0, "amounts": Amounts()} for kind in [*SponsorshipType.values, SEVERAL, None]}
    count = 0
    for sponsor in sponsors.select_related("pack"):
        count += 1
        stages[sponsor.status] += 1
        money, rest = sponsor.amount or ZERO, sponsor.estimated_value or ZERO
        everything.add(sponsor, money + rest)
        pack = packs[sponsor.pack.code if sponsor.pack else None]
        pack["count"] += 1
        pack["amounts"].add(sponsor, money + rest)
        for kind in sponsor.types or [None]:
            kinds[kind]["count"] += 1
        kinds[SponsorshipType.FINANCES]["amounts"].add(sponsor, money)
        kinds[kind_of_the_rest(sponsor)]["amounts"].add(sponsor, rest)

    def lines(groups, name):
        return [
            {name: key, "count": group["count"], "amounts": group["amounts"].rows()}
            for key, group in groups.items()
            # Always the packs and the types; the lines "several" and "not said" only when there is something in them.
            if key not in (None, SEVERAL) or group["count"] or group["amounts"].rows()
        ]

    return {
        "count": count,
        "agreed_count": sum(stages[status] for status in AGREED),
        "by_status": stages,
        "amounts": everything.rows(),
        "by_pack": lines(packs, "pack"),
        "by_type": lines(kinds, "type"),
    }


# --- What it gave, and what it pays for ---

EQUIPMENT, STOCK_ENTRY, BUDGET_LINE = "equipment", "stock_entry", "budget_line"
LINK_KINDS = (EQUIPMENT, STOCK_ENTRY, BUDGET_LINE)


def linkable(kind):
    """What may be said to come from a sponsor: an equipment item of the team; an entry of the stock that was
    neither bought nor put back by a member; a line of the plan of the current season or a later one."""
    if kind == EQUIPMENT:
        return Equipment.objects.exclude(status=EquipmentStatus.RETIRED)
    if kind == STOCK_ENTRY:
        return StockMovement.objects.filter(
            movement_type=StockMovementType.IN, related_purchase_order__isnull=True, handed_to__isnull=True
        ).select_related("stock_item__part")
    season = current_season()
    items = BudgetItem.objects.select_related("block__season")
    return items.filter(block__season__year__gte=season.year) if season is not None else items.none()


def linked(kind, sponsorship):
    """What is already linked to the sponsor, whatever became of it since (a retired item, a past season)."""
    if kind == EQUIPMENT:
        return sponsorship.equipment.order_by("name", "id")
    if kind == STOCK_ENTRY:
        return sponsorship.stock_entries.select_related("stock_item__part").order_by("-moved_at", "-id")
    return sponsorship.budget_items.select_related("block__season").order_by("-block__season__year", "position", "id")


def candidates(kind, text=""):
    """What may still be linked: without a sponsor, with every word of `text`; the first ones only."""
    found = linkable(kind).filter(sponsorship__isnull=True)
    for word in text.split():
        if kind == EQUIPMENT:
            found = found.filter(Q(name__icontains=word) | Q(reference__icontains=word))
        elif kind == STOCK_ENTRY:
            found = found.filter(Q(stock_item__part__name__icontains=word) | Q(notes__icontains=word))
        else:
            found = found.filter(Q(name__icontains=word) | Q(category__icontains=word))
    order = {EQUIPMENT: ("name", "id"), STOCK_ENTRY: ("-moved_at", "-id"), BUDGET_LINE: ("name", "id")}[kind]
    return found.order_by(*order)[:50]


def is_used(sponsorship):
    """Something points to it: an agreement, a gift, a line of the plan. It is then ended, not removed."""
    return any(
        related.exists()
        for related in (
            sponsorship.documents, sponsorship.equipment, sponsorship.stock_entries, sponsorship.budget_items,
        )
    )


def snapshot(sponsorship):
    """For the audit trail. The contact is a person: only whether there is one."""
    return {
        "sponsor_name": sponsorship.sponsor_name, "status": sponsorship.status, "types": list(sponsorship.types),
        "pack": sponsorship.pack.code if sponsorship.pack else None,
        "amount": None if sponsorship.amount is None else str(sponsorship.amount),
        "estimated_value": None if sponsorship.estimated_value is None else str(sponsorship.estimated_value),
        "currency": sponsorship.currency, "managed_by_id": sponsorship.managed_by_id,
        "managed_by_name": sponsorship.managed_by_name,
        "confirmed_at": sponsorship.confirmed_at.isoformat() if sponsorship.confirmed_at else None,
        "agreement_ends_at": sponsorship.agreement_ends_at.isoformat() if sponsorship.agreement_ends_at else None,
        "has_contact": bool(sponsorship.contact_name or sponsorship.contact_email or sponsorship.contact_phone),
    }


def visible_to(access):
    """All of them for those who follow the sponsors; for the others, those they are in charge of."""
    sponsors = Sponsorship.objects.all()
    return sponsors if access.can_manage_sponsors() else sponsors.filter(managed_by=access.viewer)
