"""/api/scoring/ — the confidential scoring (404 for whoever may not see it)."""

from django.urls import path
from rest_framework.routers import SimpleRouter

from . import scoring_views as views

router = SimpleRouter()
router.register("quality-inputs", views.QualityInputViewSet, basename="scoring-quality")
router.register("inputs/time", views.TimeInputViewSet, basename="scoring-time-input")
router.register("formula-versions", views.FormulaVersionViewSet, basename="scoring-formula")
router.register("runs", views.RunViewSet, basename="scoring-run")
router.register("scores", views.ScoreViewSet, basename="scoring-score")
router.register("audit", views.AuditViewSet, basename="scoring-audit")

urlpatterns = [
    path("dashboard/", views.ScoringDashboardView.as_view(), name="scoring-dashboard"),
    path("dashboard/validation/", views.ScoringValidationView.as_view(), name="scoring-dashboard-validation"),
    path("scoring-config/", views.ScoringConfigView.as_view(), name="scoring-config"),
    path(
        "dashboards/department/<int:department_id>/",
        views.DepartmentScoringDashboardView.as_view(),
        name="scoring-department-dashboard",
    ),
    *router.urls,
]
