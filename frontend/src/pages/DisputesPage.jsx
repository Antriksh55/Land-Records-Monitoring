/**
 * DisputesPage — all 10 dispute types with dynamic document requirements.
 * Citizens: file new dispute with type-specific form
 * Officers: investigate/resolve
 */
import React, { useEffect, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { listDisputes, fileDispute, updateDispute, getDisputeTypes } from "../api/disputes";
import { getDocRequirements } from "../api/docRequirements";
import { getMyParcels, uploadDocument } from "../api/documents";
import { useAuthStore } from "../store/authStore";

const STATUS_COLORS = {
  open: "#e53e3e", under_investigation: "#d97706",
  resolved: "#2d6a4f", closed: "#9ca3af"
};

// Type-specific form fields for each dispute type
const DISPUTE_FIELDS = {
  ownership: [
    { key: "claim_basis",    label: "Basis of Your Ownership Claim", req: true },
    { key: "recorded_owner", label: "Currently Recorded Owner's Name", req: true },
    { key: "opposing_party", label: "Opposing Party Details (if known)", req: false },
    { key: "pending_case",   label: "Pending Court Case Details (if any)", req: false },
  ],
  encroachment: [
    { key: "encroach_location", label: "Location of Alleged Encroachment", req: true },
    { key: "encroach_party",    label: "Alleged Encroaching Party (if known)", req: false },
    { key: "affected_area",     label: "Approximate Affected Area (sq. m.)", req: false },
  ],
  family_property: [
    { key: "deceased_name",  label: "Deceased Owner's Name (if applicable)", req: false },
    { key: "relationship",   label: "Your Relationship in the Family", req: true },
    { key: "dispute_nature", label: "Nature of Family Dispute", req: true },
    { key: "court_case",     label: "Existing Court Proceedings (if any)", req: false },
  ],
  boundary: [
    { key: "neighbor_parcel", label: "Neighboring Parcel ID / Owner (if known)", req: false },
    { key: "boundary_desc",   label: "Description of Boundary Disagreement", req: true },
  ],
  fraudulent_mutation: [
    { key: "mutation_number", label: "Disputed Mutation Number", req: true },
    { key: "prev_owner",      label: "Previous Recorded Owner", req: true },
    { key: "current_owner",   label: "Current Recorded Owner", req: true },
    { key: "discovery_date",  label: "Date of Discovery", req: true, type: "date" },
    { key: "fraud_desc",      label: "Description of Suspected Fraud", req: true },
  ],
  possession: [
    { key: "possessor",        label: "Person Currently in Possession (if known)", req: false },
    { key: "conflict_desc",    label: "Description of Possession Conflict", req: true },
    { key: "issue_start_date", label: "Date/Period When Issue Began", req: false, type: "date" },
  ],
  government_encroachment: [
    { key: "govt_land_details", label: "Government Land Parcel Details / Khasra", req: true },
    { key: "encroach_desc",     label: "Description of Encroachment", req: true },
  ],
  land_record_manipulation: [
    { key: "original_record",   label: "Original Record Details", req: true },
    { key: "modified_record",   label: "Current Modified Record Details", req: true },
    { key: "mutation_numbers",  label: "Relevant Mutation Numbers", req: false },
    { key: "manipulation_desc", label: "Description of Suspected Changes", req: true },
  ],
  double_registration: [
    { key: "deed1_no",    label: "First Deed Registration Number", req: true },
    { key: "deed1_date",  label: "First Deed Registration Date",   req: true, type: "date" },
    { key: "deed2_no",    label: "Second Deed Registration Number",req: true },
    { key: "deed2_date",  label: "Second Deed Registration Date",  req: true, type: "date" },
    { key: "parties",     label: "Parties Involved",               req: true },
  ],
  right_of_way: [
    { key: "access_route", label: "Description of Access Route", req: true },
    { key: "obstruction",  label: "Nature of Obstruction / Dispute", req: true },
  ],
};

export default function DisputesPage() {
  const { user } = useAuthStore();
  const navigate  = useNavigate();
  const isCitizen = user?.role === "citizen";
  const isOfficer = ["revenue_officer", "district_collector", "admin"].includes(user?.role);

  const [disputes,     setDisputes]     = useState([]);
  const [total,        setTotal]        = useState(0);
  const [page,         setPage]         = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading,      setLoading]      = useState(false);

  const [showForm,     setShowForm]     = useState(false);
  const [dispTypes,    setDispTypes]    = useState([]);
  const [selectedType, setSelectedType] = useState(null);
  const [myParcels,    setMyParcels]    = useState([]);
  const [selectedParcel, setSelectedParcel] = useState("");
  const [description,  setDescription]  = useState("");
  const [typeFields,   setTypeFields]   = useState([]);
  const [formAnswers,  setFormAnswers]  = useState({});
  const [requirements, setRequirements] = useState([]);
  const [condQs,       setCondQs]       = useState([]);
  const [uploadedDocs, setUploadedDocs] = useState({});
  const [submitting,   setSubmitting]   = useState(false);
  const [submitMsg,    setSubmitMsg]    = useState("");

  const loadList = useCallback(async () => {
    setLoading(true);
    try {
      const params = { page, page_size: 20 };
      if (statusFilter) params.status = statusFilter;
      const res = await listDisputes(params);
      setDisputes(res.data.data.results || []);
      setTotal(res.data.data.total || 0);
    } finally { setLoading(false); }
  }, [page, statusFilter]);

  useEffect(() => { loadList(); }, [loadList]);

  useEffect(() => {
    if (showForm && isCitizen) {
      getDisputeTypes().then(r => setDispTypes(r.data.data || [])).catch(() => {});
      getMyParcels().then(r => setMyParcels(r.data.data || [])).catch(() => {});
    }
  }, [showForm, isCitizen]);

  useEffect(() => {
    if (!selectedType) return;
    setTypeFields(DISPUTE_FIELDS[selectedType] || []);
    setFormAnswers({});
    setUploadedDocs({});
    getDocRequirements("dispute", selectedType)
      .then(r => {
        setRequirements(r.data.data.requirements || []);
        setCondQs(r.data.data.conditional_questions || []);
      }).catch(() => {});
  }, [selectedType]);

  const applicableReqs = requirements.filter(req => {
    if (req.requirement !== "conditional") return true;
    const ans = formAnswers[req.condition_field];
    return ans === req.condition_value || (ans === true && req.condition_value === "yes");
  });

  const mandatoryMissing = applicableReqs.filter(
    r => r.requirement === "mandatory" && !uploadedDocs[r.doc_name]
  );

  const handleDocUpload = async (docName, file) => {
    if (!selectedParcel) { alert("Select a parcel first."); return; }
    const fd = new FormData();
    fd.append("file", file);
    fd.append("parcel_id", selectedParcel);
    fd.append("document_type", "other");
    fd.append("title", docName);
    try {
      const res = await uploadDocument(fd);
      setUploadedDocs(prev => ({ ...prev, [docName]: res.data.data._id }));
    } catch (err) { alert(err.response?.data?.message || "Upload failed."); }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitMsg("");
    if (!selectedParcel) { setSubmitMsg("Select a parcel."); return; }
    if (!description.trim()) { setSubmitMsg("Provide a description."); return; }
    if (mandatoryMissing.length > 0) {
      setSubmitMsg(`Upload required documents: ${mandatoryMissing.map(r => r.doc_name).join(", ")}`);
      return;
    }
    const typeData = {};
    (DISPUTE_FIELDS[selectedType] || []).forEach(f => {
      if (f._val !== undefined) typeData[f.key] = f._val;
    });
    setSubmitting(true);
    try {
      const payload = {
        parcel_id:    selectedParcel,
        dispute_type: selectedType,
        description:  description,
        document_ids: Object.values(uploadedDocs),
        form_answers: formAnswers,
        type_specific_data: typeData,
      };
      const res = await fileDispute(payload);
      setSubmitMsg(`Filed! Tracking ID: ${res.data.data.tracking_id}`);
      setShowForm(false);
      setSelectedType(null);
      loadList();
    } catch (err) {
      setSubmitMsg(err.response?.data?.message || "Filing failed.");
    } finally { setSubmitting(false); }
  };

  const handleStatusUpdate = async (id, newStatus) => {
    const remarks = newStatus === "resolved" ? prompt("Public remarks for resolution (required):") : "";
    if (newStatus === "resolved" && !remarks?.trim()) return;
    await updateDispute(id, { status: newStatus, public_remarks: remarks || "" });
    loadList();
  };

  return (
    <div>
      <Navbar />
      <div style={S.page}>
        <div style={S.header}>
          <h1 style={S.heading}>Land Disputes</h1>
          {isCitizen && (
            <button style={S.newBtn} onClick={() => setShowForm(!showForm)}>
              {showForm ? "✕ Cancel" : "+ Raise Dispute"}
            </button>
          )}
        </div>

        {/* ── DISPUTE FILING FORM ──────────────────────────────────────────── */}
        {showForm && isCitizen && (
          <div style={S.formCard}>
            {!selectedType ? (
              <>
                <h2 style={S.cardTitle}>Select Dispute Type</h2>
                <div style={S.typeGrid}>
                  {dispTypes.map(t => (
                    <button key={t.value} style={S.typeCard} onClick={() => setSelectedType(t.value)}>
                      <div style={S.typeLabel}>{t.label}</div>
                    </button>
                  ))}
                </div>
              </>
            ) : (
              <form onSubmit={handleSubmit}>
                <div style={S.formHeader}>
                  <h2 style={S.cardTitle}>
                    {dispTypes.find(t => t.value === selectedType)?.label}
                  </h2>
                  <button type="button" style={S.backBtn} onClick={() => setSelectedType(null)}>
                    ← Change Type
                  </button>
                </div>

                {/* Parcel */}
                <div style={S.fieldGroup}>
                  <label style={S.label}>Affected Parcel <span style={S.req}>*</span></label>
                  <select style={S.inputFull} value={selectedParcel}
                    onChange={e => setSelectedParcel(e.target.value)} required>
                    <option value="">— Select a parcel —</option>
                    {myParcels.map(p => (
                      <option key={p._id} value={p._id}>
                        {p.parcel_id} · Survey {p.survey_number} · {p.village_name}
                      </option>
                    ))}
                  </select>
                </div>

                {/* Type-specific fields */}
                {(DISPUTE_FIELDS[selectedType] || []).length > 0 && (
                  <div style={S.section}>
                    <h3 style={S.sectionTitle}>Dispute Details</h3>
                    <div style={S.fieldGrid2}>
                      {(DISPUTE_FIELDS[selectedType] || []).map(f => (
                        <div key={f.key} style={S.fieldGroup}>
                          <label style={S.label}>{f.label} {f.req && <span style={S.req}>*</span>}</label>
                          <input style={S.inputFull}
                            type={f.type || "text"}
                            value={f._val || ""}
                            onChange={e => {
                              const val = e.target.value;
                              setTypeFields(prev => prev.map(x => x.key === f.key ? { ...x, _val: val } : x));
                            }}
                            required={f.req} />
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                <div style={S.fieldGroup}>
                  <label style={S.label}>Description / Additional Details <span style={S.req}>*</span></label>
                  <textarea style={{ ...S.inputFull, minHeight: 80 }} rows={3}
                    value={description} onChange={e => setDescription(e.target.value)} required />
                </div>

                {/* Conditional questions */}
                {condQs.length > 0 && (
                  <div style={S.section}>
                    <h3 style={S.sectionTitle}>Additional Questions</h3>
                    {condQs.map(q => (
                      <div key={q.field} style={S.condQ}>
                        <label style={S.label}>{q.question}</label>
                        <div style={{ display: "flex", gap: "1rem" }}>
                          {["yes","no"].map(v => (
                            <label key={v} style={{ cursor: "pointer", fontSize: "0.875rem" }}>
                              <input type="radio" name={q.field} value={v}
                                checked={formAnswers[q.field] === v}
                                onChange={() => setFormAnswers(prev => ({ ...prev, [q.field]: v }))}
                                style={{ marginRight: 4 }} />
                              {v === "yes" ? "Yes" : "No"}
                            </label>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {/* Documents */}
                {applicableReqs.length > 0 && (
                  <div style={S.section}>
                    <h3 style={S.sectionTitle}>Required Documents</h3>
                    {applicableReqs.map(req => (
                      <div key={req.doc_name} style={S.docRow}>
                        <div style={S.docInfo}>
                          <span style={{ fontWeight: 600, fontSize: "0.875rem" }}>{req.doc_name}</span>
                          <span style={{ ...S.reqBadge,
                            background: req.requirement === "mandatory" ? "#fef2f2" : req.requirement === "conditional" ? "#fef3c7" : "#f0fdf4",
                            color: req.requirement === "mandatory" ? "#dc2626" : req.requirement === "conditional" ? "#92400e" : "#166534",
                          }}>{req.requirement}</span>
                          <span style={S.docDesc}>{req.description}</span>
                        </div>
                        <div>
                          {uploadedDocs[req.doc_name] ? (
                            <span style={{ color: "#2d6a4f", fontSize: "0.8rem" }}>✓ Uploaded</span>
                          ) : (
                            <label style={S.uploadLabel}>
                              📎 Upload
                              <input type="file" style={{ display: "none" }}
                                accept=".pdf,.jpg,.jpeg,.png"
                                onChange={e => e.target.files[0] && handleDocUpload(req.doc_name, e.target.files[0])} />
                            </label>
                          )}
                        </div>
                      </div>
                    ))}
                    {mandatoryMissing.length > 0 && (
                      <div style={S.warningBox}>⚠ Required: {mandatoryMissing.map(r => r.doc_name).join(", ")}</div>
                    )}
                  </div>
                )}

                {submitMsg && (
                  <div style={{ ...S.msgBox,
                    borderColor: submitMsg.startsWith("Filed") ? "#86efac" : "#fca5a5",
                    background: submitMsg.startsWith("Filed") ? "#dcfce7" : "#fef2f2",
                    color: submitMsg.startsWith("Filed") ? "#166534" : "#dc2626" }}>
                    {submitMsg}
                  </div>
                )}

                <button type="submit" style={S.submitBtn}
                  disabled={submitting || mandatoryMissing.length > 0}>
                  {submitting ? "Submitting…" : "File Dispute"}
                </button>
              </form>
            )}
          </div>
        )}

        {/* ── DISPUTE LIST ─────────────────────────────────────────────────── */}
        <div style={S.filters}>
          <select style={S.select} value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            {Object.keys(STATUS_COLORS).map(s => <option key={s} value={s}>{s.replace(/_/g," ")}</option>)}
          </select>
        </div>
        {loading ? <p style={{ color: "#6b7280" }}>Loading…</p> : (
          <div style={S.tableWrapper}>
            <table style={S.table}>
              <thead>
                <tr>{["Dispute ID","Type","Status","Filed","Tracking ID","Actions"].map(h => <th key={h} style={S.th}>{h}</th>)}</tr>
              </thead>
              <tbody>
                {disputes.map(d => (
                  <tr key={d._id} style={{ ...S.tr, cursor: "pointer" }}
                    onClick={() => navigate(`/disputes/${d._id}`)}>
                    <td style={S.td}>
                      <span style={{ color: "#1a365d", fontWeight: 600, fontSize: "0.82rem" }}>{d.dispute_id}</span>
                    </td>
                    <td style={S.td}><span style={{ textTransform: "capitalize" }}>{d.dispute_type?.replace(/_/g," ")}</span></td>
                    <td style={S.td}><span style={{ ...S.badge, background: STATUS_COLORS[d.status] || "#6b7280" }}>{d.status?.replace(/_/g," ")}</span></td>
                    <td style={S.td}>{d.filed_at ? new Date(d.filed_at).toLocaleDateString("en-IN") : "—"}</td>
                    <td style={S.td}><code style={{ fontSize: "0.75rem" }}>{d.tracking_id || "—"}</code></td>
                    <td style={S.td} onClick={e => e.stopPropagation()}>
                      <div style={{ display: "flex", gap: "0.3rem", flexWrap: "wrap" }}>
                        <button style={S.viewBtn} onClick={() => navigate(`/disputes/${d._id}`)}>
                          🔍 Details
                        </button>
                        {isOfficer && d.status === "open" && (
                          <button style={S.actionBtn} onClick={() => handleStatusUpdate(d._id, "under_investigation")}>Investigate</button>
                        )}
                        {isOfficer && d.status === "under_investigation" && (
                          <button style={{ ...S.actionBtn, background: "#2d6a4f" }} onClick={() => handleStatusUpdate(d._id, "resolved")}>Resolve</button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
                {disputes.length === 0 && (
                  <tr><td colSpan={6} style={{ ...S.td, textAlign: "center", color: "#9ca3af", padding: "2rem" }}>
                    {isCitizen ? "You haven't filed any disputes yet." : "No disputes found."}
                  </td></tr>
                )}
              </tbody>
            </table>
            <div style={S.pagination}>
              <button disabled={page===1} onClick={() => setPage(p=>p-1)} style={S.pageBtn}>← Prev</button>
              <span style={{ padding: "0 1rem" }}>Page {page} · {total} total</span>
              <button disabled={page*20>=total} onClick={() => setPage(p=>p+1)} style={S.pageBtn}>Next →</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

const S = {
  page: { padding: "1.5rem", maxWidth: 1300, margin: "0 auto" },
  header: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" },
  heading: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  newBtn: { padding: "0.5rem 1.25rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 7, cursor: "pointer", fontWeight: 600 },
  formCard: { background: "#fff", borderRadius: 10, padding: "1.5rem", boxShadow: "0 2px 12px rgba(0,0,0,0.1)", marginBottom: "1.25rem" },
  cardTitle: { fontWeight: 700, color: "#1a365d", fontSize: "1.1rem", margin: "0 0 1rem" },
  formHeader: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" },
  backBtn: { padding: "0.3rem 0.75rem", background: "#f1f5f9", border: "1px solid #e2e8f0", borderRadius: 5, cursor: "pointer", fontSize: "0.8rem" },
  typeGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fill,minmax(180px,1fr))", gap: "0.6rem" },
  typeCard: { background: "#f8fafc", border: "2px solid #e2e8f0", borderRadius: 8, padding: "0.9rem", cursor: "pointer", textAlign: "center" },
  typeLabel: { fontSize: "0.82rem", fontWeight: 600, color: "#1a365d" },
  section: { marginTop: "1rem" },
  sectionTitle: { fontWeight: 700, color: "#374151", fontSize: "0.9rem", marginBottom: "0.6rem", borderBottom: "1px solid #f3f4f6", paddingBottom: 5 },
  fieldGrid2: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" },
  fieldGroup: { marginBottom: "0.6rem" },
  label: { display: "block", fontSize: "0.82rem", fontWeight: 600, color: "#374151", marginBottom: 4 },
  req: { color: "#e53e3e" },
  inputFull: { width: "100%", padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.875rem", boxSizing: "border-box" },
  condQ: { marginBottom: "0.6rem", padding: "0.6rem", background: "#f8fafc", borderRadius: 7, border: "1px solid #e2e8f0" },
  docRow: { display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.5rem 0", borderBottom: "1px solid #f3f4f6" },
  docInfo: { flex: 1, display: "flex", flexWrap: "wrap", alignItems: "center", gap: "0.4rem" },
  reqBadge: { padding: "1px 7px", borderRadius: 10, fontSize: "0.72rem", fontWeight: 600 },
  docDesc: { color: "#9ca3af", fontSize: "0.75rem", width: "100%" },
  uploadLabel: { padding: "3px 10px", background: "#eff6ff", color: "#1d4ed8", border: "1px solid #bfdbfe", borderRadius: 5, cursor: "pointer", fontSize: "0.8rem" },
  warningBox: { background: "#fef3c7", border: "1px solid #fcd34d", color: "#92400e", borderRadius: 7, padding: "8px 12px", fontSize: "0.825rem", marginTop: "0.5rem" },
  msgBox: { borderRadius: 7, padding: "10px 14px", fontSize: "0.875rem", border: "1px solid", marginBottom: "0.75rem" },
  submitBtn: { padding: "0.65rem 2rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 7, cursor: "pointer", fontWeight: 700, fontSize: "1rem", marginTop: "0.75rem" },
  filters: { display: "flex", gap: "0.75rem", marginBottom: "0.75rem" },
  select: { padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.875rem" },
  tableWrapper: { background: "#fff", borderRadius: 8, boxShadow: "0 1px 6px rgba(0,0,0,0.08)", overflow: "auto" },
  table: { width: "100%", borderCollapse: "collapse" },
  th: { padding: "0.65rem 0.75rem", background: "#f9fafb", textAlign: "left", fontSize: "0.75rem", color: "#6b7280", fontWeight: 600, borderBottom: "1px solid #e5e7eb" },
  tr: { borderBottom: "1px solid #f3f4f6" },
  td: { padding: "0.65rem 0.75rem", fontSize: "0.825rem" },
  badge: { color: "#fff", padding: "2px 8px", borderRadius: 12, fontSize: "0.75rem" },
  viewBtn: { padding: "3px 9px", background: "#eff6ff", color: "#1d4ed8", border: "1px solid #bfdbfe", borderRadius: 4, cursor: "pointer", fontSize: "0.78rem", fontWeight: 600 },
  actionBtn: { padding: "3px 8px", background: "#1a365d", color: "#fff", border: "none", borderRadius: 4, cursor: "pointer", fontSize: "0.8rem" },
  pagination: { display: "flex", justifyContent: "center", alignItems: "center", padding: "0.75rem", fontSize: "0.875rem" },
  pageBtn: { padding: "0.3rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 4, cursor: "pointer", background: "#fff" },
};
