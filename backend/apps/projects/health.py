"""
The state of a project, as in the team's Figma (decision D-022): in preparation, on track, at risk, on hold or
completed. An active project is at risk once one of its tasks is late or blocked, or when its validated tasks lag
more than BEHIND_POINTS behind the share of its calendar gone.
"""

from django.db.models import Count, IntegerField, OuterRef, Q, Subquery, TextChoices, Value
from django.db.models.functions import Coalesce
from django.utils.translation import pgettext_lazy

from apps.tasks.models import OPEN_STATUSES, BlockerStatus, Task

from .models import ProjectStatus

BEHIND_POINTS = 15


class ProjectHealth(TextChoices):
    # Context: the state of a project (French le projet: masculine; Arabic المشروع: masculine).
    PLANNING = "planning", pgettext_lazy("project health", "In preparation")
    ON_TRACK = "on_track", pgettext_lazy("project health", "On track")
    AT_RISK = "at_risk", pgettext_lazy("project health", "At risk")
    ON_HOLD = "on_hold", pgettext_lazy("project health", "On hold")
    COMPLETED = "completed", pgettext_lazy("project health", "Completed")


def project_scope_q():
    """Correlated scope filter matching a project's own records plus those of its child Parts."""
    return Q(project_id=OuterRef("pk")) | Q(project__parent_project_id=OuterRef("pk"))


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


def overdue_count(today):
    """An annotation: the project's (and, for Programs, child Parts') open tasks past their due date,
    except those a validated blocker freezes."""
    return scoped_count_subquery(
        Task.objects.filter(
            project_scope_q(),
            status__in=OPEN_STATUSES,
            due_date__lt=today,
        ).exclude(blockers__status=BlockerStatus.VALIDATED)
    )


def project_health(project, today):
    """`project` annotated by the list (tasks_total, tasks_done, tasks_blocked, tasks_overdue)."""
    if project.status == ProjectStatus.PLANNED:
        return ProjectHealth.PLANNING
    if project.status == ProjectStatus.ON_HOLD:
        return ProjectHealth.ON_HOLD
    if project.status == ProjectStatus.COMPLETED:
        return ProjectHealth.COMPLETED
    if getattr(project, "tasks_overdue", 0) or getattr(project, "tasks_blocked", 0):
        return ProjectHealth.AT_RISK
    total, done = getattr(project, "tasks_total", 0), getattr(project, "tasks_done", 0)
    start, end = project.start_date, project.end_date
    if total and start and end and start < today and start < end:
        gone = min(100, (today - start).days * 100 / (end - start).days)
        if done * 100 / total + BEHIND_POINTS < gone:
            return ProjectHealth.AT_RISK
    return ProjectHealth.ON_TRACK
