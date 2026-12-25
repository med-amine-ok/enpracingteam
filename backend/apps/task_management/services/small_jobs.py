"""Small jobs: a Work Order with one Deliverable, made in one step. A Head's starts at once; anybody else's is a
proposal, which becomes the same thing when a Head approves it. All of it is done, or nothing is."""

from decimal import Decimal

from django.db import transaction
from django.utils.translation import gettext as _

from ..models import Action, EntityType, Season, SmallJob, WorkOrder
from . import deliverables, work_orders
from .activity import log, plain
from .common import refuse

DEFAULT_BUDGET = 1
TERMS = ("person", "start_date", "deadline", "acceptance_criteria")


def split(data):
    """The Work Order's own fields, and the terms of its only Deliverable."""
    data = dict(data)
    terms = {name: data.pop(name) for name in TERMS if name in data}
    return data, terms


def values(terms):
    """The terms as the history keeps them."""
    out = {name: terms[name] for name in TERMS if name in terms}
    if out.get("person") is not None:
        out["person"] = out["person"].pk
    return plain(out)


def terms_of(job):
    return {name: getattr(job, name) for name in TERMS}


def check(terms):
    if terms["person"] is None:
        refuse(_("Choose the person."), "person")
    if not terms["person"].is_active:
        refuse(_("This person's account is not active."), "person")
    if terms["start_date"] is None:
        refuse(_("Give the start date."), "start_date")
    if terms["deadline"] is None:
        refuse(_("Give the deadline."), "deadline")
    if not (terms["acceptance_criteria"] or "").strip():
        refuse(_("Say when it is done."), "acceptance_criteria")
    if terms["deadline"] < terms["start_date"]:
        refuse(_("The deadline cannot be before the start date."), "deadline")


def check_project(actor, department, project):
    if project is None:
        refuse(_("Choose the project."), "project")
    work_orders._validate_department_for_project(actor, department, project)


def current_season():
    season = Season.objects.filter(is_active=True).first()
    if season is None:
        refuse(_("There is no current season: a club admin sets it first."))
    return season


def pending(work_order):
    """The terms kept with a proposal, or None: not a small job, or already approved."""
    if work_order.is_official:
        return None
    return getattr(work_order, "small_job", None)


def submit(access, data):
    """Official at once for a Head of the department, a proposal for anybody else."""
    department = data["department"]
    budget_tier = data.pop("budget_tier", None)
    if access.heads(department.pk):
        return create(access.user, data, budget_tier=budget_tier if access.sees_budget(department.pk) else None)
    return propose(access.user, data)


@transaction.atomic
def create(actor, data, *, budget_tier=None):
    fields, terms = split(data)
    check(terms)
    check_project(actor, fields["department"], fields.get("project"))
    work_order = work_orders.create(
        actor, {**fields, "season": current_season(), "budget_tier": budget_tier or DEFAULT_BUDGET}
    )
    return start(actor, work_order, terms)


@transaction.atomic
def propose(actor, data):
    """The Head is told of the proposal; the person is told only once it is approved."""
    fields, terms = split(data)
    check(terms)
    check_project(actor, fields["department"], fields.get("project"))
    work_order = work_orders.propose(actor, {**fields, "season": current_season()})
    SmallJob.objects.create(work_order=work_order, **terms)
    keep_original(work_order, terms)
    return work_order


def keep_original(work_order, terms):
    work_order.proposal_original = {**work_order.proposal_original, **values(terms)}
    work_order.save(update_fields=["proposal_original"])


@transaction.atomic
def update(actor, work_order, data, terms, *, reason=""):
    """Before the decision: by the Head, or by the author, who also corrects a rejected one."""
    work_order = WorkOrder.objects.select_for_update(of=("self",)).select_related("department").get(pk=work_order.pk)
    if pending(work_order) is None:
        refuse(_("This small job is already approved: change its Deliverable."))
    if "project" in data:
        check_project(actor, work_order.department, data["project"])
    work_order = work_orders.update(actor, work_order, data, reason=reason)
    job = SmallJob.objects.get(work_order=work_order)
    before = terms_of(job)
    after = {**before, **terms}
    if before != after:
        check(after)
        for name, value in after.items():
            setattr(job, name, value)
        job.save()
        old, new = values(before), values(after)
        changed = [name for name in TERMS if old[name] != new[name]]
        log(EntityType.WORK_ORDER, work_order.pk, Action.UPDATED, actor, old={name: old[name] for name in changed},
            new={name: new[name] for name in changed}, reason=reason, work_order=work_order)
    return work_order


@transaction.atomic
def submit_proposal(actor, work_order):
    work_order = work_orders.submit_proposal(actor, work_order)
    keep_original(work_order, terms_of(work_order.small_job))
    return work_order


@transaction.atomic
def approve(actor, work_order, terms, *, budget_tier=None, note=""):
    """The Head's `terms` win over the proposed ones. Approved, made official and started in one step."""
    work_order = WorkOrder.objects.select_for_update(of=("self",)).select_related("department", "project").get(
        pk=work_order.pk
    )
    work_orders.decide_guard(actor, work_order)
    # Before the approval, which makes the department take part in the project.
    check_project(actor, work_order.department, work_order.project)
    job = work_order.small_job
    final = {**terms_of(job), **terms}
    check(final)
    # Who proposed it for themselves hears that it is theirs.
    work_order = work_orders.approve(actor, work_order, note, told=[final["person"]])
    for name, value in final.items():
        setattr(job, name, value)
    job.save()
    work_order = work_orders.update(actor, work_order, {"budget_tier": budget_tier or DEFAULT_BUDGET})
    return start(actor, work_order, final)


def start(actor, work_order, terms):
    """The only Deliverable, worth the whole Work Order, given to its person and ready to start."""
    deliverable = deliverables.create(actor, work_order, {
        "title": work_order.title, "description": work_order.description,
        "acceptance_criteria": terms["acceptance_criteria"], "start_date": terms["start_date"],
        "original_deadline": terms["deadline"],
    }, [terms["person"]])
    deliverables.set_weights(actor, work_order, {deliverable.pk: Decimal("100")})
    return work_orders.activate(actor, work_order, told=[terms["person"]])
