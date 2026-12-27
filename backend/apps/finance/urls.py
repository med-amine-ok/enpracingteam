from django.urls import path
from rest_framework.routers import SimpleRouter

from .api.plan_views import (
    BudgetPlanBlockDetailView,
    BudgetPlanBlockListView,
    BudgetPlanItemDetailView,
    BudgetPlanItemListCreateView,
    BudgetPlanItemPhotoView,
    BudgetPlanPurchasesView,
    BudgetPlanPurchaseView,
    BudgetPlanSeasonsView,
    BudgetPlanSummaryView,
)
from .sponsor_views import SponsorPackViewSet, SponsorshipViewSet
from .views import BudgetViewSet, ExpenseViewSet, FinanceSummaryView

router = SimpleRouter()
router.register("finance/budgets", BudgetViewSet, basename="budget")
router.register("finance/expenses", ExpenseViewSet, basename="expense")
router.register("finance/sponsorships", SponsorshipViewSet, basename="sponsorship")
router.register("finance/sponsor-packs", SponsorPackViewSet, basename="sponsor-pack")

urlpatterns = [
    path("finance/summary/", FinanceSummaryView.as_view(), name="finance-summary"),
    # Procurement Budget Planner (one plan per season, ?season=<id> — zero collision with accounting routes)
    path("finance/plan/summary/", BudgetPlanSummaryView.as_view(), name="finance-plan-summary"),
    path("finance/plan/seasons/", BudgetPlanSeasonsView.as_view(), name="finance-plan-seasons"),
    path("finance/plan/blocks/", BudgetPlanBlockListView.as_view(), name="finance-plan-blocks"),
    path(
        "finance/plan/blocks/<slug:code>/",
        BudgetPlanBlockDetailView.as_view(),
        name="finance-plan-block-detail",
    ),
    path(
        "finance/plan/items/",
        BudgetPlanItemListCreateView.as_view(),
        name="finance-plan-items",
    ),
    path(
        "finance/plan/items/<int:pk>/",
        BudgetPlanItemDetailView.as_view(),
        name="finance-plan-item-detail",
    ),
    path(
        "finance/plan/items/<int:pk>/photo/",
        BudgetPlanItemPhotoView.as_view(),
        name="finance-plan-item-photo",
    ),
    path("finance/plan/purchases/", BudgetPlanPurchasesView.as_view(), name="finance-plan-purchases"),
    path("finance/plan/purchases/<int:pk>/", BudgetPlanPurchaseView.as_view(), name="finance-plan-purchase"),
    *router.urls,
]
