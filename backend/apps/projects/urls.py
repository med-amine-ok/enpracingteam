from django.urls import path
from rest_framework.routers import SimpleRouter

from .api.wizard_views import (
    WizardBootstrapView,
    WizardDraftCheckEmailsView,
    WizardDraftCommitView,
    WizardDraftDetailView,
    WizardDraftListCreateView,
    WizardDraftStepUpdateView,
    WizardDraftValidateView,
)
from .views import (
    ProjectMemberDetailView,
    ProjectMemberListCreateView,
    ProjectSubsystemsView,
    ProjectViewSet,
)

router = SimpleRouter()
router.register("projects", ProjectViewSet, basename="project")

urlpatterns = [
    # Project Creation Wizard endpoints (mounted BEFORE router so 'wizard' never clashes with '<pk>')
    path("projects/wizard/bootstrap/", WizardBootstrapView.as_view(), name="project-wizard-bootstrap"),
    path("projects/wizard/drafts/", WizardDraftListCreateView.as_view(), name="project-wizard-drafts"),
    path(
        "projects/wizard/drafts/<uuid:draft_id>/",
        WizardDraftDetailView.as_view(),
        name="project-wizard-draft-detail",
    ),
    path(
        "projects/wizard/drafts/<uuid:draft_id>/steps/<str:step_key>/",
        WizardDraftStepUpdateView.as_view(),
        name="project-wizard-draft-step",
    ),
    path(
        "projects/wizard/drafts/<uuid:draft_id>/check-emails/",
        WizardDraftCheckEmailsView.as_view(),
        name="project-wizard-draft-check-emails",
    ),
    path(
        "projects/wizard/drafts/<uuid:draft_id>/validate/",
        WizardDraftValidateView.as_view(),
        name="project-wizard-draft-validate",
    ),
    path(
        "projects/wizard/drafts/<uuid:draft_id>/commit/",
        WizardDraftCommitView.as_view(),
        name="project-wizard-draft-commit",
    ),
    # Scoped project team & subsystems endpoints
    path("projects/<int:pk>/members/", ProjectMemberListCreateView.as_view(), name="project-members"),
    path(
        "projects/<int:pk>/members/<int:pm_id>/",
        ProjectMemberDetailView.as_view(),
        name="project-member-detail",
    ),
    path(
        "projects/<int:pk>/subsystems/",
        ProjectSubsystemsView.as_view(),
        name="project-subsystems",
    ),
    *router.urls,
]
