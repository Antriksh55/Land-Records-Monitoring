"""Documents API views — upload, list, verify, delete."""

import os
import uuid
from django.conf import settings
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, JSONParser

from documents.services.document_service import DocumentService
from accounts.permissions import IsRevenueOfficer
from core.utils.responses import success, created, error, not_found


def _save_file(uploaded_file, parcel_id: str) -> tuple[str, int]:
    """Save uploaded file to MEDIA_ROOT and return (relative_path, size_bytes)."""
    ext = os.path.splitext(uploaded_file.name)[1]
    filename = f"{uuid.uuid4().hex}{ext}"
    rel_dir = os.path.join("land_docs", parcel_id)
    abs_dir = os.path.join(settings.MEDIA_ROOT, rel_dir)
    os.makedirs(abs_dir, exist_ok=True)
    abs_path = os.path.join(abs_dir, filename)
    with open(abs_path, "wb") as f:
        for chunk in uploaded_file.chunks():
            f.write(chunk)
    return os.path.join(rel_dir, filename), uploaded_file.size


class DocumentListView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, JSONParser]

    def get(self, request):
        params = request.query_params
        result = DocumentService.list_documents(
            parcel_id=params.get("parcel_id"),
            document_type=params.get("document_type"),
            page=int(params.get("page", 1)),
            page_size=int(params.get("page_size", 20)),
        )
        return success(data=result)

    def post(self, request):
        parcel_id = request.data.get("parcel_id")
        document_type = request.data.get("document_type")
        file = request.FILES.get("file")

        if not parcel_id or not document_type or not file:
            return error("parcel_id, document_type, and file are required.")

        # Validate mime type
        if file.content_type not in settings.ALLOWED_DOCUMENT_TYPES:
            return error(
                f"File type '{file.content_type}' is not allowed. "
                f"Allowed: {settings.ALLOWED_DOCUMENT_TYPES}"
            )

        try:
            stored_path, size = _save_file(file, parcel_id)
            doc = DocumentService.save_document(
                parcel_id=parcel_id,
                uploaded_by=str(request.user.pk),
                document_type=document_type,
                original_filename=file.name,
                stored_path=stored_path,
                mime_type=file.content_type,
                file_size_bytes=size,
                description=request.data.get("description", ""),
            )
            return created(data=doc, message="Document uploaded successfully.")
        except Exception as exc:
            return error(f"Upload failed: {exc}")


class DocumentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, doc_id):
        doc = DocumentService.get_document(doc_id)
        if not doc:
            return not_found("Document not found.")
        return success(data=doc)

    def delete(self, request, doc_id):
        deleted = DocumentService.delete_document(doc_id, str(request.user.pk))
        if not deleted:
            return not_found("Document not found.")
        return success(message="Document deleted.")


class VerifyDocumentView(APIView):
    permission_classes = [IsAuthenticated, IsRevenueOfficer]

    def post(self, request, doc_id):
        doc = DocumentService.verify_document(doc_id, str(request.user.pk))
        return success(data=doc, message="Document verified.")
