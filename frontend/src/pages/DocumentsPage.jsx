/**
 * DocumentsPage
 *
 * Admin view  — full verification dashboard: pending queue, approve/reject,
 *               search, filter, download
 * Citizen view — upload form with parcel selector, my documents, status + remarks
 */
import React, { useEffect, useState, useRef, useCallback } from "react";
import Navbar from "../components/Dashboard/Navbar";
import {
  listDocuments, uploadDocument, approveDocument,
  rejectDocument, downloadDocument, getDocumentStats, getMyParcels,
} from "../api/documents";
import { useAuthStore } from "../store/authStore";

// ── Constants ────────────────────────────────────────────────────────────────
const DOC_TYPES = [
  { value: "title_deed",           label: "Title Deed" },
  { value: "jamabandi",            label: "Jamabandi (Record of Rights)" },
  { value: "khasra_record",        label: "Khasra Record" },
  { value: "khatauni_record",      label: "Khatauni Record" },
  { value: "mutation_certificate", label: "Mutation Certificate" },
  { value: "survey_report",        label: "Survey Report" },
  { value: "inheritance_document", label: "Inheritance / Legal Heir Document" },
  { value: "property_tax_receipt", label: "Property Tax Receipt" },
  { value: "court_order",          label: "Court Order" },
  { value: "ownership_certificate","label": "Land Ownership Certificate" },
  { value: "other",                label: "Other" },
];

const STATUS_COLORS = {
  pending:  { bg: "#fef3c7", text: "#92400e", label: "Pending"  },
  approved: { bg: "#dcfce7", text: "#166534", label: "Approved" },
  rejected: { bg: "#fee2e2", text: "#991b1b", label: "Rejected" },
};

function StatusBadge({ status }) {
  const s = STATUS_COLORS[status] || STATUS_COLORS.pending;
  return (
    <span style={{ background: s.bg, color: s.text, padding: "2px 10px", borderRadius: 12, fontSize: "0.75rem", fontWeight: 600 }}>
      {s.label}
    </span>
  );
}

function SummaryCard({ label, value, color }) {
  return (
    <div style={{ background: "#fff", borderRadius: 8, padding: "1rem 1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", borderLeft: `4px solid ${color}`, minWidth: 150 }}>
      <p style={{ color: "#6b7280", fontSize: "0.8rem", marginBottom: 4 }}>{label}</p>
      <p style={{ fontSize: "2rem", fontWeight: 700, color }}>{value ?? "—"}</p>
    </div>
  );
}

// ── Main Page ─────────────────────────────────────────────────────────────────
export default function DocumentsPage() {
  const { user } = useAuthStore();
  const isAdmin   = user?.role === "admin";
  const isOfficer = ["revenue_officer", "district_collector", "admin"].includes(user?.role);
  const isCitizen = user?.role === "citizen";

  return (
    <div>
      <Navbar />
      {isAdmin ? <AdminDocumentsView /> : <CitizenDocumentsView />}
    </div>
  );
}

