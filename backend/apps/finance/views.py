"""
The finance API (knowledge base: PROJECTS/ERP/finance_design.md §10, decision D-011): the budgets with
their figures, the expenses (of the delivered orders, or entered by hand), the suppliers' invoices,
and the viewer's rights. Who may do what: access.py. The money of the budgets: budgets.py. The sponsors:
sponsor_views.py.
"""

from django.db import transaction
from django.db.models import Q
from django.utils import timezone
from django.utils.translation import gettext as _
from drf_spectacular.utils import OpenApiParameter, extend_schema, extend_schema_view
from rest_framework import mixins, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.purchasing.models import Invoice

from . import budgets as money
from .access import finance_access_for
from .models import Budget, Expense, ExpenseCategory, FinanceAuditLog
from .permissions import can_access_finance_plan
from .serializers import (
    BudgetChangeSerializer, BudgetDetailSerializer, BudgetSerializer, BudgetWriteSerializer, ExpenseImputeSerializer,
    ExpenseSerializer, ExpenseWriteSerializer, FinanceSummarySerializer, InvoiceWriteSerializer,
)
from .years import current_fiscal_year, fiscal_year_bounds, is_fiscal_year

EXPENSE_RELATIONS = (
    "budget__org_unit", "recorded_by", "invoice", "purchase_order__supplier", "purchase_order__purchase_request__part",
    "purchase_order__purchase_request__subsystem",
)
YEAR = OpenApiParameter("year", str, description="A budget year, such as 2026-2027 (default: the current one).")


def year_param(request, default=True):
    year = request.query_params.get("year") or (current_fiscal_year() if default else "")
    if year and not is_fiscal_year(year):
        raise ValidationError({"year": [_("A budget year is written as two following years, such as 2026-2027.")]})
    return year


def integer(params, name):
    value = params.get(name)
    if value and not value.isdigit():
        raise ValidationError({name: _("A number is expected.")})
    return int(value) if value else None


def require(allowed, message):
    if not allowed:
        raise PermissionDenied(message)


def audit(actor, action_name, entity_type, entity_id, *, before=None, after=None, reason=""):
    FinanceAuditLog.objects.create(
        actor=actor if getattr(actor, "is_authenticated", False) else None,
        action=action_name,
        entity_type=entity_type,
        entity_id=entity_id,
        before_json=before or {},
        after_json=after or {},
        reason=reason or "",
    )


def _budget_snapshot(budget):
    return {
        "org_unit_id": budget.org_unit_id,
        "fiscal_year": budget.fiscal_year,
        "allocated_amount": str(budget.allocated_amount),
        "notes": budget.notes,
    }


def _expense_snapshot(expense):
    return {
        "budget_id": expense.budget_id,
        "purchase_order_id": expense.purchase_order_id,
        "invoice_id": expense.invoice_id,
        "amount": str(expense.amount),
        "category": expense.category,
        "description": expense.description,
        "recorded_at": expense.recorded_at.isoformat() if expense.recorded_at else None,
        "is_voided": expense.is_voided,
    }


def require_manager(request):
    require(finance_access_for(request).can_manage(), _("Only the admins manage the club's money."))


class FinanceSummaryView(APIView):
    @extend_schema(
        summary="What the viewer may do with the club's money, and the key figures of a budget year",
        parameters=[YEAR], responses=FinanceSummarySerializer,
    )
    def get(self, request):
        access = finance_access_for(request)
        year = year_param(request)
        visible = []
        if access.can_see_budgets():
            visible = money.with_figures(access.visible_budgets(Budget.objects.filter(fiscal_year=year)))
        return Response(FinanceSummarySerializer({
            "fiscal_year": year,
            "can_manage": access.can_manage(),
            "can_see_all": access.can_see_all(),
            "can_see_budgets": access.can_see_budgets(),
            "can_see_plan": can_access_finance_plan(request),
            "can_see_sponsors": access.can_see_sponsors(),
            "can_manage_sponsors": access.can_manage_sponsors(),
            "budgets": len(visible),
            "over_budget": sum(1 for budget in visible if budget.is_over),
            "to_impute": (
                Expense.objects.filter(budget__isnull=True, is_voided=False).count()
                if access.can_see_all()
                else None
            ),
        }).data)


