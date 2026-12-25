"""
The state of a project, as in the team's Figma (decision D-022): in preparation, on track, at risk, on hold or
completed. An active project is at risk once one of its deliverables is late or blocked, or when its official progress
(apps/task_management/services/progress.py) lags more than BEHIND_POINTS behind the share of its calendar gone.
"""

from django.db.models import Count, IntegerField, OuterRef, Q, Subquery, TextChoices, Value
from django.db.models.functions import Coalesce
from django.utils.translation import pgettext_lazy

from apps.task_management.models import DeliverableStatus
from apps.task_management.services import figures

from .models import ProjectStatus

BEHIND_POINTS = 15


class ProjectHealth(TextChoices):
    # Context: the state of a project (French le projet: masculine; Arabic المشروع: masculine).
    PLANNING = "planning", pgettext_lazy("project health", "In preparation")
    ON_TRACK = "on_track", pgettext_lazy("project health", "On track")
    AT_RISK = "at_risk", pgettext_lazy("project health", "At risk")
    ON_HOLD = "on_hold", pgettext_lazy("project health", "On hold")
    COMPLETED = "completed", pgettext_lazy("project health", "Completed")


def project_scope_q(prefix=""):
    """Correlated scope filter matching a project's own records plus those of its child Parts.
    `prefix`: the path to the record that holds the project, such as "work_order__"."""
    return Q(**{f"{prefix}project_id": OuterRef("pk")}) | Q(**{f"{prefix}project__parent_project_id": OuterRef("pk")})


def scoped_count_subquery(qs, field="pk"):
    """Scalar count subquery collapsed to a single row via constant grouping (avoids multi-row SQL errors
    and Cartesian JOIN multiplication when rolling up child Parts into a Program)."""
    sub = (
        qs.order_by()
        .annotate(_grp=Value(1))
        .values("_grp")
        .annotate(_cnt=Count(field, distinct=True))
        .values("_cnt")[:1]
    )
    return Coalesce(Subquery(sub, output_field=IntegerField()), 0)


def deliverable_counts(today):
    """Annotations: the official deliverables of the project's work orders (and, for Programs, of its child Parts')."""
    deliverables = figures.official_deliverables().filter(project_scope_q("work_order__"))
    return {
        "deliverables_total": scoped_count_subquery(deliverables),
        "deliverables_done": scoped_count_subquery(deliverables.filter(status=DeliverableStatus.VALIDATED)),
        "deliverables_blocked": scoped_count_subquery(figures.blocked(deliverables)),
        "deliverables_overdue": scoped_count_subquery(figures.overdue(deliverables, today)),
    }


def project_health(project, today, progress):
    """`project` annotated with deliverable_counts; `progress`: its official progress in %, None when nothing is
    planned yet."""
    if project.status == ProjectStatus.PLANNED:
        return ProjectHealth.PLANNING
    if project.status == ProjectStatus.ON_HOLD:
        return ProjectHealth.ON_HOLD
    if project.status == ProjectStatus.COMPLETED:
        return ProjectHealth.COMPLETED
    if project.deliverables_overdue or project.deliverables_blocked:
        return ProjectHealth.AT_RISK
    start, end = project.start_date, project.end_date
    if progress is not None and start and end and start < today and start < end:
        gone = min(100, (today - start).days * 100 / (end - start).days)
        if float(progress) + BEHIND_POINTS < gone:
            return ProjectHealth.AT_RISK
    return ProjectHealth.ON_TRACK
