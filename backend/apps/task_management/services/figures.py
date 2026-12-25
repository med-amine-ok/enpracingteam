"""The official Deliverables as the other modules count them (projects, org chart, team dashboard, reports), so that
every page gives the same figures. Nothing here is confidential: no budget, weight or quality mark."""

from django.db.models import Q
from django.db.models.functions import Coalesce

from ..models import NOT_OFFICIAL, Deliverable, DeliverableStatus, ExecutionState
from .progress import official_work_orders

CLOSED = (DeliverableStatus.VALIDATED, DeliverableStatus.CANCELLED)
# Handed in: a deadline that passes during the review is not the team's delay (as on My work).
DELIVERED = (DeliverableStatus.SUBMITTED, *CLOSED)


def official_deliverables():
    """Neither cancelled nor only proposed, in a Work Order that is not either. `deadline`: the one in force."""
    return (
        Deliverable.objects.filter(work_order__in=official_work_orders())
        .exclude(status=DeliverableStatus.CANCELLED)
        .exclude(proposal_status__in=NOT_OFFICIAL)
        .annotate(deadline=Coalesce("effective_deadline", "original_deadline"))
    )


def not_done(deliverables):
    return deliverables.exclude(status__in=CLOSED)


def overdue(deliverables, today):
    return deliverables.exclude(status__in=DELIVERED).filter(deadline__lt=today)


def blocked(deliverables):
    """Not finished, and an open blocker prevents some or all of the work."""
    return not_done(deliverables).filter(~Q(execution_state=ExecutionState.NORMAL))
