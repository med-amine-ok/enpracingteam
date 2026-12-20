from django.urls import path

from .views import (
    CookieTokenRefreshView,
    ExecutiveBureauView,
    LogoutView,
    MemberAddView,
    MemberDetailView,
    MemberListCreateView,
    MemberManageView,
    MembershipAddView,
    MembershipDetailView,
    MembershipEndView,
    MembershipListCreateView,
    MeView,
    MyAlumniProfileView,
    OrgUnitDetailView,
    OrgUnitDirectoryFiltersView,
    OrgUnitListView,
    OrgUnitMembersView,
    OrgUnitProjectStructureView,
    OrgUnitTreeView,
    OTPRequestView,
    OTPVerifyView,
    PermissionGroupListView,
    RoleDetailView,
    RoleListCreateView,
)

urlpatterns = [
    # --- Auth (passwordless OTP only) ---
    path("auth/otp/request/", OTPRequestView.as_view()),
    path("auth/otp/verify/", OTPVerifyView.as_view()),
    path("auth/refresh/", CookieTokenRefreshView.as_view()),
    path("auth/logout/", LogoutView.as_view()),
    path("auth/me/", MeView.as_view()),
    path("auth/me/alumni/", MyAlumniProfileView.as_view()),

    # --- Organization Units ---
    path("org-units/", OrgUnitListView.as_view()),
    path("org-units/tree/", OrgUnitTreeView.as_view()),
    path("org-units/directory-filters/", OrgUnitDirectoryFiltersView.as_view()),
    path("org-units/<str:pk>/", OrgUnitDetailView.as_view()),
    path("org-units/<str:pk>/members/", OrgUnitMembersView.as_view()),
    path("org-units/<str:pk>/structure/", OrgUnitProjectStructureView.as_view()),

    # --- Roles & Predefined Permission Groups ---
    path("roles/", RoleListCreateView.as_view()),
    path("roles/<int:pk>/", RoleDetailView.as_view()),
    path("permission-groups/", PermissionGroupListView.as_view()),

    # --- Global Memberships CRUD ---
    path("memberships/", MembershipListCreateView.as_view()),
    path("memberships/<int:pk>/", MembershipDetailView.as_view()),

    # --- Members & Web-App Member Management ---
    path("members/", MemberListCreateView.as_view()),
    path("members/add/", MemberAddView.as_view()),
    path("members/<int:pk>/", MemberDetailView.as_view()),
    # The Board, Team Manager, IS Lead & delegated heads edit a member (decision D-025).
    path("members/<int:pk>/manage/", MemberManageView.as_view()),
    path("members/<int:pk>/manage/memberships/", MembershipAddView.as_view()),
    path("members/<int:pk>/manage/memberships/<int:membership_pk>/end/", MembershipEndView.as_view()),
    path("executive-bureau/", ExecutiveBureauView.as_view()),
]
