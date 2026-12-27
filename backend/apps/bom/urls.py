"""
URL routing for apps.bom (mounted at /api/bom/).
"""
from django.urls import path

from apps.bom.api.views import (
    BomApproveView,
    BomAssemblyCreateView,
    BomAssemblyDetailView,
    BomCompetitionLogoView,
    BomCompletenessView,
    BomCostItemCreateView,
    BomCostItemDetailView,
    BomCoverImageView,
    BomCreateRevisionView,
    BomDocumentDetailView,
    BomDocumentListCreateView,
    BomExportCsvView,
    BomExportPdfView,
    BomGeneratePurchaseRequestsView,
    BomLineCreateView,
    BomLineDetailView,
    BomProcurementPreviewView,
    BomRateCatalogDetailView,
    BomRateCatalogListCreateView,
    BomRequestChangesView,
    BomSectionCreateView,
    BomSectionDetailView,
    BomSubmitView,
    BomTemplateListView,
)

urlpatterns = [
    # Templates & reusable P/M/F/T rate library
    path("templates/", BomTemplateListView.as_view(), name="bom-template-list"),
    path("rate-catalog/", BomRateCatalogListCreateView.as_view(), name="bom-rate-catalog-list"),
    path(
        "rate-catalog/<int:pk>/",
        BomRateCatalogDetailView.as_view(),
        name="bom-rate-catalog-detail",
    ),
    # Hierarchy node detail/child routes (placed before <int:pk>/ for clarity)
    path("sections/<int:pk>/", BomSectionDetailView.as_view(), name="bom-section-detail"),
    path(
        "sections/<int:section_id>/assemblies/",
        BomAssemblyCreateView.as_view(),
        name="bom-assembly-create",
    ),
    path("assemblies/<int:pk>/", BomAssemblyDetailView.as_view(), name="bom-assembly-detail"),
    path(
        "assemblies/<int:assembly_id>/lines/",
        BomLineCreateView.as_view(),
        name="bom-line-create",
    ),
    path("lines/<int:pk>/", BomLineDetailView.as_view(), name="bom-line-detail"),
    path(
        "lines/<int:line_id>/cost-items/",
        BomCostItemCreateView.as_view(),
        name="bom-cost-item-create",
    ),
    path("cost-items/<int:pk>/", BomCostItemDetailView.as_view(), name="bom-cost-item-detail"),
    # BOM documents, private images, sections, completeness & workflow actions
    path("", BomDocumentListCreateView.as_view(), name="bom-list"),
    path("<int:pk>/", BomDocumentDetailView.as_view(), name="bom-detail"),
    path("<int:pk>/cover-image/", BomCoverImageView.as_view(), name="bom-cover-image"),
    path("<int:pk>/competition-logo/", BomCompetitionLogoView.as_view(), name="bom-competition-logo"),
    path("<int:pk>/completeness/", BomCompletenessView.as_view(), name="bom-completeness"),
    path("<int:pk>/sections/", BomSectionCreateView.as_view(), name="bom-section-create"),
    path("<int:pk>/submit/", BomSubmitView.as_view(), name="bom-submit"),
    path("<int:pk>/approve/", BomApproveView.as_view(), name="bom-approve"),
    path("<int:pk>/request-changes/", BomRequestChangesView.as_view(), name="bom-request-changes"),
    path("<int:pk>/create-revision/", BomCreateRevisionView.as_view(), name="bom-create-revision"),
    path(
        "<int:pk>/procurement-preview/",
        BomProcurementPreviewView.as_view(),
        name="bom-procurement-preview",
    ),
    path(
        "<int:pk>/generate-purchase-requests/",
        BomGeneratePurchaseRequestsView.as_view(),
        name="bom-generate-purchase-requests",
    ),
    path("<int:pk>/export/pdf/", BomExportPdfView.as_view(), name="bom-export-pdf"),
    path("<int:pk>/export/csv/", BomExportCsvView.as_view(), name="bom-export-csv"),
]
