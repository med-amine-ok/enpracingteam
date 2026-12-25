"""Official progress, from the Deliverables' sliders up to the Season (specification §6). Progress is not points.

- Work Order: Σ wᵢ·Pᵢ / Σ wᵢ over its active Deliverables (their budget shares).
- Department: Σ B·P / Σ B over its Work Orders (their point budgets).
- Project: plain average of its participating Departments. Season: plain average of its Projects.
A level with nothing under it yet has no progress (None, shown as "planning"), and is left out of the average
above it."""

from collections import defaultdict

from ..models import DeliverableStatus, NOT_OFFICIAL, ProjectDepartment, WorkOrder, WorkOrderStatus
from .formulas import plain_average, weighted_average


def official_work_orders():
    return WorkOrder.objects.exclude(proposal_status__in=NOT_OFFICIAL).exclude(status=WorkOrderStatus.CANCELLED)


def work_order_progress(work_order, deliverables=None):
    deliverables = work_order.deliverables.all() if deliverables is None else deliverables
    return weighted_average(
        (deliverable.weight, deliverable.progress) for deliverable in deliverables
        if deliverable.status != DeliverableStatus.CANCELLED and deliverable.proposal_status not in NOT_OFFICIAL
    )


def department_progress(work_orders):
    """`work_orders`: the department's Work Orders, their Deliverables prefetched."""
    return weighted_average((work_order.budget_tier, work_order_progress(work_order)) for work_order in work_orders)


def loaded(queryset):
    return queryset.prefetch_related("deliverables")


class ProgressData:
    """What the progress of these projects is made of, read in a few queries however many they are."""

    def __init__(self, projects):
        from apps.projects.models import Project, ProjectHierarchyRole

        projects = list(projects)
        self.children = defaultdict(list)
        programs = [project.pk for project in projects if project.hierarchy_role == ProjectHierarchyRole.PROGRAM]
        for child in Project.objects.filter(parent_project__in=programs).order_by("id"):
            self.children[child.parent_project_id].append(child)
        ids = {project.pk for project in projects} | {
            child.pk for children in self.children.values() for child in children
        }
        # project id -> department id -> its Work Orders
        self.work_orders = defaultdict(lambda: defaultdict(list))
        for work_order in loaded(official_work_orders().filter(project__in=ids)):
            self.work_orders[work_order.project_id][work_order.department_id].append(work_order)
        self.departments = defaultdict(list)
        for project_id, unit_id in ProjectDepartment.objects.filter(project__in=ids).values_list(
            "project_id", "org_unit_id"
        ):
            self.departments[project_id].append(unit_id)


def project_progress(project, data=None):
    """Equal-weighted average of participating Departments (§6.3). For a Program holding
    child Parts (e.g. fs-2027 -> ic-2027, ev-2027), rolls up equal-weighted progress across
    its child Parts (and any direct WorkOrders on the Program itself) and aggregates their
    department breakdowns. Programs without Parts (e.g. rov-2027) execute directly.
    `data`: a ProgressData that holds the project, when several are read together."""
    data = data or ProgressData([project])
    work_orders, departments = data.work_orders[project.pk], data.departments[project.pk]
    children = data.children[project.pk]
    if not children:
        by_department = {pk: department_progress(work_orders.get(pk, [])) for pk in departments}
        return plain_average(by_department.values()), by_department

    child_values = []
    dept_values = defaultdict(list)
    direct = {pk: department_progress(work_orders.get(pk, [])) for pk in {*departments, *work_orders}}
    for value, by_department in [
        *(project_progress(child, data) for child in children),
        (plain_average(direct.values()), direct),
    ]:
        child_values.append(value)
        for dept_id, dept_value in by_department.items():
            dept_values[dept_id].append(dept_value)
    return plain_average(child_values), {pk: plain_average(values) for pk, values in dept_values.items()}


def projects_progress(projects):
    """{project id: its official progress, None when nothing is planned yet}."""
    projects = list(projects)
    data = ProgressData(projects)
    return {project.pk: project_progress(project, data)[0] for project in projects}


def executable_season_projects(season):
    """Executable projects in `season`: excludes ONLY Programs that have child Parts
    (so fs-2027 is never double-counted alongside ic-2027 & ev-2027, while self-contained
    Programs with 0 Parts such as rov-2027 ARE included)."""
    from apps.projects.models import ProjectHierarchyRole

    return season.projects.exclude(
        hierarchy_role=ProjectHierarchyRole.PROGRAM,
        sub_projects__isnull=False,
    ).distinct()


def season_progress(season):
    """Equal-weighted average of executable projects in the season (§6.4)."""
    executable = executable_season_projects(season)
    by_project = {project.pk: project_progress(project)[0] for project in executable}
    return plain_average(by_project.values()), by_project
