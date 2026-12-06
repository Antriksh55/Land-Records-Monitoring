/**
 * MutationsPage — unified page for all 9 mutation types.
 *
 * Citizens  → submit new mutation with dynamic form + document checklist
 * Officers  → review pending mutations, approve/reject
 * All roles → list/filter their mutations
 */
import React, { useEffect, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { listMutations, submitMutation, reviewMutation, getMutationTypes, getMutationHistory } from "../api/mutations";
import { getDocRequirements } from "../api/docRequirements";
import { getMyParcels, uploadDocument } from "../api/documents";
import { useAuthStore } from "../store/authStore";

const STATUS_COLORS = {
  pending: "#d97706", under_review: "#0369a1",
  approved: "#2d6a4f", rejected: "#e53e3e",
  withdrawn: "#9ca3af", document_requested: "#7c3aed",
};

// ── Type-specific form fields ─────────────────────────────────────────────────
const TYPE_FIELDS = {
  sale: [
    { key: "buyer_name",    label: "Buyer Full Name",           req: true },
    { key: "seller_name",   label: "Seller Full Name",          req: true },
    { key: "deed_reg_no",   label: "Sale Deed Registration No.", req: true },
    { key: "reg_date",      label: "Registration Date",         req: true, type: "date" },
    { key: "sub_registrar", label: "Sub-Registrar Office",      req: false },
    { key: "sale_value",    label: "Sale Value (₹)",            req: false },
  ],
  inheritance: [
    { key: "deceased_name",  label: "Deceased Owner's Name",    req: true },
    { key: "dod",            label: "Date of Death",            req: true, type: "date" },
    { key: "relationship",   label: "Applicant's Relationship", req: true },
    { key: "num_heirs",      label: "Number of Legal Heirs",    req: true },
    { key: "other_heirs",    label: "Other Heirs (names)",      req: false },
  ],
  gift: [
    { key: "donor_name",     label: "Donor Full Name",          req: true },
    { key: "recipient_name", label: "Recipient Full Name",      req: true },
    { key: "relationship",   label: "Relationship",             req: true },
    { key: "deed_reg_no",    label: "Gift Deed Reg. No.",       req: true },
    { key: "reg_date",       label: "Registration Date",        req: true, type: "date" },
  ],
  partition: [
    { key: "co_sharers",     label: "Co-sharer Names & Shares", req: true },
    { key: "proposed_div",   label: "Proposed Division",        req: true },
  ],
  will: [
    { key: "testator_name",  label: "Testator's Name",          req: true },
    { key: "beneficiary",    label: "Beneficiary Name",         req: true },
    { key: "execution_date", label: "Date of Execution",        req: true, type: "date" },
    { key: "is_registered",  label: "Is Will Registered?",      req: true, type: "select", options: ["Yes","No"] },
  ],
  court_order: [
    { key: "court_name",     label: "Court Name",               req: true },
    { key: "case_number",    label: "Case Number",              req: true },
    { key: "order_date",     label: "Order / Decree Date",      req: true, type: "date" },
    { key: "parties",        label: "Parties Involved",         req: true },
    { key: "decision_desc",  label: "Description of Decision",  req: true },
  ],
  family_settlement: [
    { key: "members",        label: "Family Members & Relationships", req: true },
    { key: "settlement_terms", label: "Settlement Terms",       req: true },
  ],
  relinquishment: [
    { key: "releasing_party", label: "Releasing Party Name",   req: true },
    { key: "beneficiary",     label: "Beneficiary Name",        req: true },
    { key: "relationship",    label: "Relationship",            req: true },
    { key: "deed_reg_no",     label: "Deed Registration No.",   req: true },
    { key: "reg_date",        label: "Registration Date",       req: true, type: "date" },
  ],
  land_record_correction: [
    { key: "existing_info",  label: "Existing Incorrect Information", req: true },
    { key: "correct_info",   label: "Correct Information",     req: true },
    { key: "discrepancy_desc", label: "Description of Discrepancy", req: true },
    { key: "reason",         label: "Reason for Correction",   req: true },
  ],
};

export default function MutationsPage() {
  const { user }   = useAuthStore();
  const navigate   = useNavigate();
  const isCitizen  = user?.role === "citizen";
  const isOfficer  = ["revenue_officer", "district_collector", "admin"].includes(user?.role);

  // List state
  const [mutations,    setMutations]    = useState([]);
  const [total,        setTotal]        = useState(0);
  const [page,         setPage]         = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading,      setLoading]      = useState(false);
  const [reviewingId,  setReviewingId]  = useState(null);
  const [reviewRemarks,setReviewRemarks]= useState("");

  // Submission state
  const [showForm,     setShowForm]     = useState(false);
  const [mutTypes,     setMutTypes]     = useState([]);
  const [selectedType, setSelectedType] = useState(null);
  const [myParcels,    setMyParcels]    = useState([]);
  const [selectedParcel,setSelectedParcel]= useState("");
  const [typeFields,   setTypeFields]   = useState({});
  const [formAnswers,  setFormAnswers]  = useState({});
  const [requirements, setRequirements] = useState([]);
  const [condQs,       setCondQs]       = useState([]);
  const [uploadedDocs, setUploadedDocs] = useState({});
  const [submitting,   setSubmitting]   = useState(false);
  const [submitMsg,    setSubmitMsg]    = useState("");
  const [newOwner,     setNewOwner]     = useState("");
  const [deedRef,      setDeedRef]      = useState("");
  const [txnDate,      setTxnDate]      = useState("");
  const [remarks,      setRemarks]      = useState("");

  const loadList = useCallback(async () => {
    setLoading(true);
    try {
      const params = { page, page_size: 20 };
      if (statusFilter) params.status = statusFilter;
      const res = await listMutations(params);
      setMutations(res.data.data.results || []);
      setTotal(res.data.data.total || 0);
    } finally { setLoading(false); }
  }, [page, statusFilter]);

  useEffect(() => { loadList(); }, [loadList]);

  // Load mutation types + my parcels when form opens
  useEffect(() => {
    if (showForm && isCitizen) {
      getMutationTypes().then(r => setMutTypes(r.data.data || [])).catch(() => {});
      getMyParcels().then(r => setMyParcels(r.data.data || [])).catch(() => {});
    }
  }, [showForm, isCitizen]);

  // Load requirements when type selected
  useEffect(() => {
    if (!selectedType) return;
    setTypeFields(TYPE_FIELDS[selectedType] || []);
    setFormAnswers({});
    setUploadedDocs({});
    getDocRequirements("mutation", selectedType)
      .then(r => {
        setRequirements(r.data.data.requirements || []);
        setCondQs(r.data.data.conditional_questions || []);
      }).catch(() => {});
  }, [selectedType]);

  // Determine which requirements are applicable given form_answers
  const applicableReqs = requirements.filter(req => {
    if (req.requirement === "mandatory") return true;
    if (req.requirement === "optional")  return true;
    if (req.requirement === "conditional") {
      const ans = formAnswers[req.condition_field];
      return ans === req.condition_value || ans === true && req.condition_value === "yes";
    }
    return true;
  });

  const mandatoryMissing = applicableReqs.filter(
    r => r.requirement === "mandatory" && !uploadedDocs[r.doc_name]
  );

  const handleTypeSelect = (type) => {
    setSelectedType(type);
  };

  const handleCondAnswer = (field, value) => {
    setFormAnswers(prev => ({ ...prev, [field]: value }));
  };

  const handleTypeFieldChange = (key, value) => {
    setTypeFields(prev => prev.map(f => f.key === key ? { ...f, _val: value } : f));
  };

  const handleDocUpload = async (docName, file) => {
    if (!selectedParcel) { alert("Select a parcel first."); return; }
    const fd = new FormData();
    fd.append("file", file);
    fd.append("parcel_id", selectedParcel);
    fd.append("document_type", "other");
    fd.append("title", docName);
    fd.append("description", `Uploaded for mutation ${selectedType}: ${docName}`);
    try {
      const res = await uploadDocument(fd);
      setUploadedDocs(prev => ({ ...prev, [docName]: res.data.data._id }));
    } catch (err) {
      alert(err.response?.data?.message || "Upload failed.");
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setSubmitMsg("");
    if (!selectedParcel) { setSubmitMsg("Select a parcel."); return; }
    if (mandatoryMissing.length > 0) {
      setSubmitMsg(`Upload required documents: ${mandatoryMissing.map(r => r.doc_name).join(", ")}`);
      return;
    }

    const typeSpecificData = {};
    (TYPE_FIELDS[selectedType] || []).forEach(f => {
      if (f._val !== undefined) typeSpecificData[f.key] = f._val;
    });

    setSubmitting(true);
    try {
      const payload = {
        parcel_id:          selectedParcel,
        mutation_type:      selectedType,
        new_owner_id:       newOwner || "",
        deed_reference:     deedRef || `REF-${selectedType.toUpperCase()}-${Date.now()}`,
        transaction_date:   txnDate || new Date().toISOString(),
        document_ids:       Object.values(uploadedDocs),
        remarks:            remarks,
        form_answers:       formAnswers,
        type_specific_data: typeSpecificData,
      };
      const res = await submitMutation(payload);
      setSubmitMsg(`Submitted! Tracking ID: ${res.data.data.tracking_id}`);
      setShowForm(false);
      setSelectedType(null);
      loadList();
    } catch (err) {
      setSubmitMsg(err.response?.data?.message || "Submission failed.");
    } finally { setSubmitting(false); }
  };

  const handleReview = async (id, newStatus) => {
    if (newStatus === "rejected" && !reviewRemarks.trim()) {
      alert("Rejection reason is required.");
      return;
    }
    try {
      await reviewMutation(id, newStatus, reviewRemarks);
      setReviewingId(null);
      setReviewRemarks("");
      loadList();
    } catch (err) {
      alert(err.response?.data?.message || "Review failed.");
    }
  };

  return (
    <div>
      <Navbar />
      <div style={S.page}>

        {/* Header */}
        <div style={S.header}>
          <h1 style={S.heading}>Mutation Requests</h1>
          {isCitizen && (
            <button style={S.newBtn} onClick={() => setShowForm(!showForm)}>
              {showForm ? "✕ Cancel" : "+ Apply for Mutation"}
            </button>
          )}
        </div>

        {/* ── CITIZEN SUBMISSION FORM ─────────────────────────────────────── */}
        {showForm && isCitizen && (
          <div style={S.formCard}>
            {!selectedType ? (
              <>
                <h2 style={S.cardTitle}>Select Mutation Type</h2>
                <div style={S.typeGrid}>
                  {mutTypes.map(t => (
                    <button key={t.value} style={S.typeCard} onClick={() => handleTypeSelect(t.value)}>
                      <div style={S.typeIcon}>{t.icon}</div>
                      <div style={S.typeLabel}>{t.label}</div>
                    </button>
                  ))}
                </div>
              </>
            ) : (
              <form onSubmit={handleSubmit}>
                <div style={S.formHeader}>
                  <h2 style={S.cardTitle}>
                    {mutTypes.find(t => t.value === selectedType)?.icon}{" "}
                    {mutTypes.find(t => t.value === selectedType)?.label}
                  </h2>
                  <button type="button" style={S.backBtn} onClick={() => setSelectedType(null)}>
                    ← Change Type
                  </button>
                </div>

                {/* Parcel selector */}
                <div style={S.fieldGroup}>
                  <label style={S.label}>Select Parcel <span style={S.req}>*</span></label>
                  {myParcels.length === 0 ? (
                    <p style={{ color: "#9ca3af", fontSize: "0.875rem" }}>No parcels found in your name.</p>
                  ) : (
                    <select style={S.inputFull} value={selectedParcel}
                      onChange={e => setSelectedParcel(e.target.value)} required>
                      <option value="">— Select a parcel —</option>
                      {myParcels.map(p => (
                        <option key={p._id} value={p._id}>
                          {p.parcel_id} · Survey {p.survey_number} · {p.village_name}
                        </option>
                      ))}
                    </select>
                  )}
                </div>

                {/* Type-specific fields */}
                {(TYPE_FIELDS[selectedType] || []).length > 0 && (
                  <div style={S.section}>
                    <h3 style={S.sectionTitle}>Application Details</h3>
                    <div style={S.fieldGrid2}>
                      {(TYPE_FIELDS[selectedType] || []).map(f => (
                        <div key={f.key} style={S.fieldGroup}>
                          <label style={S.label}>{f.label} {f.req && <span style={S.req}>*</span>}</label>
                          {f.type === "select" ? (
                            <select style={S.inputFull} value={f._val || ""}
                              onChange={e => handleTypeFieldChange(f.key, e.target.value)}
                              required={f.req}>
                              <option value="">Select…</option>
                              {(f.options||[]).map(o => <option key={o} value={o}>{o}</option>)}
                            </select>
                          ) : (
                            <input style={S.inputFull}
                              type={f.type || "text"}
                              value={f._val || ""}
                              onChange={e => handleTypeFieldChange(f.key, e.target.value)}
                              required={f.req} />
                          )}
                        </div>
                      ))}
                    </div>
                  </div>
                )}

                {/* New owner ID (for most types) */}
                {selectedType !== "land_record_correction" && (
                  <div style={S.fieldGrid2}>
                    <div style={S.fieldGroup}>
                      <label style={S.label}>New Owner User ID</label>
                      <input style={S.inputFull} value={newOwner} onChange={e => setNewOwner(e.target.value)} placeholder="MongoDB user _id of new owner" />
                    </div>
                    <div style={S.fieldGroup}>
                      <label style={S.label}>Deed / Reference No.</label>
                      <input style={S.inputFull} value={deedRef} onChange={e => setDeedRef(e.target.value)} />
                    </div>
                  </div>
                )}

                <div style={S.fieldGrid2}>
                  <div style={S.fieldGroup}>
                    <label style={S.label}>Transaction / Execution Date</label>
                    <input style={S.inputFull} type="date" value={txnDate} onChange={e => setTxnDate(e.target.value)} />
                  </div>
                  <div style={S.fieldGroup}>
                    <label style={S.label}>Remarks (optional)</label>
                    <input style={S.inputFull} value={remarks} onChange={e => setRemarks(e.target.value)} />
                  </div>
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
                                onChange={() => handleCondAnswer(q.field, v)}
                                style={{ marginRight: 4 }} />
                              {v === "yes" ? "Yes" : "No"}
                            </label>
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                )}

                {/* Document requirements */}
                {applicableReqs.length > 0 && (
                  <div style={S.section}>
                    <h3 style={S.sectionTitle}>Required Documents</h3>
                    {applicableReqs.map(req => (
                      <div key={req.doc_name} style={S.docRow}>
                        <div style={S.docInfo}>
                          <span style={{ fontWeight: 600, fontSize: "0.875rem" }}>{req.doc_name}</span>
                          <span style={{ ...S.reqBadge,
                            background: req.requirement === "mandatory" ? "#fef2f2" :
                                        req.requirement === "conditional" ? "#fef3c7" : "#f0fdf4",
                            color: req.requirement === "mandatory" ? "#dc2626" :
                                   req.requirement === "conditional" ? "#92400e" : "#166534",
                          }}>{req.requirement}</span>
                          {req.is_default && <span style={S.defaultBadge}>⚠ Default</span>}
                          <span style={S.docDesc}>{req.description}</span>
                        </div>
                        <div style={S.docUpload}>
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
                      <div style={S.warningBox}>
                        ⚠ Upload required documents before submitting: {mandatoryMissing.map(r => r.doc_name).join(", ")}
                      </div>
                    )}
                  </div>
                )}

                {submitMsg && (
                  <div style={{ ...S.msgBox, borderColor: submitMsg.startsWith("Submitted") ? "#86efac" : "#fca5a5",
                    background: submitMsg.startsWith("Submitted") ? "#dcfce7" : "#fef2f2",
                    color: submitMsg.startsWith("Submitted") ? "#166534" : "#dc2626" }}>
                    {submitMsg}
                  </div>
                )}

                <button type="submit" style={S.submitBtn} disabled={submitting || mandatoryMissing.length > 0}>
                  {submitting ? "Submitting…" : "Submit Mutation Request"}
                </button>
              </form>
            )}
          </div>
        )}

        {/* ── MUTATION LIST ─────────────────────────────────────────────────── */}
        <div style={S.filters}>
          <select style={S.select} value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            {Object.keys(STATUS_COLORS).map(s => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
          </select>
        </div>

        {loading ? <p style={{ color: "#6b7280" }}>Loading…</p> : (
          <div style={S.tableWrapper}>
            <table style={S.table}>
              <thead>
                <tr>{["Application ID", "Type", "Parcel", "Status", "Submitted", "Tracking ID", "Actions"].map(h =>
                  <th key={h} style={S.th}>{h}</th>)}
                </tr>
              </thead>
              <tbody>
                {mutations.map(m => (
                  <tr key={m._id} style={S.tr}>
                    <td style={S.td}>{m.application_id}</td>
                    <td style={S.td}><span style={{ textTransform: "capitalize" }}>{m.mutation_type?.replace(/_/g, " ")}</span></td>
                    <td style={S.td}>{String(m.parcel_id).substring(0, 8)}…</td>
                    <td style={S.td}>
                      <span style={{ ...S.badge, background: STATUS_COLORS[m.status] || "#6b7280" }}>
                        {m.status?.replace(/_/g, " ")}
                      </span>
                    </td>
                    <td style={S.td}>{m.submitted_at ? new Date(m.submitted_at).toLocaleDateString("en-IN") : "—"}</td>
                    <td style={S.td}><code style={{ fontSize: "0.75rem" }}>{m.tracking_id || "—"}</code></td>
                    <td style={S.td}>
                      <button style={S.viewBtn} onClick={() => navigate(`/mutations/${m._id}`)}>Details</button>
                      {isOfficer && m.status === "pending" && (
                        reviewingId === m._id ? (
                          <span style={{ display: "flex", gap: 4, marginTop: 4 }}>
                            <input style={{ ...S.inputFull, fontSize: "0.75rem", padding: "2px 6px" }}
                              placeholder="Reason (required for reject)…"
                              value={reviewRemarks} onChange={e => setReviewRemarks(e.target.value)} />
                            <button style={{ ...S.actionBtn, background: "#2d6a4f" }} onClick={() => handleReview(m._id, "approved")}>✓</button>
                            <button style={{ ...S.actionBtn, background: "#e53e3e" }} onClick={() => handleReview(m._id, "rejected")}>✕</button>
                            <button style={{ ...S.actionBtn, background: "#9ca3af" }} onClick={() => setReviewingId(null)}>–</button>
                          </span>
                        ) : (
                          <button style={{ ...S.actionBtn, marginLeft: 4 }} onClick={() => { setReviewingId(m._id); setReviewRemarks(""); }}>Review</button>
                        )
                      )}
                    </td>
                  </tr>
                ))}
                {mutations.length === 0 && (
                  <tr><td colSpan={7} style={{ ...S.td, textAlign: "center", color: "#9ca3af", padding: "2rem" }}>
                    {isCitizen ? "You haven't submitted any mutation requests yet." : "No mutations found."}
                  </td></tr>
                )}
              </tbody>
            </table>
            <div style={S.pagination}>
              <button disabled={page === 1} onClick={() => setPage(p => p-1)} style={S.pageBtn}>← Prev</button>
              <span style={{ padding: "0 1rem" }}>Page {page} · {total} total</span>
              <button disabled={page*20 >= total} onClick={() => setPage(p => p+1)} style={S.pageBtn}>Next →</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

const S = {
  page:    { padding: "1.5rem", maxWidth: 1300, margin: "0 auto" },
  header:  { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" },
  heading: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  newBtn:  { padding: "0.5rem 1.25rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 7, cursor: "pointer", fontWeight: 600 },
  formCard:{ background: "#fff", borderRadius: 10, padding: "1.5rem", boxShadow: "0 2px 12px rgba(0,0,0,0.1)", marginBottom: "1.25rem" },
  cardTitle: { fontWeight: 700, color: "#1a365d", fontSize: "1.1rem", margin: "0 0 1rem" },
  formHeader: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem" },
  backBtn: { padding: "0.3rem 0.75rem", background: "#f1f5f9", border: "1px solid #e2e8f0", borderRadius: 5, cursor: "pointer", fontSize: "0.8rem" },
  typeGrid:{ display: "grid", gridTemplateColumns: "repeat(auto-fill,minmax(160px,1fr))", gap: "0.75rem" },
  typeCard:{ background: "#f8fafc", border: "2px solid #e2e8f0", borderRadius: 10, padding: "1rem", cursor: "pointer", textAlign: "center", transition: "all 0.15s" },
  typeIcon:{ fontSize: "2rem", marginBottom: "0.4rem" },
  typeLabel:{ fontSize: "0.82rem", fontWeight: 600, color: "#1a365d" },
  section: { marginTop: "1.25rem", marginBottom: "0.75rem" },
  sectionTitle: { fontWeight: 700, color: "#374151", fontSize: "0.9rem", marginBottom: "0.75rem", borderBottom: "1px solid #f3f4f6", paddingBottom: 6 },
  fieldGrid2: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem", marginBottom: "0.75rem" },
  fieldGroup: { marginBottom: "0.75rem" },
  label:   { display: "block", fontSize: "0.82rem", fontWeight: 600, color: "#374151", marginBottom: 4 },
  req:     { color: "#e53e3e" },
  inputFull: { width: "100%", padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.875rem", boxSizing: "border-box" },
  condQ:   { marginBottom: "0.75rem", padding: "0.75rem", background: "#f8fafc", borderRadius: 7, border: "1px solid #e2e8f0" },
  docRow:  { display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.6rem 0", borderBottom: "1px solid #f3f4f6" },
  docInfo: { flex: 1, display: "flex", flexWrap: "wrap", alignItems: "center", gap: "0.4rem" },
  reqBadge:{ padding: "1px 7px", borderRadius: 10, fontSize: "0.72rem", fontWeight: 600 },
  defaultBadge: { background: "#fef3c7", color: "#92400e", padding: "1px 7px", borderRadius: 10, fontSize: "0.68rem" },
  docDesc: { color: "#9ca3af", fontSize: "0.75rem", width: "100%" },
  docUpload: { flexShrink: 0 },
  uploadLabel: { padding: "3px 10px", background: "#eff6ff", color: "#1d4ed8", border: "1px solid #bfdbfe", borderRadius: 5, cursor: "pointer", fontSize: "0.8rem" },
  warningBox: { background: "#fef3c7", border: "1px solid #fcd34d", color: "#92400e", borderRadius: 7, padding: "8px 12px", fontSize: "0.825rem", marginTop: "0.5rem" },
  msgBox:  { borderRadius: 7, padding: "10px 14px", fontSize: "0.875rem", border: "1px solid", marginBottom: "0.75rem" },
  submitBtn: { padding: "0.65rem 2rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 7, cursor: "pointer", fontWeight: 700, fontSize: "1rem" },
  filters: { display: "flex", gap: "0.75rem", marginBottom: "0.75rem" },
  select:  { padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.875rem" },
  tableWrapper: { background: "#fff", borderRadius: 8, boxShadow: "0 1px 6px rgba(0,0,0,0.08)", overflow: "auto" },
  table:   { width: "100%", borderCollapse: "collapse" },
  th:      { padding: "0.65rem 0.75rem", background: "#f9fafb", textAlign: "left", fontSize: "0.75rem", color: "#6b7280", fontWeight: 600, borderBottom: "1px solid #e5e7eb" },
  tr:      { borderBottom: "1px solid #f3f4f6" },
  td:      { padding: "0.65rem 0.75rem", fontSize: "0.825rem" },
  badge:   { color: "#fff", padding: "2px 8px", borderRadius: 12, fontSize: "0.75rem" },
  viewBtn: { padding: "3px 8px", background: "#eff6ff", color: "#1d4ed8", border: "1px solid #bfdbfe", borderRadius: 4, cursor: "pointer", fontSize: "0.75rem" },
  actionBtn: { padding: "3px 8px", background: "#1a365d", color: "#fff", border: "none", borderRadius: 4, cursor: "pointer", fontSize: "0.75rem" },
  pagination: { display: "flex", justifyContent: "center", alignItems: "center", padding: "0.75rem", fontSize: "0.875rem" },
  pageBtn: { padding: "0.3rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 4, cursor: "pointer", background: "#fff" },
};
