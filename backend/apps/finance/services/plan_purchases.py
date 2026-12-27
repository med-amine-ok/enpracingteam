"""
The purchases of each line of the budget plan (decided with the user on 27/12/2026, step 2 of the budget): what was
planned, ordered, paid, and what is left.

- ordered: the total in dinars of the orders in progress of the line's purchase requests;
- paid: their expenses that are not voided. An order becomes its expense when it is delivered
  (apps/finance/budgets.py): its amount then goes from ordered to paid, and is never in both;
- left = planned - ordered - paid. Below zero, the line costs more than planned.

A request not ordered yet, or ordered without a price, is shown on its line and counts for nothing. A purchase
request is on one line at most. The expenses entered by hand are on no line.
"""

from datetime import datetime, time
from decimal import Decimal

from django.db.models import Prefetch, Q
from django.utils import timezone

from apps.finance.models import BudgetItem, Expense
from apps.finance.services.plan_seasons import season_label
from apps.finance.years import fiscal_year_bounds
from apps.purchasing.models import PurchaseOrder, PurchaseRequest, PurchaseStatus

ZERO = Decimal("0.00")

ORDERS = Prefetch(
    "orders",
    queryset=PurchaseOrder.objects.exclude(status=PurchaseStatus.ANNULE).prefetch_related(
        Prefetch("expenses", queryset=Expense.objects.filter(is_voided=False))
    ),
)


def alive():
    """The purchase requests that were not cancelled, with their part, their order and its expense."""
    return PurchaseRequest.objects.exclude(status=PurchaseStatus.ANNULE).select_related("part").prefetch_related(ORDERS)


def with_purchases(items):
    """`items` (lines of the plan), each with its purchases that were not cancelled."""
    return items.prefetch_related(Prefetch("purchase_requests", queryset=alive().order_by("id")))


def amounts_of(purchase):
    """(ordered, paid, priced) of a request of alive(): `priced` is False when it is ordered or delivered without
    a price, so that its cost is not known."""
    ordered, paid, priced = ZERO, ZERO, True
    for order in purchase.orders.all():
        paid += sum((expense.amount for expense in order.expenses.all()), ZERO)
        if order.total_price_dzd is None:
            priced = False
        elif order.status == PurchaseStatus.EN_COMMANDE:
            ordered += order.total_price_dzd
    return ordered, paid, priced


def figures(item):
    """The ordered, paid and left amounts of a line, and its purchases."""
    ordered = paid = ZERO
    purchases = []
    for purchase in item.purchase_requests.all():
        ordered_now, paid_now, priced = amounts_of(purchase)
        ordered, paid = ordered + ordered_now, paid + paid_now
        purchases.append({
            "id": purchase.pk, "part": purchase.part.name, "quantity": purchase.quantity, "status": purchase.status,
            "ordered": ordered_now, "paid": paid_now, "priced": priced,
        })
    return {"ordered": ordered, "paid": paid, "left": item.total_cost - ordered - paid, "purchases": purchases}


def has_purchases(item):
    return item.purchase_requests.exclude(status=PurchaseStatus.ANNULE).exists()


def without_line(season, unit_ids=None):
    """The purchases of the season (ordered, else asked for, during its budget year) that are on no line of the
    plan; those of `unit_ids` only when given."""
    first, last = fiscal_year_bounds(season_label(season.year))
    zone = timezone.get_current_timezone()
    asked = (datetime.combine(first, time.min, zone), datetime.combine(last, time.max, zone))
    placed = PurchaseOrder.objects.exclude(status=PurchaseStatus.ANNULE).filter(ordered_at__isnull=False)
    found = alive().filter(budget_item__isnull=True).filter(
        Q(pk__in=placed.filter(ordered_at__range=(first, last)).values("purchase_request_id"))
        | (Q(created_at__range=asked) & ~Q(pk__in=placed.values("purchase_request_id")))
    )
    if unit_ids is not None:
        found = found.filter(
            Q(org_unit_id__in=unit_ids) | Q(org_unit__isnull=True, subsystem__org_unit_id__in=unit_ids)
        )
    return found.order_by("-id")


def lines_to_choose(season, blocks=None):
    """The lines a purchase may be put on: those of `season`'s plan and of the later ones, in `blocks` when given."""
    items = BudgetItem.objects.filter(block__season__year__gte=season.year).select_related("block__season", "block__project")
    if blocks is not None:
        items = items.filter(block_id__in=blocks)
    return items.order_by("block__season__year", "block__position", "position", "id")
