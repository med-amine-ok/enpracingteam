from django.urls import path
from rest_framework.routers import SimpleRouter

from .views import (
    LifecycleStepCatalogView,
    LifecycleStepDetailView,
    LifecycleStepListView,
    MemberSubsystemDetailView,
    MemberSubsystemHistoryView,
    MemberSubsystemTransitionView,
    MySubsystemsView,
    SubsystemCloneBlueprintView,
    SubsystemCustomStepCreateView,
    SubsystemMembersView,
    SubsystemStatusChangeView,
    SubsystemStatusHistoryView,
    SubsystemStepsConfigView,
    SubsystemStepToggleView,
    SubsystemTreeView,
    SubsystemViewSet,
)

router = SimpleRouter()
router.register("subsystems", SubsystemViewSet, basename="subsystem")

urlpatterns = [
    # Legacy read-only global catalog alias
    path("lifecycle-steps/", LifecycleStepListView.as_view(), name="lifecycle-steps"),
    # Static subsystem routes MUST be mounted before router's subsystems/<pk>/ patterns
    path(
        "subsystems/lifecycle-steps/",
        LifecycleStepCatalogView.as_view(),
        name="subsystem-lifecycle-steps",
    ),
    path(
        "subsystems/lifecycle-steps/<int:pk>/",
        LifecycleStepDetailView.as_view(),
        name="subsystem-lifecycle-step-detail",
    ),
    path("subsystems/tree/", SubsystemTreeView.as_view(), name="subsystem-tree"),
    path("subsystems/my-subsystems/", MySubsystemsView.as_view(), name="subsystem-mine"),
    path(
        "subsystems/clone-blueprint/",
        SubsystemCloneBlueprintView.as_view(),
        name="subsystem-clone-blueprint",
    ),
    path(
        "subsystems/assignments/<int:pk>/",
        MemberSubsystemDetailView.as_view(),
        name="subsystem-assignment-detail",
    ),
    path(
        "subsystems/assignments/<int:pk>/transition/",
        MemberSubsystemTransitionView.as_view(),
        name="subsystem-assignment-transition",
    ),
    path(
        "subsystems/members/<int:member_id>/history/",
        MemberSubsystemHistoryView.as_view(),
        name="subsystem-member-history",
    ),
    # Subsystem-scoped sub-resources
    path(
        "subsystems/<int:pk>/status/",
        SubsystemStatusChangeView.as_view(),
        name="subsystem-status-change",
    ),
    path(
        "subsystems/<int:pk>/status-history/",
        SubsystemStatusHistoryView.as_view(),
        name="subsystem-status-history",
    ),
    path(
        "subsystems/<int:pk>/steps/",
        SubsystemStepsConfigView.as_view(),
        name="subsystem-steps-config",
    ),
    path(
        "subsystems/<int:pk>/steps/custom/",
        SubsystemCustomStepCreateView.as_view(),
        name="subsystem-steps-custom",
    ),
    path(
        "subsystems/<int:pk>/steps/<int:step_id>/toggle/",
        SubsystemStepToggleView.as_view(),
        name="subsystem-step-toggle",
    ),
    path(
        "subsystems/<int:pk>/members/",
        SubsystemMembersView.as_view(),
        name="subsystem-members",
    ),
    # Main ViewSet (GET/POST /subsystems/, GET/PATCH/DELETE /subsystems/<pk>/, legacy PATCH /subsystems/<pk>/steps/<step_id>/)
    *router.urls,
]
