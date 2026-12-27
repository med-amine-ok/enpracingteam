"""
One budget plan per season (decided with the user on 26/12/2026).

- The plan of a season is its budget blocks, one per code (`fs_ic_ev`, `mate_rov`), and their lines.
- The page opens on the current season (`Season.is_active`). The seasons before it are read-only for everybody.
- The club admins start the plan of the current season or of a later one, empty or copied from another season,
  as long as it has no line yet. Nothing fills a plan on its own: neither the seeds nor a migration.
"""
from __future__ import annotations

from django.db import transaction
from django.db.models import Count, Q, QuerySet

from apps.finance.models import BudgetBlock, BudgetBlockCode, BudgetItem, BudgetSponsorshipStatus
from apps.finance.services.status_normalizer import STATUS_LABELS
from apps.projects.models import Project
from apps.task_management.models import Season

# A new plan starts with these two blocks, in this order. `project_prefix`: the code of their usual project.
BLOCKS = {
    BudgetBlockCode.FS_IC_EV: {"name": "Formula Student IC + EV", "position": 1, "project_prefix": "fs-"},
    BudgetBlockCode.MATE_ROV: {"name": "MATE ROV Pioneer", "position": 2, "project_prefix": "rov-"},
}
COPIED_BLOCK_FIELDS = (
    "name", "position", "contingency_rate", "contingency_category", "contingency_label", "contingency_description",
    "contingency_priority",
)
COPIED_ITEM_FIELDS = (
    "sub_block", "position", "category", "name", "description", "quantity", "unit_price", "delivery_fee",
    "supplier", "supplier_ref_id", "priority", "photo_url", "notes",
)


class PlanNotEmpty(Exception):
    """The season's plan has lines: it can be neither started again nor covered by a copy."""


def season_label(year: int) -> str:
    """The season that ends in `year`: 2027 is "2026-2027"."""
    return f"{year - 1}-{year}"


def current_season() -> Season | None:
    return Season.objects.filter(is_active=True).first() or Season.objects.first()


def is_past(season: Season, current: Season | None = None) -> bool:
    current = current or current_season()
    return current is not None and season.year < current.year


def next_season_year() -> int | None:
    """The year of the season after the current one, when it does not exist yet."""
    current = Season.objects.filter(is_active=True).first()
    if current is None or Season.objects.filter(year=current.year + 1).exists():
        return None
    return current.year + 1


def season_named(label: str) -> Season:
    """The season called `label` ("2025-2026"), created, not current, if it does not exist."""
    season = Season.objects.filter(label=label).first()
    if season is None:
        season = Season.objects.create(code=f"s{label}", year=int(label[-4:]), label=label)
    return season


def with_line_counts(seasons: QuerySet[Season], allowed_block_ids: set[int] | None = None) -> QuerySet[Season]:
    """The seasons with their number of plan lines, among the blocks the viewer sees."""
    seen = Q() if allowed_block_ids is None else Q(budget_blocks__in=allowed_block_ids)
    return seasons.annotate(line_count=Count("budget_blocks__items", filter=seen, distinct=True))


def seasons_to_start() -> list[Season]:
    """The current season and the later ones whose plan has no line."""
    current = Season.objects.filter(is_active=True).first()
    if current is None:
        return []
    seasons = with_line_counts(Season.objects.filter(year__gte=current.year)).filter(line_count=0)
    return list(seasons.order_by("year", "id"))


def suggested_projects(season: Season | None) -> dict[str, int | None]:
    """The project of each block: the one it has, else the season's main project of that kind."""
    if season is None:
        return {code.value: None for code in BLOCKS}
    linked = dict(season.budget_blocks.values_list("code", "project_id"))
    main = Project.objects.filter(season=season, parent_project__isnull=True).order_by("id")
    return {
        code.value: linked.get(code.value)
        or main.filter(code__startswith=spec["project_prefix"]).values_list("pk", flat=True).first()
        for code, spec in BLOCKS.items()
    }


def create_missing_blocks(season: Season, projects: dict[str, Project | None]) -> int:
    """The empty blocks the season's plan does not have yet. Returns how many were created."""
    return sum(
        BudgetBlock.objects.get_or_create(
            season=season,
            code=code,
            defaults={"name": spec["name"], "position": spec["position"], "project": projects.get(code.value)},
        )[1]
        for code, spec in BLOCKS.items()
    )


@transaction.atomic
def start_plan(season: Season | None, *, copy_from: Season | None = None, projects: dict[str, Project | None]) -> Season:
    """
    Start the plan of `season` (None: the season after the current one, created here), empty or copied.
    `projects`: the project of each block, by block code.
    """
    if season is None:
        season = season_named(season_label(next_season_year()))
    season = Season.objects.select_for_update().get(pk=season.pk)  # two admins at once: one after the other
    if BudgetItem.objects.filter(block__season=season).exists():
        raise PlanNotEmpty
    create_missing_blocks(season, projects)
    blocks = {block.code: block for block in BudgetBlock.objects.filter(season=season).select_related("project")}
    for code, project in projects.items():
        if blocks[code].project_id != (project.pk if project else None):
            blocks[code].project = project
            blocks[code].save(update_fields=["project", "updated_at"])
    if copy_from is not None:
        for source in BudgetBlock.objects.filter(season=copy_from).select_related("project"):
            if source.code in blocks:
                _copy_block(source, blocks[source.code])
    return season


def _copy_block(source: BudgetBlock, target: BudgetBlock) -> None:
    """
    The lines with their quantities and prices. The funding starts again ("unsecured"): the sponsors are to be
    found every season. The stored photos stay with the old line, which may delete its file; the links are copied.
    """
    for name in COPIED_BLOCK_FIELDS:
        setattr(target, name, getattr(source, name))
    target.contingency_status = BudgetSponsorshipStatus.UNSECURED
    target.save()

    projects: dict[int | None, Project | None] = {None: target.project}
    items = []
    for item in source.items.select_related("project"):
        if item.project_id not in projects:
            projects[item.project_id] = _same_project(item.project, target)
        copy = BudgetItem(
            block=target,
            project=projects[item.project_id],
            status=BudgetSponsorshipStatus.UNSECURED,
            status_raw=STATUS_LABELS.get(BudgetSponsorshipStatus.UNSECURED, ""),
            **{name: getattr(item, name) for name in COPIED_ITEM_FIELDS},
        )
        copy.total_cost = BudgetItem.compute_total(copy.quantity, copy.unit_price, copy.delivery_fee)
        items.append(copy)
    BudgetItem.objects.bulk_create(items)


def _same_project(project: Project, target: BudgetBlock) -> Project | None:
    """A line of the EV car goes to the EV car of the new season: the part of the block's project with the same
    unit; else to the block's project. A project that already belongs to the new season is kept."""
    if project.season_id == target.season_id or target.project is None:
        return project if project.season_id == target.season_id else None
    if project.parent_project_id is not None:
        part = target.project.sub_projects.filter(org_unit_id=project.org_unit_id).first()
        if part is not None:
            return part
    return target.project
