"""Root URL configuration."""

from django.urls import path, include

urlpatterns = [
    # Accounts & Auth
    path("api/auth/", include("accounts.urls")),

    # Land Records
    path("api/land-records/", include("land_records.urls")),

    # GIS Engine
    path("api/gis/", include("gis_engine.urls")),

    # Ownership
    path("api/ownership/", include("ownership.urls")),

    # Mutations
    path("api/mutations/", include("mutations.urls")),

    # Disputes
    path("api/disputes/", include("disputes.urls")),

    # Surveys
    path("api/surveys/", include("surveys.urls")),

    # Documents
    path("api/documents/", include("documents.urls")),

    # Analytics
    path("api/analytics/", include("analytics.urls")),

    # Public read-only (no authentication required)
    path("api/public/", include("public_api.urls")),

    # Escalation engine
    path("api/escalations/", include("escalations.urls")),

    # Case management (messaging, remarks, RO stats, DC escalation)
    path("api/cases/", include("case_management.urls")),

    # Core utilities — document requirements
    path("api/core/doc-requirements/",
         __import__("core.views.document_requirements_api", fromlist=["DocumentRequirementsView"]).DocumentRequirementsView.as_view()),
]