@extend_schema_view(
    list=extend_schema(summary="The budgets of a year the viewer sees, with their figures", parameters=[YEAR]),
    retrieve=extend_schema(
        summary="A budget with its expenses, its orders in progress and the budgets below it",
        responses=BudgetDetailSerializer,
    ),
    create=extend_schema(
        summary="A new budget for a unit and a year (admins)",
        request=BudgetWriteSerializer, responses={201: BudgetDetailSerializer},
    ),
    partial_update=extend_schema(
        summary="Change the allocated amount or the notes of a budget (admins)",
        request=BudgetChangeSerializer, responses=BudgetDetailSerializer,
    ),
)
class BudgetViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    serializer_class = BudgetSerializer
    http_method_names = ["get", "post", "patch", "head", "options"]

    def get_queryset(self):
        access = finance_access_for(self.request)
        budgets = Budget.objects.select_related("org_unit")
        if not access.can_see_budgets():
            return budgets.none()
        budgets = access.visible_budgets(budgets)
        if self.action == "list":
            budgets = budgets.filter(fiscal_year=year_param(self.request))
        return budgets.order_by("org_unit__name", "id")

    def list(self, request, *args, **kwargs):
        page = self.paginate_queryset(self.get_queryset())
        listed = BudgetSerializer(money.with_figures(page), many=True, context=self.get_serializer_context())
        return self.get_paginated_response(listed.data)

    def detail_response(self, budget, status=200):
        """The budget, with the budgets of every unit below it that year: seeing a unit's budget means
        seeing those below it (access.py)."""
        below = [pk for pk in budget.org_unit.descendant_ids() if pk != budget.org_unit_id]
        family = money.with_figures(
            Budget.objects.select_related("org_unit")
            .filter(Q(pk=budget.pk) | Q(org_unit_id__in=below, fiscal_year=budget.fiscal_year))
            .order_by("org_unit__name", "id")
        )
        budget = next(member for member in family if member.pk == budget.pk)
        budget.children = [member for member in family if member.pk != budget.pk]
        budget.with_children = {
            field: sum((getattr(member, field) for member in family), money.ZERO)
            for field in ("allocated_amount", "spent", "committed", "remaining")
        }
        budget.expense_list = (
            budget.expenses.filter(is_voided=False).select_related(*EXPENSE_RELATIONS).order_by("-recorded_at", "-id")
        )
        return Response(BudgetDetailSerializer(budget, context=self.get_serializer_context()).data, status=status)

    def retrieve(self, request, *args, **kwargs):
        return self.detail_response(self.get_object())

    def create(self, request, *args, **kwargs):
        require_manager(request)
        serializer = BudgetWriteSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            budget = serializer.save()
            audit(request.user, "budget_created", "Budget", budget.pk, after=_budget_snapshot(budget))
        return self.detail_response(budget, status=201)

    def partial_update(self, request, *args, **kwargs):
        require_manager(request)
        budget = self.get_object()
        before = _budget_snapshot(budget)
        serializer = BudgetChangeSerializer(budget, data=request.data, partial=True, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            budget = serializer.save()
            audit(
                request.user, "budget_updated", "Budget", budget.pk,
                before=before, after=_budget_snapshot(budget),
            )
        return self.detail_response(budget)


@extend_schema_view(
    list=extend_schema(
        summary="The expenses the viewer sees, the latest first",
        parameters=[
            YEAR,
            OpenApiParameter("unit", int, description="Only the expenses imputed to this unit's budget."),
            OpenApiParameter("category", enum=ExpenseCategory.values, description="Only this kind of expense."),
            OpenApiParameter("source", enum=["purchase", "manual"], description="Of an order, or entered by hand."),
            OpenApiParameter("to_impute", bool, description="Only those waiting for a budget."),
            OpenApiParameter("purchase_request", int, description="The expense of this purchase request's order."),
        ],
    ),
    retrieve=extend_schema(summary="An expense"),
    create=extend_schema(
        summary="An expense entered by hand, with its reason (admins)",
        request=ExpenseWriteSerializer, responses={201: ExpenseSerializer},
    ),
    partial_update=extend_schema(
        summary="Change an expense entered by hand, or impute the expense of an order to a budget (admins)",
        request=ExpenseWriteSerializer, responses=ExpenseSerializer,
    ),
    destroy=extend_schema(summary="Remove an expense entered by hand (admins)"),
)
class ExpenseViewSet(
    mixins.ListModelMixin, mixins.RetrieveModelMixin, mixins.DestroyModelMixin, viewsets.GenericViewSet
):
    serializer_class = ExpenseSerializer
    http_method_names = ["get", "post", "patch", "delete", "head", "options"]

    def get_queryset(self):
        access = finance_access_for(self.request)
        expenses = Expense.objects.filter(is_voided=False).select_related(*EXPENSE_RELATIONS)
        if not access.can_see_budgets():
            return expenses.none()
        if not access.can_see_all():
            expenses = access.visible_budgets(expenses, prefix="budget__")  # never those waiting for a budget
        if self.action != "list":
            return expenses
        params = self.request.query_params
        if year := year_param(self.request, default=False):
            start, end = fiscal_year_bounds(year)
            expenses = expenses.filter(Q(budget__fiscal_year=year) | Q(budget__isnull=True, recorded_at__range=(start, end)))
        if (unit := integer(params, "unit")) is not None:
            expenses = expenses.filter(budget__org_unit_id=unit)
        if params.get("category"):
            expenses = expenses.filter(category=params["category"])
        if params.get("source") in ("purchase", "manual"):
            expenses = expenses.filter(purchase_order__isnull=params["source"] == "manual")
        if params.get("to_impute") in ("1", "true"):
            expenses = expenses.filter(budget__isnull=True)
        if (purchase := integer(params, "purchase_request")) is not None:
            expenses = expenses.filter(purchase_order__purchase_request_id=purchase)
        return expenses.order_by("-recorded_at", "-id")

    def answer(self, expense, status=200):
        fresh = Expense.objects.select_related(*EXPENSE_RELATIONS).get(pk=expense.pk)
        return Response(ExpenseSerializer(fresh, context=self.get_serializer_context()).data, status=status)

    def saved(self, serializer, budget, **extra):
        """Saves the expense; its budget's people are told if this takes it above its allocation."""
        with transaction.atomic():
            if budget is not None:
                budget = Budget.objects.select_for_update().select_related("org_unit").get(pk=budget.pk)
            before = money.spent_on(budget) if budget is not None else money.ZERO
            expense = serializer.save(**extra)
            if budget is not None:
                money.tell_if_exceeded(budget, before, self.request.user)
        return expense

    def create(self, request, *args, **kwargs):
        require_manager(request)
        serializer = ExpenseWriteSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        expense = self.saved(serializer, serializer.validated_data["budget"], recorded_by=request.user)
        audit(request.user, "expense_created", "Expense", expense.pk, after=_expense_snapshot(expense))
        return self.answer(expense, status=201)

    def partial_update(self, request, *args, **kwargs):
        require_manager(request)
        expense = self.get_object()
        before = _expense_snapshot(expense)
        if expense.purchase_order_id is not None:
            if set(request.data) - {"budget"}:
                raise ValidationError({"detail": _("The expense of an order follows its order: only its budget can change.")})
            serializer = ExpenseImputeSerializer(expense, data=request.data, partial=True)
        else:
            serializer = ExpenseWriteSerializer(expense, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        expense = self.saved(serializer, serializer.validated_data.get("budget", expense.budget))
        audit(
            request.user, "expense_updated", "Expense", expense.pk,
            before=before, after=_expense_snapshot(expense),
        )
        return self.answer(expense)

    def destroy(self, request, *args, **kwargs):
        require_manager(request)
        with transaction.atomic():
            expense = Expense.objects.select_for_update().get(pk=self.get_object().pk)
            if expense.purchase_order_id is not None:
                raise ValidationError({"detail": _("The expense of an order follows its order: it cannot be removed.")})
            before = _expense_snapshot(expense)
            reason = str(request.data.get("reason", "") if isinstance(request.data, dict) else "").strip()
            expense.is_voided = True
            expense.voided_at = timezone.now()
            expense.voided_by = request.user
            expense.void_reason = reason
            expense.save(update_fields=["is_voided", "voided_at", "voided_by", "void_reason"])
            audit(
                request.user, "expense_voided", "Expense", expense.pk,
                before=before, after=_expense_snapshot(expense), reason=reason,
            )
        return Response(status=204)

    @extend_schema(
        summary="Note the supplier's invoice of the expense of a delivered order (admins)",
        request=InvoiceWriteSerializer, responses=ExpenseSerializer,
    )
    @action(detail=True, methods=["post"])
    def invoice(self, request, pk=None):
        require_manager(request)
        found = self.get_object()
        serializer = InvoiceWriteSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            # Locked: two quick submits would otherwise each create an invoice (one left orphaned) or fail on the
            # unique reference with a 500.
            expense = Expense.objects.select_for_update(of=("self",)).select_related("purchase_order").get(
                pk=found.pk
            )
            if expense.purchase_order_id is None:
                raise ValidationError({"detail": _("Only the expense of an order has a supplier's invoice.")})
            if expense.invoice_id is not None:
                raise ValidationError({"detail": _("The invoice of this order is already noted.")})
            supplier = expense.purchase_order.supplier
            if Invoice.objects.filter(supplier=supplier, reference=serializer.validated_data["reference"]).exists():
                raise ValidationError({"reference": [_("This supplier already has an invoice with this reference.")]})
            expense.invoice = serializer.save(supplier=supplier)
            expense.save(update_fields=["invoice"])
            audit(
                request.user, "invoice_recorded", "Expense", expense.pk,
                after={"invoice_id": expense.invoice_id, "reference": expense.invoice.reference},
            )
        return self.answer(expense)
