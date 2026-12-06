"""
Document requirements API — returns dynamic document checklists.
"""
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from core.utils.responses import success, error
from core.services.document_requirements import get_document_requirements, get_conditional_questions


class DocumentRequirementsView(APIView):
    """
    GET /api/core/doc-requirements/?service=mutation&subtype=sale&state=PB-DEMO
    Returns document checklist for a service+subtype combination.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        service  = request.query_params.get("service", "").strip()
        subtype  = request.query_params.get("subtype", "").strip()
        state    = request.query_params.get("state", "")

        if not service or not subtype:
            return error("service and subtype are required.")
        if service not in ("mutation", "dispute"):
            return error("service must be 'mutation' or 'dispute'.")

        reqs = get_document_requirements(service, subtype, state_code=state)
        questions = get_conditional_questions(service, subtype)

        return success(data={
            "service_type":      service,
            "subtype":           subtype,
            "state":             state or "all",
            "requirements":      reqs,
            "conditional_questions": questions,
            "note": "Requirements marked is_default=true are fallback configurations pending official state verification.",
        })
