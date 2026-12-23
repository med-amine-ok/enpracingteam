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


def project_progress(project):
    """Equal-weighted average of participating Departments (§6.3). For a Program holding
    child Parts (e.g. fs-2027 -> ic-2027, ev-2027), rolls up equal-weighted progress across
    its child Parts (and any direct WorkOrders on the Program itself) and aggregates their
    department breakdowns. Programs without Parts (e.g. rov-2027) execute directly."""
    from apps.projects.models import Project, ProjectHierarchyRole

    if getattr(project, "hierarchy_role", None) == ProjectHierarchyRole.PROGRAM:
        children = list(Project.objects.filter(parent_project=project).order_by("id"))
        if children:
            child_values = []
            dept_values = defaultdict(list)
            for child in children:
                c_val, c_depts = project_progress(child)
                child_values.append(c_val)
                for dept_id, dept_val in c_depts.items():
                    if dept_val is not None:
                        dept_values[dept_id].append(dept_val)
                    else:
                        dept_values.setdefault(dept_id, [])

            direct_wos = list(loaded(official_work_orders().filter(project=project)))
            direct_depts = set(
                ProjectDepartment.objects.filter(project=project).values_list("org_unit_id", flat=True)
            )
            if direct_wos or direct_depts:
                by_direct_dept = defaultdict(list)
                for wo in direct_wos:
                    by_direct_dept[wo.department_id].append(wo)
                direct_dept_vals = []
                for dept_id in direct_depts | set(by_direct_dept.keys()):
                    d_val = department_progress(by_direct_dept.get(dept_id, []))
                    direct_dept_vals.append(d_val)
                    if d_val is not None:
                        dept_values[dept_id].append(d_val)
                    else:
                        dept_values.setdefault(dept_id, [])
                direct_val = plain_average(direct_dept_vals)
                if direct_val is not None:
                    child_values.append(direct_val)

            by_department = {pk: plain_average(vals) for pk, vals in dept_values.items()}
            return plain_average(child_values), by_department

    work_orders = defaultdict(list)
    for work_order in loaded(official_work_orders().filter(project=project)):
        work_orders[work_order.department_id].append(work_order)
    departments = ProjectDepartment.objects.filter(project=project).values_list("org_unit_id", flat=True)
    by_department = {pk: department_progress(work_orders.get(pk, [])) for pk in departments}
    return plain_average(by_department.values()), by_department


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
