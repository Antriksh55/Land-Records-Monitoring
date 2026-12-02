"""
Documents API views — full upload / approve / reject / download workflow.

Permission policy (follows existing project design):
  - IsAuthenticated:  view own documents (citizens) or all (officers/admin)
  - IsAdmin:          approve / reject documents
  - Citizens:         upload, view own, see own verification status & remarks
"""

import os
import uuid
import mimetypes
from django.conf import settings
from django.http import FileResponse, Http404
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated
from rest_framework.parsers import MultiPartParser, JSONParser

from documents.services.document_service import DocumentService
from accounts.permissions import IsAdmin, IsRevenueOfficer
from core.utils.responses import success, created, error, not_found

# Supported document types — extended to match spec
DOCUMENT_TYPES = [
    "title_deed",
    "jamabandi",
    "khasra_record",
    "khatauni_record",
    "mutation_certificate",
    "survey_report",
    "inheritance_document",
    "property_tax_receipt",
    "court_order",
    "ownership_certificate",
    "other",
]

ALLOWED_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png", ".tiff", ".tif"}
ALLOWED_MIME_TYPES = {
    "application/pdf",
    "image/jpeg",
    "image/png",
    "image/tiff",
}
MAX_FILE_SIZE = 10 * 1024 * 1024   # 10 MB


def _safe_save(uploaded_file, parcel_id: str):
    """
    Save uploaded file with a UUID filename to prevent path traversal.
    Returns (relative_path, size_bytes).
    """
    ext = os.path.splitext(uploaded_file.name)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValueError(f"File extension '{ext}' is not allowed.")
    if uploaded_file.size > MAX_FILE_SIZE:
        raise ValueError("File exceeds the 10 MB size limit.")

    safe_name = f"{uuid.uuid4().hex}{ext}"
    rel_dir   = os.path.join("land_docs", str(parcel_id))
    abs_dir   = os.path.join(settings.MEDIA_ROOT, rel_dir)
    os.makedirs(abs_dir, exist_ok=True)
    abs_path  = os.path.join(abs_dir, safe_name)
    with open(abs_path, "wb") as fh:
        for chunk in uploaded_file.chunks():
            fh.write(chunk)
    return os.path.join(rel_dir, safe_name), uploaded_file.size


# ── List / Upload ─────────────────────────────────────────────────────────────

class DocumentListView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, JSONParser]

    def get(self, request):
        params = request.query_params
        role   = request.user.role

        # Citizens see ONLY their own documents
        uploader_id = None
        if role == "citizen":
            uploader_id = str(request.user.pk)
        elif params.get("uploader_id"):
            # Admins/officers may filter by uploader
            uploader_id = params.get("uploader_id")

        result = DocumentService.list_documents(
            parcel_id           = params.get("parcel_id"),
            document_type       = params.get("document_type"),
            uploaded_by         = uploader_id,
            verification_status = params.get("verification_status"),
            search              = params.get("search"),
            page                = int(params.get("page", 1)),
            page_size           = int(params.get("page_size", 20)),
        )
        return success(data=result)

    def post(self, request):
        from bson import ObjectId
        from core.db.connection import get_db

        parcel_id     = request.data.get("parcel_id", "").strip()
        document_type = request.data.get("document_type", "").strip()
        file          = request.FILES.get("file")
        title         = request.data.get("title", "").strip()
        description   = request.data.get("description", "").strip()

        if not parcel_id or not document_type or not file:
            return error("parcel_id, document_type, and file are required.")
        if document_type not in DOCUMENT_TYPES:
            return error(f"Unsupported document_type. Allowed: {DOCUMENT_TYPES}")

        # Validate MIME type
        if file.content_type not in ALLOWED_MIME_TYPES:
            return error(
                f"File type '{file.content_type}' is not allowed. "
                f"Allowed: PDF, JPEG, PNG, TIFF."
            )

        # Resolve parcel ObjectId
        db = get_db()
        parcel = None
        if len(parcel_id) == 24:
            try:
                parcel = db.land_parcels.find_one({"_id": ObjectId(parcel_id)})
            except Exception:
                pass
        if not parcel:
            parcel = db.land_parcels.find_one({"parcel_id": parcel_id})
        if not parcel:
            return error("Parcel not found. Check the parcel ID.", status_code=404)

        # Citizens may only upload against their own parcels
        if request.user.role == "citizen":
            if str(parcel.get("current_owner_id")) != str(request.user.pk):
                return error(
                    "You may only upload documents for parcels you currently own.",
                    status_code=403,
                )

        try:
            stored_path, size = _safe_save(file, str(parcel["_id"]))
            doc = DocumentService.save_document(
                parcel_id        = str(parcel["_id"]),
                uploaded_by      = str(request.user.pk),
                document_type    = document_type,
                original_filename= file.name,
                stored_path      = stored_path,
                mime_type        = file.content_type,
                file_size_bytes  = size,
                description      = description,
                title            = title,
            )
            return created(data=doc, message="Document submitted for verification.")
        except ValueError as exc:
            return error(str(exc))
        except Exception as exc:
            return error(f"Upload failed: {exc}")