// ── ADMIN VIEW ────────────────────────────────────────────────────────────────
function AdminDocumentsView() {
  const [docs,         setDocs]         = useState([]);
  const [total,        setTotal]        = useState(0);
  const [page,         setPage]         = useState(1);
  const [loading,      setLoading]      = useState(false);
  const [stats,        setStats]        = useState(null);
  const [activeTab,    setActiveTab]    = useState("pending");
  const [search,       setSearch]       = useState("");
  const [filterType,   setFilterType]   = useState("");
  const [rejectModal,  setRejectModal]  = useState(null);  // doc to reject
  const [rejectReason, setRejectReason] = useState("");
  const [actionMsg,    setActionMsg]    = useState("");

  const loadStats = useCallback(async () => {
    try { const r = await getDocumentStats(); setStats(r.data.data); } catch {}
  }, []);

  const loadDocs = useCallback(async () => {
    setLoading(true);
    try {
      const params = { page, page_size: 20 };
      if (activeTab !== "all") params.verification_status = activeTab;
      if (filterType) params.document_type = filterType;
      if (search)     params.search        = search;
      const r = await listDocuments(params);
      setDocs(r.data.data.results || []);
      setTotal(r.data.data.total || 0);
    } finally { setLoading(false); }
  }, [page, activeTab, filterType, search]);

  useEffect(() => { loadStats(); }, []);
  useEffect(() => { loadDocs(); }, [loadDocs]);

  const handleApprove = async (docId) => {
    try {
      await approveDocument(docId);
      setActionMsg("Document approved successfully.");
      loadDocs(); loadStats();
    } catch (err) {
      setActionMsg(err.response?.data?.message || "Approve failed.");
    }
  };

  const handleReject = async () => {
    if (!rejectReason.trim()) return;
    try {
      await rejectDocument(rejectModal._id, rejectReason);
      setRejectModal(null); setRejectReason("");
      setActionMsg("Document rejected.");
      loadDocs(); loadStats();
    } catch (err) {
      setActionMsg(err.response?.data?.message || "Reject failed.");
    }
  };

  const handleDownload = async (doc) => {
    try {
      const r = await downloadDocument(doc._id);
      const url = window.URL.createObjectURL(new Blob([r.data]));
      const a   = document.createElement("a");
      a.href    = url;
      a.download = doc.original_filename || "document.pdf";
      a.click();
      window.URL.revokeObjectURL(url);
    } catch { setActionMsg("Download failed — file may not exist on server."); }
  };

  const TABS = [
    { key: "pending",  label: `Pending (${stats?.pending ?? "…"})` },
    { key: "approved", label: `Approved (${stats?.approved ?? "…"})` },
    { key: "rejected", label: `Rejected (${stats?.rejected ?? "…"})` },
    { key: "all",      label: `All (${stats?.total ?? "…"})` },
  ];

  return (
    <div style={S.page}>
      <h1 style={S.heading}>📋 Document Verification Dashboard</h1>

      {/* Summary cards */}
      <div style={S.cardRow}>
        <SummaryCard label="Total Documents"    value={stats?.total}    color="#1a365d" />
        <SummaryCard label="Pending Review"     value={stats?.pending}  color="#d97706" />
        <SummaryCard label="Approved"           value={stats?.approved} color="#2d6a4f" />
        <SummaryCard label="Rejected"           value={stats?.rejected} color="#e53e3e" />
      </div>

      {actionMsg && (
        <div style={S.actionMsg}>
          {actionMsg}
          <button style={S.dismissX} onClick={() => setActionMsg("")}>✕</button>
        </div>
      )}

      {/* Tabs */}
      <div style={S.tabRow}>
        {TABS.map(t => (
          <button key={t.key} style={{ ...S.tab, ...(activeTab === t.key ? S.tabActive : {}) }}
            onClick={() => { setActiveTab(t.key); setPage(1); }}>
            {t.label}
          </button>
        ))}
      </div>

      {/* Filters */}
      <div style={S.filterRow}>
        <input style={S.searchInput} placeholder="Search filename, parcel, survey, village…"
          value={search} onChange={e => { setSearch(e.target.value); setPage(1); }} />
        <select style={S.select} value={filterType}
          onChange={e => { setFilterType(e.target.value); setPage(1); }}>
          <option value="">All Document Types</option>
          {DOC_TYPES.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
        </select>
      </div>

      {/* Table */}
      {loading ? <p style={{ color: "#6b7280" }}>Loading…</p> : (
        <div style={S.tableWrapper}>
          <table style={S.table}>
            <thead>
              <tr>
                {["Document", "Type", "Submitted By", "Parcel / Survey", "Village", "Size", "Date", "Status", "Actions"].map(h => (
                  <th key={h} style={S.th}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {docs.map(d => (
                <tr key={d._id} style={S.tr}>
                  <td style={S.td}>
                    <div style={{ fontWeight: 600, fontSize: "0.82rem", color: "#1a365d" }}>{d.title || d.original_filename}</div>
                    <div style={{ fontSize: "0.73rem", color: "#9ca3af" }}>{d.original_filename}</div>
                  </td>
                  <td style={S.td}>{DOC_TYPES.find(t => t.value === d.document_type)?.label || d.document_type}</td>
                  <td style={S.td}>
                    <div style={{ fontWeight: 600, fontSize: "0.82rem" }}>{d.uploader_name || "—"}</div>
                    <div style={{ fontSize: "0.72rem", color: "#9ca3af" }}>{d.uploader_email}</div>
                  </td>
                  <td style={S.td}>
                    <div style={{ fontWeight: 500, fontSize: "0.82rem" }}>{d.parcel_id_human || d.parcel_id}</div>
                    <div style={{ fontSize: "0.72rem", color: "#6b7280" }}>{d.survey_number}</div>
                  </td>
                  <td style={S.td}>{d.village_name || "—"}</td>
                  <td style={S.td}>{d.file_size_bytes ? `${(d.file_size_bytes / 1024).toFixed(0)} KB` : "—"}</td>
                  <td style={S.td}>{d.created_at ? new Date(d.created_at).toLocaleDateString("en-IN") : "—"}</td>
                  <td style={S.td}>
                    <StatusBadge status={d.verification_status || (d.is_verified ? "approved" : "pending")} />
                    {d.rejection_reason && (
                      <div style={{ fontSize: "0.7rem", color: "#e53e3e", marginTop: 2, maxWidth: 120 }}
                        title={d.rejection_reason}>
                        ↳ {d.rejection_reason.substring(0, 40)}{d.rejection_reason.length > 40 ? "…" : ""}
                      </div>
                    )}
                  </td>
                  <td style={S.td}>
                    <div style={{ display: "flex", gap: "0.3rem", flexWrap: "wrap" }}>
                      <button style={S.btnDownload} onClick={() => handleDownload(d)}>⬇ Download</button>
                      {d.verification_status !== "approved" && (
                        <button style={S.btnApprove} onClick={() => handleApprove(d._id)}>✓ Approve</button>
                      )}
                      {d.verification_status !== "rejected" && (
                        <button style={S.btnReject} onClick={() => { setRejectModal(d); setRejectReason(""); }}>✕ Reject</button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
              {docs.length === 0 && (
                <tr><td colSpan={9} style={{ ...S.td, textAlign: "center", color: "#9ca3af", padding: "2rem" }}>
                  No documents found
                </td></tr>
              )}
            </tbody>
          </table>
          <div style={S.paginationRow}>
            <button disabled={page === 1} onClick={() => setPage(p => p - 1)} style={S.pageBtn}>← Prev</button>
            <span style={{ padding: "0 1rem" }}>Page {page} · {total} total</span>
            <button disabled={page * 20 >= total} onClick={() => setPage(p => p + 1)} style={S.pageBtn}>Next →</button>
          </div>
        </div>
      )}

      {/* Reject modal */}
      {rejectModal && (
        <div style={S.modalOverlay}>
          <div style={S.modal}>
            <h3 style={{ color: "#1a365d", marginBottom: "0.5rem" }}>Reject Document</h3>
            <p style={{ fontSize: "0.875rem", color: "#6b7280", marginBottom: "1rem" }}>
              <b>{rejectModal.title || rejectModal.original_filename}</b>
              <br />Uploaded by: {rejectModal.uploader_name}
            </p>
            <label style={S.label}>Rejection Reason <span style={{ color: "#e53e3e" }}>*</span></label>
            <textarea style={S.textarea} rows={4} value={rejectReason}
              placeholder="Explain why this document is being rejected…"
              onChange={e => setRejectReason(e.target.value)} />
            <div style={{ display: "flex", gap: "0.75rem", marginTop: "1rem" }}>
              <button style={S.btnRejectConfirm} onClick={handleReject} disabled={!rejectReason.trim()}>
                Confirm Rejection
              </button>
              <button style={S.btnCancel} onClick={() => setRejectModal(null)}>Cancel</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

// ── CITIZEN VIEW ──────────────────────────────────────────────────────────────
function CitizenDocumentsView() {
  const { user } = useAuthStore();
  const [docs,       setDocs]       = useState([]);
  const [total,      setTotal]      = useState(0);
  const [page,       setPage]       = useState(1);
  const [loading,    setLoading]    = useState(false);
  const [stats,      setStats]      = useState(null);
  const [myParcels,  setMyParcels]  = useState([]);
  const [uploadForm, setUploadForm] = useState({ parcel_id: "", document_type: "title_deed", title: "", description: "" });
  const [uploading,  setUploading]  = useState(false);
  const [uploadMsg,  setUploadMsg]  = useState("");
  const fileRef = useRef();

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const r = await listDocuments({ page, page_size: 20 });
      setDocs(r.data.data.results || []);
      setTotal(r.data.data.total || 0);
    } finally { setLoading(false); }
  }, [page]);

  useEffect(() => {
    load();
    getDocumentStats().then(r => setStats(r.data.data)).catch(() => {});
    getMyParcels().then(r => setMyParcels(r.data.data || [])).catch(() => {});
  }, [load]);

  const handleUpload = async (e) => {
    e.preventDefault();
    const file = fileRef.current?.files[0];
    if (!file || !uploadForm.parcel_id) { setUploadMsg("Please select a parcel and a file."); return; }
    setUploading(true); setUploadMsg("");
    try {
      const fd = new FormData();
      fd.append("file",          file);
      fd.append("parcel_id",     uploadForm.parcel_id);
      fd.append("document_type", uploadForm.document_type);
      fd.append("title",         uploadForm.title || file.name);
      fd.append("description",   uploadForm.description);
      await uploadDocument(fd);
      setUploadMsg("✓ Document submitted for verification.");
      setUploadForm({ parcel_id: "", document_type: "title_deed", title: "", description: "" });
      fileRef.current.value = "";
      load();
      getDocumentStats().then(r => setStats(r.data.data)).catch(() => {});
    } catch (err) {
      setUploadMsg(err.response?.data?.message || "Upload failed.");
    } finally { setUploading(false); }
  };

  return (
    <div style={S.page}>
      <h1 style={S.heading}>📄 My Land Documents</h1>

      {/* Summary cards */}
      <div style={S.cardRow}>
        <SummaryCard label="Total Submitted" value={stats?.total}    color="#1a365d" />
        <SummaryCard label="Pending Review"  value={stats?.pending}  color="#d97706" />
        <SummaryCard label="Approved"        value={stats?.approved} color="#2d6a4f" />
        <SummaryCard label="Rejected"        value={stats?.rejected} color="#e53e3e" />
      </div>

      {/* Upload form */}
      <div style={S.uploadCard}>
        <h2 style={S.subheading}>Submit a Document for Verification</h2>
        <form onSubmit={handleUpload}>
          <div style={S.formGrid}>
            {/* Parcel selector */}
            <div style={S.fieldGroup}>
              <label style={S.label}>Select Your Parcel <span style={{ color: "#e53e3e" }}>*</span></label>
              {myParcels.length === 0 ? (
                <p style={{ color: "#9ca3af", fontSize: "0.875rem" }}>
                  No parcels found in your name. Contact the Revenue Officer.
                </p>
              ) : (
                <select style={S.inputFull} value={uploadForm.parcel_id}
                  onChange={e => setUploadForm({ ...uploadForm, parcel_id: e.target.value })} required>
                  <option value="">— Choose a parcel —</option>
                  {myParcels.map(p => (
                    <option key={p._id} value={p._id}>
                      {p.parcel_id} · Survey {p.survey_number} · {p.village_name} ({p.status})
                    </option>
                  ))}
                </select>
              )}
            </div>

            {/* Document type */}
            <div style={S.fieldGroup}>
              <label style={S.label}>Document Category <span style={{ color: "#e53e3e" }}>*</span></label>
              <select style={S.inputFull} value={uploadForm.document_type}
                onChange={e => setUploadForm({ ...uploadForm, document_type: e.target.value })}>
                {DOC_TYPES.map(t => <option key={t.value} value={t.value}>{t.label}</option>)}
              </select>
            </div>

            {/* Title */}
            <div style={S.fieldGroup}>
              <label style={S.label}>Document Title</label>
              <input style={S.inputFull} placeholder="e.g. Sale Deed 2023"
                value={uploadForm.title}
                onChange={e => setUploadForm({ ...uploadForm, title: e.target.value })} />
            </div>

            {/* File */}
            <div style={S.fieldGroup}>
              <label style={S.label}>File (PDF, JPG, PNG) <span style={{ color: "#e53e3e" }}>*</span></label>
              <input type="file" ref={fileRef} accept=".pdf,.jpg,.jpeg,.png,.tiff" required style={{ fontSize: "0.875rem" }} />
            </div>

            {/* Description full-width */}
            <div style={{ ...S.fieldGroup, gridColumn: "1 / -1" }}>
              <label style={S.label}>Description (optional)</label>
              <textarea style={S.textarea} rows={2} placeholder="Any additional notes…"
                value={uploadForm.description}
                onChange={e => setUploadForm({ ...uploadForm, description: e.target.value })} />
            </div>
          </div>

          {uploadMsg && (
            <p style={{ color: uploadMsg.startsWith("✓") ? "#2d6a4f" : "#e53e3e", marginTop: "0.5rem", fontSize: "0.875rem" }}>
              {uploadMsg}
            </p>
          )}
          <button type="submit" style={{ ...S.btn, marginTop: "0.75rem" }} disabled={uploading}>
            {uploading ? "Uploading…" : "Submit for Verification"}
          </button>
        </form>
      </div>

      {/* My submitted documents */}
      <h2 style={{ ...S.subheading, fontSize: "1rem", marginBottom: "0.75rem" }}>My Submitted Documents</h2>
      {loading ? <p style={{ color: "#6b7280" }}>Loading…</p> : (
        <div style={S.tableWrapper}>
          <table style={S.table}>
            <thead>
              <tr>
                {["Document Title", "Type", "Parcel", "Size", "Submitted", "Status", "Remarks"].map(h => (
                  <th key={h} style={S.th}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {docs.map(d => (
                <tr key={d._id} style={S.tr}>
                  <td style={S.td}>
                    <div style={{ fontWeight: 600, fontSize: "0.82rem" }}>{d.title || d.original_filename}</div>
                    <div style={{ fontSize: "0.72rem", color: "#9ca3af" }}>{d.original_filename}</div>
                  </td>
                  <td style={S.td}>{DOC_TYPES.find(t => t.value === d.document_type)?.label || d.document_type}</td>
                  <td style={S.td}>
                    <div style={{ fontSize: "0.82rem" }}>{d.parcel_id_human || "—"}</div>
                    <div style={{ fontSize: "0.72rem", color: "#6b7280" }}>{d.survey_number}</div>
                  </td>
                  <td style={S.td}>{d.file_size_bytes ? `${(d.file_size_bytes / 1024).toFixed(0)} KB` : "—"}</td>
                  <td style={S.td}>{d.created_at ? new Date(d.created_at).toLocaleDateString("en-IN") : "—"}</td>
                  <td style={S.td}>
                    <StatusBadge status={d.verification_status || (d.is_verified ? "approved" : "pending")} />
                    {d.verified_at && (
                      <div style={{ fontSize: "0.7rem", color: "#6b7280", marginTop: 2 }}>
                        {new Date(d.verified_at).toLocaleDateString("en-IN")}
                      </div>
                    )}
                  </td>
                  <td style={S.td}>
                    {d.rejection_reason ? (
                      <div style={{ background: "#fee2e2", border: "1px solid #fca5a5", borderRadius: 6, padding: "4px 8px", fontSize: "0.78rem", color: "#991b1b" }}>
                        {d.rejection_reason}
                      </div>
                    ) : d.verification_status === "approved" ? (
                      <span style={{ color: "#2d6a4f", fontSize: "0.8rem" }}>✓ Verified</span>
                    ) : (
                      <span style={{ color: "#9ca3af", fontSize: "0.8rem" }}>Awaiting review</span>
                    )}
                  </td>
                </tr>
              ))}
              {docs.length === 0 && (
                <tr><td colSpan={7} style={{ ...S.td, textAlign: "center", color: "#9ca3af", padding: "2rem" }}>
                  You haven't submitted any documents yet.
                </td></tr>
              )}
            </tbody>
          </table>
          <div style={S.paginationRow}>
            <button disabled={page === 1} onClick={() => setPage(p => p - 1)} style={S.pageBtn}>← Prev</button>
            <span style={{ padding: "0 1rem" }}>Page {page} · {total} total</span>
            <button disabled={page * 20 >= total} onClick={() => setPage(p => p + 1)} style={S.pageBtn}>Next →</button>
          </div>
        </div>
      )}
    </div>
  );
}

// ── Shared styles ─────────────────────────────────────────────────────────────
const S = {
  page:    { padding: "2rem" },
  heading: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", marginBottom: "1.25rem" },
  subheading: { fontSize: "1rem", fontWeight: 600, color: "#374151", marginBottom: "0.75rem" },
  cardRow: { display: "flex", gap: "1rem", flexWrap: "wrap", marginBottom: "1.5rem" },
  actionMsg: { background: "#f0fdf4", border: "1px solid #86efac", color: "#166534", borderRadius: 6, padding: "8px 14px", marginBottom: "1rem", fontSize: "0.875rem", display: "flex", justifyContent: "space-between" },
  dismissX: { background: "none", border: "none", cursor: "pointer", color: "#166534" },
  tabRow:  { display: "flex", gap: 0, marginBottom: "1rem", borderBottom: "2px solid #e5e7eb" },
  tab: { padding: "0.5rem 1.25rem", border: "none", background: "none", cursor: "pointer", fontSize: "0.875rem", color: "#6b7280", fontWeight: 500, borderBottom: "2px solid transparent", marginBottom: "-2px" },
  tabActive: { color: "#1a365d", fontWeight: 700, borderBottomColor: "#1a365d" },
  filterRow: { display: "flex", gap: "0.75rem", marginBottom: "0.75rem", flexWrap: "wrap" },
  searchInput: { flex: 1, minWidth: 220, padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.875rem" },
  select: { padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.875rem" },
  tableWrapper: { background: "#fff", borderRadius: 8, boxShadow: "0 1px 6px rgba(0,0,0,0.08)", overflow: "auto" },
  table: { width: "100%", borderCollapse: "collapse", minWidth: 900 },
  th: { padding: "0.65rem 0.75rem", background: "#f9fafb", textAlign: "left", fontSize: "0.75rem", color: "#6b7280", fontWeight: 600, borderBottom: "1px solid #e5e7eb", whiteSpace: "nowrap" },
  tr: { borderBottom: "1px solid #f3f4f6" },
  td: { padding: "0.65rem 0.75rem", fontSize: "0.825rem", verticalAlign: "top" },
  paginationRow: { display: "flex", alignItems: "center", justifyContent: "center", padding: "1rem", fontSize: "0.875rem" },
  pageBtn: { padding: "0.3rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 4, cursor: "pointer", background: "#fff" },
  // action buttons
  btnDownload: { padding: "3px 9px", background: "#eff6ff", color: "#1d4ed8", border: "1px solid #bfdbfe", borderRadius: 4, cursor: "pointer", fontSize: "0.75rem", whiteSpace: "nowrap" },
  btnApprove:  { padding: "3px 9px", background: "#dcfce7", color: "#166534", border: "1px solid #86efac", borderRadius: 4, cursor: "pointer", fontSize: "0.75rem", whiteSpace: "nowrap" },
  btnReject:   { padding: "3px 9px", background: "#fee2e2", color: "#991b1b", border: "1px solid #fca5a5", borderRadius: 4, cursor: "pointer", fontSize: "0.75rem", whiteSpace: "nowrap" },
  // Modal
  modalOverlay: { position: "fixed", inset: 0, background: "rgba(0,0,0,0.5)", zIndex: 9999, display: "flex", alignItems: "center", justifyContent: "center" },
  modal: { background: "#fff", borderRadius: 10, padding: "1.5rem", width: 480, maxWidth: "90vw", boxShadow: "0 8px 32px rgba(0,0,0,0.2)" },
  btnRejectConfirm: { padding: "0.5rem 1.25rem", background: "#e53e3e", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontWeight: 600 },
  btnCancel: { padding: "0.5rem 1rem", background: "#f3f4f6", color: "#374151", border: "1px solid #e5e7eb", borderRadius: 6, cursor: "pointer" },
  // Upload form
  uploadCard: { background: "#fff", borderRadius: 8, padding: "1.5rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", marginBottom: "1.5rem" },
  formGrid: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" },
  fieldGroup: { display: "flex", flexDirection: "column" },
  label: { fontSize: "0.82rem", fontWeight: 600, color: "#374151", marginBottom: 4 },
  inputFull: { padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.875rem", width: "100%", boxSizing: "border-box" },
  textarea: { padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.875rem", resize: "vertical", width: "100%", boxSizing: "border-box" },
  btn: { padding: "0.5rem 1.25rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontWeight: 600 },
};