# ── Detail / Delete ───────────────────────────────────────────────────────────

class DocumentDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, doc_id):
        doc = DocumentService.get_document(doc_id)
        if not doc:
            return not_found("Document not found.")
        # Citizens may only view their own
        if request.user.role == "citizen":
            if doc.get("uploaded_by") != str(request.user.pk):
                from core.utils.responses import forbidden
                return forbidden("You can only view your own documents.")
        return success(data=doc)

    def delete(self, request, doc_id):
        doc = DocumentService.get_document(doc_id)
        if not doc:
            return not_found("Document not found.")
        if request.user.role == "citizen" and doc.get("uploaded_by") != str(request.user.pk):
            from core.utils.responses import forbidden
            return forbidden()
        deleted = DocumentService.delete_document(doc_id, str(request.user.pk))
        if not deleted:
            return not_found()
        return success(message="Document removed.")


# ── Download ──────────────────────────────────────────────────────────────────

class DocumentDownloadView(APIView):
    """
    GET /api/documents/<doc_id>/download/
    Serves the actual file bytes through Django — no public URL exposure.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, doc_id):
        doc = DocumentService.get_document(doc_id)
        if not doc:
            return not_found("Document not found.")

        # Citizens may only download their own
        if request.user.role == "citizen":
            if doc.get("uploaded_by") != str(request.user.pk):
                from core.utils.responses import forbidden
                return forbidden()

        stored_path = doc.get("stored_path", "")
        abs_path    = os.path.join(settings.MEDIA_ROOT, stored_path)

        if not os.path.exists(abs_path):
            return not_found("File not found on server. It may have been moved.")

        mime = doc.get("mime_type") or mimetypes.guess_type(abs_path)[0] or "application/octet-stream"
        response = FileResponse(open(abs_path, "rb"), content_type=mime)
        safe_filename = os.path.basename(stored_path)
        response["Content-Disposition"] = f'attachment; filename="{safe_filename}"'
        return response


# ── Approve ───────────────────────────────────────────────────────────────────

class ApproveDocumentView(APIView):
    """POST /api/documents/<doc_id>/approve/  — Admin only."""
    permission_classes = [IsAuthenticated, IsAdmin]

    def post(self, request, doc_id):
        try:
            doc = DocumentService.approve_document(doc_id, str(request.user.pk))
            return success(data=doc, message="Document approved.")
        except ValueError as exc:
            return error(str(exc))


# ── Reject ────────────────────────────────────────────────────────────────────

class RejectDocumentView(APIView):
    """POST /api/documents/<doc_id>/reject/  — Admin only."""
    permission_classes = [IsAuthenticated, IsAdmin]

    def post(self, request, doc_id):
        reason = request.data.get("rejection_reason", "").strip()
        if not reason:
            return error("rejection_reason is required when rejecting a document.")
        try:
            doc = DocumentService.reject_document(doc_id, str(request.user.pk), reason)
            return success(data=doc, message="Document rejected.")
        except ValueError as exc:
            return error(str(exc))


# ── Legacy verify (backwards compat) ─────────────────────────────────────────

class VerifyDocumentView(APIView):
    """Legacy endpoint — kept for backwards compatibility, calls approve."""
    permission_classes = [IsAuthenticated, IsRevenueOfficer]

    def post(self, request, doc_id):
        try:
            doc = DocumentService.approve_document(doc_id, str(request.user.pk))
            return success(data=doc, message="Document verified.")
        except ValueError as exc:
            return error(str(exc))


# ── Stats ─────────────────────────────────────────────────────────────────────

class DocumentStatsView(APIView):
    """GET /api/documents/stats/"""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        uploader_id = None
        if request.user.role == "citizen":
            uploader_id = str(request.user.pk)
        stats = DocumentService.get_stats(uploader_id=uploader_id)
        return success(data=stats)


# ── My parcels (for citizen upload form) ─────────────────────────────────────

class MyParcelsView(APIView):
    """
    GET /api/documents/my-parcels/
    Returns parcels owned by the current citizen for the upload form dropdown.
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        from core.db.connection import get_db
        from bson import ObjectId
        from core.utils.serializers import mongo_doc_to_dict

        db = get_db()
        user_id = ObjectId(str(request.user.pk))

        parcels = list(db.land_parcels.find(
            {"current_owner_id": user_id, "status": {"$ne": "cancelled"}},
            {"_id": 1, "parcel_id": 1, "survey_number": 1, "khata_number": 1,
             "village_id": 1, "land_use_code": 1, "status": 1}
        ).sort("created_at", -1).limit(50))

        result = []
        for p in parcels:
            item = mongo_doc_to_dict(p)
            # Village name
            if p.get("village_id"):
                v = db.villages.find_one({"_id": p["village_id"]})
                item["village_name"] = v.get("name", "") if v else ""
            result.append(item)

        return success(data=result)
