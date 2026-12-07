/**
 * MutationDetailPage — full case-handling page for Revenue Officers.
 * Also accessible by citizens (own mutations only) and DC/Admin.
 *
 * Sections:
 *  1. Application overview + status
 *  2. Land parcel details + govt record search
 *  3. Document verification checklist
 *  4. Case messages (citizen ↔ officer)
 *  5. Officer remarks / verification findings
 *  6. Mutation history timeline
 *  7. Officer actions (request doc, escalate, approve/reject)
 */
import React, { useEffect, useState, useRef } from "react";
import { useParams, useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import {
  getMutationOfficerDetail, getCaseMessages, sendCaseMessage,
  getCaseRemarks, addCaseRemark, escalateToCollector, searchGovtLandRecord,
} from "../api/cases";
import { reviewMutation, requestDocument, respondDocument } from "../api/mutations";
import { useAuthStore } from "../store/authStore";

const STATUS_COLORS = {
  pending: "#d97706", under_review: "#0369a1", approved: "#2d6a4f",
  rejected: "#e53e3e", withdrawn: "#9ca3af",
};

const VERIFICATION_OPTIONS = [
  { value: "verified",                   label: "✓ Verified" },
  { value: "discrepancy_found",          label: "⚠ Discrepancy Found" },
  { value: "not_verified",               label: "✕ Not Verified" },
  { value: "further_verification_required", label: "🔍 Further Verification Required" },
  { value: "not_applicable",             label: "— Not Applicable" },
];

export default function MutationDetailPage() {
  const { mutationId } = useParams();
  const navigate       = useNavigate();
  const { user }       = useAuthStore();

  const isOfficer = ["revenue_officer", "district_collector", "admin"].includes(user?.role);
  const isCitizen = user?.role === "citizen";

  const [data,         setData]         = useState(null);
  const [loading,      setLoading]      = useState(true);
  const [activeTab,    setActiveTab]    = useState("overview");
  const [messages,     setMessages]     = useState([]);
  const [remarks,      setRemarks]      = useState([]);
  const [newMessage,   setNewMessage]   = useState("");
  const [isInternal,   setIsInternal]   = useState(false);
  const [sending,      setSending]      = useState(false);
  const [govtRecords,  setGovtRecords]  = useState(null);
  const [govtLoading,  setGovtLoading]  = useState(false);
  const [actionMsg,    setActionMsg]    = useState("");

  // Remark form
  const [remarkText,   setRemarkText]   = useState("");
  const [remarkType,   setRemarkType]   = useState("general");
  const [verifyField,  setVerifyField]  = useState("");
  const [verifyStatus, setVerifyStatus] = useState("");
  const [remarkPublic, setRemarkPublic] = useState(false);
  const [nextAction,   setNextAction]   = useState("");
  const [addingRemark, setAddingRemark] = useState(false);

  // Escalation form
  const [showEscForm,  setShowEscForm]  = useState(false);
  const [escReason,    setEscReason]    = useState("");
  const [escPriority,  setEscPriority]  = useState("normal");
  const [escActions,   setEscActions]   = useState("");
  const [escRecommend, setEscRecommend] = useState("");
  const [escalating,   setEscalating]   = useState(false);

  // Doc request form
  const [showDocReq,   setShowDocReq]   = useState(false);
  const [docName,      setDocName]      = useState("");
  const [docReason,    setDocReason]    = useState("");
  const [docDays,      setDocDays]      = useState(7);
  const [requestingDoc,setRequestingDoc]= useState(false);

  // Review
  const [reviewStatus, setReviewStatus] = useState("");
  const [reviewRemarks,setReviewRemarks]= useState("");
  const [reviewing,    setReviewing]    = useState(false);

  // Citizen document response
  const [respondingIdx, setRespondingIdx] = useState(null);  // which request index
  const [respondFile,   setRespondFile]   = useState(null);
  const [respondDocType,setRespondDocType]= useState("other");
  const [submittingDoc, setSubmittingDoc] = useState(false);

  const fileInputRefs = {};
  const msgEndRef = useRef(null);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [detRes, msgRes, remRes] = await Promise.all([
        getMutationOfficerDetail(mutationId),
        getCaseMessages("mutation", mutationId).catch(() => ({ data: { data: [] } })),
        getCaseRemarks("mutation", mutationId).catch(() => ({ data: { data: [] } })),
      ]);
      setData(detRes.data.data);
      setMessages(msgRes.data.data || []);
      setRemarks(remRes.data.data || []);
      // Citizens land directly on the "Documents Needed" tab when requests are pending
      if (user?.role === "citizen" && (detRes.data.data?.document_requests || []).some(r => r.status === "pending")) {
        setActiveTab("docs_needed");
      }
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  };

  useEffect(() => { loadAll(); }, [mutationId]);
  useEffect(() => { msgEndRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!newMessage.trim()) return;
    setSending(true);
    try {
      await sendCaseMessage("mutation", mutationId, {
        message: newMessage, is_internal: isInternal
      });
      setNewMessage("");
      const r = await getCaseMessages("mutation", mutationId);
      setMessages(r.data.data || []);
    } catch (err) { setActionMsg(err.response?.data?.message || "Send failed."); }
    finally { setSending(false); }
  };

  const handleAddRemark = async (e) => {
    e.preventDefault();
    setAddingRemark(true);
    try {
      await addCaseRemark("mutation", mutationId, {
        remark: remarkText, remark_type: remarkType,
        verification_field: verifyField, verification_status: verifyStatus,
        is_public: remarkPublic, next_action: nextAction,
      });
      setRemarkText(""); setVerifyField(""); setVerifyStatus(""); setNextAction("");
      const r = await getCaseRemarks("mutation", mutationId);
      setRemarks(r.data.data || []);
      setActionMsg("Remark recorded.");
    } catch (err) { setActionMsg(err.response?.data?.message || "Failed to add remark."); }
    finally { setAddingRemark(false); }
  };

  const handleEscalate = async (e) => {
    e.preventDefault();
    setEscalating(true);
    try {
      const r = await escalateToCollector("mutation", mutationId, {
        reason: escReason, priority: escPriority,
        actions_taken: escActions, recommendation: escRecommend,
      });
      setActionMsg(r.data.message);
      setShowEscForm(false);
      loadAll();
    } catch (err) { setActionMsg(err.response?.data?.message || "Escalation failed."); }
    finally { setEscalating(false); }
  };

  const handleRequestDoc = async (e) => {
    e.preventDefault();
    setRequestingDoc(true);
    try {
      await requestDocument(mutationId, {
        document_name: docName, reason: docReason, deadline_days: docDays,
      });
      setActionMsg("Document request sent to citizen.");
      setShowDocReq(false);
      setDocName(""); setDocReason("");
    } catch (err) { setActionMsg(err.response?.data?.message || "Request failed."); }
    finally { setRequestingDoc(false); }
  };

  const handleReview = async () => {
    if (!reviewStatus) { setActionMsg("Select a status."); return; }
    setReviewing(true);
    try {
      await reviewMutation(mutationId, reviewStatus, reviewRemarks);
      setActionMsg(`Status updated to ${reviewStatus}.`);
      setReviewStatus(""); setReviewRemarks("");
      loadAll();
    } catch (err) { setActionMsg(err.response?.data?.message || "Review failed."); }
    finally { setReviewing(false); }
  };

  const handleRespondDoc = async (requestIndex) => {
    if (!respondFile) { setActionMsg("Please select a file to upload."); return; }
    setSubmittingDoc(true);
    try {
      const fd = new FormData();
      fd.append("file", respondFile);
      fd.append("document_type", respondDocType);
      fd.append("request_index", requestIndex);
      await respondDocument(mutationId, requestIndex, fd);
      setActionMsg("Document submitted successfully. The officer has been notified.");
      setRespondingIdx(null);
      setRespondFile(null);
      loadAll();
    } catch (err) {
      setActionMsg(err.response?.data?.message || "Upload failed.");
    } finally { setSubmittingDoc(false); }
  };

  const handleGovtSearch = async () => {
    if (!data?.parcel_detail) return;
    setGovtLoading(true);
    try {
      const r = await searchGovtLandRecord({
        khasra: data.parcel_detail.survey_number,
        parcel_id: data.parcel_detail._id,
      });
      setGovtRecords(r.data.data);
    } catch { setGovtRecords({ error: "Search failed." }); }
    finally { setGovtLoading(false); }
  };

  if (loading) return <div><Navbar /><div style={S.page}><p>Loading case…</p></div></div>;
  if (!data)   return <div><Navbar /><div style={S.page}><p style={{ color: "#e53e3e" }}>Case not found or access denied.</p></div></div>;

  const pendingDocRequests = (data?.document_requests || []).filter(r => r.status === "pending");

  const TABS = [
    { key: "overview",   label: "Overview" },
    { key: "records",    label: "Land Records" },
    ...(isCitizen && pendingDocRequests.length > 0
      ? [{ key: "docs_needed", label: `📎 Documents Needed (${pendingDocRequests.length})`, alert: true }]
      : []),
    { key: "messages",   label: `Messages (${messages.length})` },
    { key: "remarks",    label: `Findings (${remarks.length})` },
    { key: "timeline",   label: "Timeline" },
    ...(isOfficer ? [{ key: "actions", label: "⚡ Actions" }] : []),
  ];

  return (
    <div>
      <Navbar />
      <div style={S.page}>

        {/* Header */}
        <div style={S.header}>
          <div>
            <button style={S.backBtn} onClick={() => navigate("/mutations")}>← Back to Mutations</button>
            <h1 style={S.heading}>{data.application_id}</h1>
            <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", marginTop: 4 }}>
              <span style={{ ...S.badge, background: STATUS_COLORS[data.status] || "#6b7280" }}>
                {data.status?.replace(/_/g, " ")}
              </span>
              <span style={S.trackId}>{data.tracking_id}</span>
              <span style={S.mutType}>{data.mutation_type?.replace(/_/g, " ")}</span>
              {data.is_overdue && <span style={S.overdueBadge}>⏰ OVERDUE</span>}
              {data.escalation_level > 0 && <span style={S.escalatedBadge}>⬆ Escalated L{data.escalation_level}</span>}
            </div>
          </div>
        </div>

        {actionMsg && (
          <div style={S.actionBanner}>
            {actionMsg}
            <button style={{ background: "none", border: "none", cursor: "pointer", marginLeft: "auto" }} onClick={() => setActionMsg("")}>✕</button>
          </div>
        )}

        {/* Tabs */}
        <div style={S.tabRow}>
          {TABS.map(t => (
            <button key={t.key} style={{ ...S.tab, ...(activeTab === t.key ? S.tabActive : {}) }}
              onClick={() => setActiveTab(t.key)}>{t.label}</button>
          ))}
        </div>

        {/* ── Overview ──────────────────────────────────────────────────────── */}
        {activeTab === "overview" && (
          <div style={S.twoCol}>
            <div style={S.card}>
              <h3 style={S.cardTitle}>Application Details</h3>
              {[
                ["Mutation Type",  data.mutation_type?.replace(/_/g," ")],
                ["Status",         data.status],
                ["Submitted",      data.submitted_at ? new Date(data.submitted_at).toLocaleDateString("en-IN") : "—"],
                ["Deed Reference", data.deed_reference || "—"],
                ["Transaction Date", data.transaction_date ? new Date(data.transaction_date).toLocaleDateString("en-IN") : "—"],
                ["Remarks",        data.remarks || "—"],
              ].map(([k,v]) => (
                <div key={k} style={S.infoRow}><span style={S.infoKey}>{k}</span><span>{v}</span></div>
              ))}
            </div>
            <div style={S.card}>
              <h3 style={S.cardTitle}>Applicant</h3>
              {[
                ["Name",    data.applicant_profile?.full_name || "—"],
                ["Email",   data.applicant_user?.email || "—"],
                ["Phone",   data.applicant_profile?.phone || "—"],
              ].map(([k,v]) => (
                <div key={k} style={S.infoRow}><span style={S.infoKey}>{k}</span><span>{v}</span></div>
              ))}
              <h3 style={{ ...S.cardTitle, marginTop: "1rem" }}>Parcel</h3>
              {[
                ["Parcel ID",    data.parcel_detail?.parcel_id || "—"],
                ["ULPIN",        data.parcel_detail?.ulpin || "—"],
                ["Survey No.",   data.parcel_detail?.survey_number || "—"],
                ["Khata No.",    data.parcel_detail?.khata_number || "—"],
                ["Area (m²)",    data.parcel_detail?.area_sqm?.toFixed(2) || "—"],
                ["Land Use",     data.parcel_detail?.land_use_code || "—"],
                ["Village",      data.village_name || "—"],
                ["District",     data.district_name || "—"],
              ].map(([k,v]) => (
                <div key={k} style={S.infoRow}><span style={S.infoKey}>{k}</span><span>{v}</span></div>
              ))}
              {data.current_owner && (
                <>
                  <h3 style={{ ...S.cardTitle, marginTop: "1rem" }}>Current Owner (Records)</h3>
                  <div style={S.infoRow}><span style={S.infoKey}>Name</span><span>{data.current_owner.name || "—"}</span></div>
                  <div style={S.infoRow}><span style={S.infoKey}>Transfer Type</span><span>{data.current_owner.type || "—"}</span></div>
                  <div style={S.infoRow}><span style={S.infoKey}>Deed Ref</span><span>{data.current_owner.deed || "—"}</span></div>
                </>
              )}
            </div>
          </div>
        )}

        {/* ── Land Records ──────────────────────────────────────────────────── */}
        {activeTab === "records" && (
          <div>
            <div style={S.card}>
              <div style={S.cardHeader}>
                <h3 style={S.cardTitle}>Government Land Record Search</h3>
                <button style={S.searchBtn} onClick={handleGovtSearch} disabled={govtLoading}>
                  {govtLoading ? "Searching…" : "🔍 Search Records"}
                </button>
              </div>
              <div style={{ background: "#fef3c7", border: "1px solid #fcd34d", borderRadius: 7, padding: "8px 12px", fontSize: "0.8rem", color: "#92400e", marginBottom: "0.75rem" }}>
                ⚠ DEMO DATA ONLY — Not connected to official government records. Integration requires authorized state API credentials.
              </div>
              {govtRecords && (
                govtRecords.error ? (
                  <p style={{ color: "#e53e3e" }}>{govtRecords.error}</p>
                ) : (
                  <div>
                    <p style={{ fontSize: "0.8rem", color: "#6b7280", marginBottom: "0.5rem" }}>{govtRecords.disclaimer}</p>
                    {(govtRecords.results || []).map((r, i) => (
                      <div key={i} style={{ background: "#f8fafc", borderRadius: 7, padding: "0.75rem", marginBottom: "0.5rem", border: "1px solid #e2e8f0" }}>
                        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.4rem", fontSize: "0.825rem" }}>
                          {[["Parcel ID",r.parcel_id],["ULPIN",r.ulpin],["Survey No.",r.survey_number],
                            ["Area (m²)",r.area_sqm?.toFixed(2)],["Recorded Owner",r.current_owner],
                            ["Land Use",r.land_use_code],["Village",r.village],["District",r.district]]
                            .map(([k,v]) => (
                              <div key={k}><span style={{ color: "#9ca3af", fontSize: "0.75rem" }}>{k}: </span><strong>{v||"—"}</strong></div>
                            ))}
                        </div>
                        <div style={{ color: "#dc2626", fontSize: "0.72rem", marginTop: 4 }}>{r._disclaimer}</div>
                      </div>
                    ))}
                  </div>
                )
              )}
            </div>
            {/* Uploaded documents */}
            <div style={S.card}>
              <h3 style={S.cardTitle}>Uploaded Documents ({(data.documents || []).length})</h3>
              {(data.documents || []).map(d => (
                <div key={d._id} style={S.docRow}>
                  <div>
                    <div style={{ fontWeight: 600, fontSize: "0.875rem" }}>{d.title || d.original_filename}</div>
                    <div style={{ fontSize: "0.75rem", color: "#6b7280" }}>{d.document_type} · {d.file_size_bytes ? `${(d.file_size_bytes/1024).toFixed(0)} KB` : ""}</div>
                  </div>
                  <span style={{ ...S.badge, background: d.verification_status === "approved" ? "#2d6a4f" : d.verification_status === "rejected" ? "#e53e3e" : "#d97706" }}>
                    {d.verification_status || "pending"}
                  </span>
                </div>
              ))}
              {!data.documents?.length && <p style={{ color: "#9ca3af", fontSize: "0.875rem" }}>No documents uploaded yet.</p>}
            </div>
          </div>
        )}

        {/* ── Documents Needed (citizen response) ──────────────────────────── */}
        {activeTab === "docs_needed" && isCitizen && (
          <div>
            <div style={S.docsAlertBanner}>
              ⚠ The Revenue Officer has requested {pendingDocRequests.length} document{pendingDocRequests.length > 1 ? "s" : ""} for this application.
              Please upload them below so your case can proceed.
            </div>

            {pendingDocRequests.map((req, idx) => {
              const deadline = req.deadline_at ? new Date(req.deadline_at) : null;
              const isOverdue = deadline && deadline < new Date();
              return (
                <div key={idx} style={S.docReqCard}>
                  <div style={S.docReqHeader}>
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "1rem" }}>📄 {req.document_name}</div>
                      <div style={{ fontSize: "0.85rem", color: "#374151", marginTop: 4 }}>{req.reason}</div>
                    </div>
                    <span style={{ ...S.badge, background: isOverdue ? "#e53e3e" : "#d97706" }}>
                      {isOverdue ? "⏰ Deadline passed" : "Pending"}
                    </span>
                  </div>
                  <div style={S.docReqMeta}>
                    <span>Requested: {req.requested_at ? new Date(req.requested_at).toLocaleDateString("en-IN") : "—"}</span>
                    <span>Deadline: {deadline ? deadline.toLocaleDateString("en-IN") : "—"}</span>
                  </div>

                  {respondingIdx === idx ? (
                    <div style={S.uploadBox}>
                      <div style={S.fieldGroup}>
                        <label style={S.label}>Select File <span style={{ color: "#e53e3e" }}>*</span></label>
                        <input
                          type="file"
                          style={S.fileInput}
                          accept=".pdf,.jpg,.jpeg,.png,.doc,.docx"
                          onChange={e => setRespondFile(e.target.files[0])}
                        />
                        {respondFile && (
                          <div style={{ fontSize: "0.8rem", color: "#2d6a4f", marginTop: 4 }}>
                            ✓ {respondFile.name} ({(respondFile.size / 1024).toFixed(0)} KB)
                          </div>
                        )}
                      </div>
                      <div style={S.fieldGroup}>
                        <label style={S.label}>Document Type</label>
                        <select style={S.inputFull} value={respondDocType} onChange={e => setRespondDocType(e.target.value)}>
                          {["sale_deed","khasra","khatauni","will","partition_deed","death_certificate","power_of_attorney","mutation_order","other"]
                            .map(v => <option key={v} value={v}>{v.replace(/_/g," ")}</option>)}
                        </select>
                      </div>
                      <div style={{ display: "flex", gap: "0.5rem" }}>
                        <button style={S.submitBtn} onClick={() => handleRespondDoc(idx)} disabled={submittingDoc}>
                          {submittingDoc ? "Uploading…" : "⬆ Submit Document"}
                        </button>
                        <button style={{ ...S.toggleBtn, background: "#f1f5f9", color: "#475569" }}
                          onClick={() => { setRespondingIdx(null); setRespondFile(null); }}
                          disabled={submittingDoc}>
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <button style={S.uploadCtaBtn} onClick={() => setRespondingIdx(idx)}>
                      📎 Upload Document
                    </button>
                  )}
                </div>
              );
            })}

            {/* Fulfilled requests (history) */}
            {(data?.document_requests || []).filter(r => r.status === "fulfilled").length > 0 && (
              <div style={{ ...S.card, marginTop: "1rem" }}>
                <h3 style={S.cardTitle}>Documents Already Submitted</h3>
                {(data.document_requests || []).filter(r => r.status === "fulfilled").map((r, i) => (
                  <div key={i} style={S.infoRow}>
                    <span style={S.infoKey}>{r.document_name}</span>
                    <span style={{ color: "#2d6a4f" }}>
                      ✓ Submitted {r.fulfilled_at ? new Date(r.fulfilled_at).toLocaleDateString("en-IN") : ""}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* ── Messages ──────────────────────────────────────────────────────── */}
        {activeTab === "messages" && (
          <div style={S.card}>
            <h3 style={S.cardTitle}>Case Communication</h3>
            <p style={{ fontSize: "0.78rem", color: "#9ca3af", marginBottom: "0.5rem" }}>
              Private conversation between citizen and Revenue Officer for this case.
            </p>
            <div style={S.msgList}>
              {messages.length === 0 && <p style={{ color: "#9ca3af", textAlign: "center", padding: "1rem" }}>No messages yet.</p>}
              {messages.map((m, i) => (
                <div key={i} style={{ ...S.msgBubble, alignSelf: m.sender_role === "citizen" ? "flex-start" : "flex-end" }}>
                  <div style={{ fontSize: "0.72rem", color: "#9ca3af", marginBottom: 2 }}>
                    {m.sender_role === "citizen" ? "Citizen" : "Revenue Officer"}
                    {m.is_internal && isOfficer && <span style={S.internalTag}>INTERNAL</span>}
                    {" · "}{m.sent_at ? new Date(m.sent_at).toLocaleString("en-IN") : ""}
                  </div>
                  <div style={{ fontSize: "0.875rem" }}>{m.message}</div>
                </div>
              ))}
              <div ref={msgEndRef} />
            </div>
            <form onSubmit={handleSendMessage} style={S.msgForm}>
              <textarea style={S.msgInput} rows={2} placeholder="Type a message…"
                value={newMessage} onChange={e => setNewMessage(e.target.value)} required />
              {isOfficer && (
                <label style={{ fontSize: "0.78rem", cursor: "pointer", display: "flex", alignItems: "center", gap: 4 }}>
                  <input type="checkbox" checked={isInternal} onChange={e => setIsInternal(e.target.checked)} />
                  Internal (hidden from citizen)
                </label>
              )}
              <button type="submit" style={S.sendBtn} disabled={sending}>
                {sending ? "Sending…" : "Send"}
              </button>
            </form>
          </div>
        )}

        {/* ── Findings / Remarks ────────────────────────────────────────────── */}
        {activeTab === "remarks" && (
          <div>
            {/* Existing remarks */}
            {remarks.map((r, i) => (
              <div key={i} style={S.remarkCard}>
                <div style={S.remarkHeader}>
                  <span style={{ fontWeight: 700, fontSize: "0.875rem" }}>{r.officer_name || "Officer"}</span>
                  <span style={{ fontSize: "0.75rem", color: "#6b7280" }}>{r.designation}</span>
                  <span style={{ ...S.badge, background: r.is_public ? "#2d6a4f" : "#7c3aed", fontSize: "0.7rem", marginLeft: "auto" }}>
                    {r.is_public ? "Public" : "Internal"}
                  </span>
                  <span style={{ fontSize: "0.72rem", color: "#9ca3af" }}>{new Date(r.created_at).toLocaleString("en-IN")}</span>
                </div>
                {r.remark_type && <div style={S.remarkType}>{r.remark_type.replace(/_/g," ")}</div>}
                <div style={{ fontSize: "0.875rem", lineHeight: 1.5 }}>{r.remark}</div>
                {r.verification_field && (
                  <div style={S.verifyRow}>
                    <span style={{ fontSize: "0.75rem", color: "#6b7280" }}>Field: {r.verification_field}</span>
                    <span style={{ ...S.badge, background: r.verification_status === "verified" ? "#2d6a4f" : "#d97706", fontSize: "0.72rem" }}>
                      {r.verification_status?.replace(/_/g," ")}
                    </span>
                  </div>
                )}
                {r.next_action && <div style={{ fontSize: "0.78rem", color: "#0369a1", marginTop: 4 }}>→ {r.next_action}</div>}
              </div>
            ))}
            {remarks.length === 0 && <p style={{ color: "#9ca3af", fontSize: "0.875rem" }}>No findings recorded yet.</p>}

            {/* Add remark form (officer only) */}
            {isOfficer && (
              <div style={S.card}>
                <h3 style={S.cardTitle}>Add Verification Finding</h3>
                <form onSubmit={handleAddRemark}>
                  <div style={S.fieldGrid2}>
                    <div style={S.fieldGroup}>
                      <label style={S.label}>Remark Type</label>
                      <select style={S.inputFull} value={remarkType} onChange={e => setRemarkType(e.target.value)}>
                        {["general","verification","survey_required","document_request","escalation"].map(v =>
                          <option key={v} value={v}>{v.replace(/_/g," ")}</option>)}
                      </select>
                    </div>
                    <div style={S.fieldGroup}>
                      <label style={S.label}>Verification Field</label>
                      <input style={S.inputFull} value={verifyField} onChange={e => setVerifyField(e.target.value)}
                        placeholder="e.g. ownership_record, transaction_document" />
                    </div>
                    <div style={S.fieldGroup}>
                      <label style={S.label}>Verification Status</label>
                      <select style={S.inputFull} value={verifyStatus} onChange={e => setVerifyStatus(e.target.value)}>
                        <option value="">— Select —</option>
                        {VERIFICATION_OPTIONS.map(v => <option key={v.value} value={v.value}>{v.label}</option>)}
                      </select>
                    </div>
                    <div style={S.fieldGroup}>
                      <label style={S.label}>Next Action</label>
                      <input style={S.inputFull} value={nextAction} onChange={e => setNextAction(e.target.value)}
                        placeholder="e.g. await_citizen_response, assign_survey" />
                    </div>
                  </div>
                  <div style={S.fieldGroup}>
                    <label style={S.label}>Finding / Remark <span style={{ color: "#e53e3e" }}>*</span></label>
                    <textarea style={{ ...S.inputFull, minHeight: 80 }} rows={3}
                      value={remarkText} onChange={e => setRemarkText(e.target.value)}
                      placeholder="Enter detailed finding with evidence references…" required />
                  </div>
                  <label style={{ fontSize: "0.82rem", cursor: "pointer", display: "flex", alignItems: "center", gap: 4, marginBottom: "0.75rem" }}>
                    <input type="checkbox" checked={remarkPublic} onChange={e => setRemarkPublic(e.target.checked)} />
                    Make visible to citizen (public remark)
                  </label>
                  <button type="submit" style={S.submitBtn} disabled={addingRemark}>
                    {addingRemark ? "Recording…" : "Record Finding"}
                  </button>
                </form>
              </div>
            )}
          </div>
        )}

        {/* ── Timeline ──────────────────────────────────────────────────────── */}
        {activeTab === "timeline" && (
          <div style={S.card}>
            <h3 style={S.cardTitle}>Application Timeline</h3>
            {(data.history || []).map((h, i) => (
              <div key={i} style={S.timelineItem}>
                <div style={S.timelineDot} />
                <div>
                  <div style={{ fontWeight: 600, fontSize: "0.875rem" }}>
                    {h.status?.replace(/_/g, " ")}
                  </div>
                  <div style={{ fontSize: "0.75rem", color: "#9ca3af" }}>
                    {h.changed_at ? new Date(h.changed_at).toLocaleString("en-IN") : ""}
                  </div>
                  {h.remarks && <div style={{ fontSize: "0.82rem", color: "#374151", marginTop: 2 }}>{h.remarks}</div>}
                </div>
              </div>
            ))}
            {!data.history?.length && <p style={{ color: "#9ca3af" }}>No history entries.</p>}
          </div>
        )}

        {/* ── Officer Actions ───────────────────────────────────────────────── */}
        {activeTab === "actions" && isOfficer && (
          <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>

            {/* Review (approve/reject) */}
            {["pending","under_review"].includes(data.status) && (
              <div style={S.card}>
                <h3 style={S.cardTitle}>Review Application</h3>
                <div style={S.fieldGrid2}>
                  <div style={S.fieldGroup}>
                    <label style={S.label}>Decision</label>
                    <select style={S.inputFull} value={reviewStatus} onChange={e => setReviewStatus(e.target.value)}>
                      <option value="">— Select action —</option>
                      <option value="under_review">Move to Under Review</option>
                      <option value="approved">Approve</option>
                      <option value="rejected">Reject</option>
                    </select>
                  </div>
                  <div style={S.fieldGroup}>
                    <label style={S.label}>Reason / Decision Remarks {reviewStatus === "rejected" && <span style={{ color: "#e53e3e" }}>*</span>}</label>
                    <input style={S.inputFull} value={reviewRemarks} onChange={e => setReviewRemarks(e.target.value)}
                      placeholder="Mandatory for rejection" />
                  </div>
                </div>
                <button style={S.submitBtn} onClick={handleReview} disabled={reviewing}>
                  {reviewing ? "Processing…" : "Submit Decision"}
                </button>
              </div>
            )}

            {/* Request document from citizen */}
            <div style={S.card}>
              <div style={S.cardHeader}>
                <h3 style={S.cardTitle}>Request Document from Citizen</h3>
                <button style={S.toggleBtn} onClick={() => setShowDocReq(!showDocReq)}>
                  {showDocReq ? "✕ Cancel" : "+ Request"}
                </button>
              </div>
              {showDocReq && (
                <form onSubmit={handleRequestDoc}>
                  <div style={S.fieldGrid2}>
                    <div style={S.fieldGroup}>
                      <label style={S.label}>Document Name <span style={{ color: "#e53e3e" }}>*</span></label>
                      <input style={S.inputFull} value={docName} onChange={e => setDocName(e.target.value)} required />
                    </div>
                    <div style={S.fieldGroup}>
                      <label style={S.label}>Response Deadline (days)</label>
                      <input style={S.inputFull} type="number" value={docDays} onChange={e => setDocDays(e.target.value)} min={1} max={30} />
                    </div>
                  </div>
                  <div style={S.fieldGroup}>
                    <label style={S.label}>Reason <span style={{ color: "#e53e3e" }}>*</span></label>
                    <input style={S.inputFull} value={docReason} onChange={e => setDocReason(e.target.value)} required />
                  </div>
                  <button type="submit" style={S.submitBtn} disabled={requestingDoc}>
                    {requestingDoc ? "Sending…" : "Send Request to Citizen"}
                  </button>
                </form>
              )}
            </div>

            {/* Escalate to District Collector */}
            <div style={S.card}>
              <div style={S.cardHeader}>
                <h3 style={S.cardTitle}>Escalate to District Collector</h3>
                <button style={{ ...S.toggleBtn, background: "#fee2e2", color: "#dc2626", borderColor: "#fca5a5" }}
                  onClick={() => setShowEscForm(!showEscForm)}>
                  {showEscForm ? "✕ Cancel" : "⬆ Escalate"}
                </button>
              </div>
              {showEscForm && (
                <form onSubmit={handleEscalate}>
                  <div style={S.fieldGrid2}>
                    <div style={S.fieldGroup}>
                      <label style={S.label}>Priority</label>
                      <select style={S.inputFull} value={escPriority} onChange={e => setEscPriority(e.target.value)}>
                        {["low","normal","high","urgent"].map(v => <option key={v} value={v}>{v}</option>)}
                      </select>
                    </div>
                    <div style={S.fieldGroup}></div>
                  </div>
                  <div style={S.fieldGroup}>
                    <label style={S.label}>Escalation Reason <span style={{ color: "#e53e3e" }}>*</span></label>
                    <textarea style={{ ...S.inputFull, minHeight: 60 }} rows={2}
                      value={escReason} onChange={e => setEscReason(e.target.value)} required />
                  </div>
                  <div style={S.fieldGroup}>
                    <label style={S.label}>Actions Already Taken</label>
                    <textarea style={{ ...S.inputFull, minHeight: 60 }} rows={2}
                      value={escActions} onChange={e => setEscActions(e.target.value)} />
                  </div>
                  <div style={S.fieldGroup}>
                    <label style={S.label}>Recommendation</label>
                    <input style={S.inputFull} value={escRecommend} onChange={e => setEscRecommend(e.target.value)} />
                  </div>
                  <button type="submit" style={{ ...S.submitBtn, background: "#dc2626" }} disabled={escalating}>
                    {escalating ? "Escalating…" : "Escalate to District Collector"}
                  </button>
                </form>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

const S = {
  page:    { padding: "1.5rem", maxWidth: 1200, margin: "0 auto" },
  header:  { marginBottom: "1rem" },
  backBtn: { background: "none", border: "none", color: "#1a365d", cursor: "pointer", fontSize: "0.875rem", marginBottom: "0.25rem", display: "block" },
  heading: { fontSize: "1.4rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  badge:   { color: "#fff", padding: "2px 8px", borderRadius: 12, fontSize: "0.75rem" },
  trackId: { background: "#f1f5f9", color: "#374151", padding: "2px 8px", borderRadius: 4, fontSize: "0.75rem", fontFamily: "monospace" },
  mutType: { background: "#ede9fe", color: "#5b21b6", padding: "2px 8px", borderRadius: 4, fontSize: "0.75rem", textTransform: "capitalize" },
  overdueBadge: { background: "#fee2e2", color: "#dc2626", padding: "2px 8px", borderRadius: 4, fontSize: "0.75rem", fontWeight: 700 },
  escalatedBadge: { background: "#dbeafe", color: "#1e40af", padding: "2px 8px", borderRadius: 4, fontSize: "0.75rem", fontWeight: 700 },
  actionBanner: { background: "#dcfce7", border: "1px solid #86efac", color: "#166534", borderRadius: 7, padding: "8px 14px", marginBottom: "0.75rem", display: "flex", alignItems: "center", gap: "0.5rem" },
  tabRow:  { display: "flex", borderBottom: "2px solid #e5e7eb", marginBottom: "1rem", flexWrap: "wrap" },
  tab:     { padding: "0.5rem 1rem", border: "none", background: "none", cursor: "pointer", fontSize: "0.875rem", color: "#6b7280", borderBottom: "2px solid transparent", marginBottom: "-2px" },
  tabActive: { color: "#1a365d", fontWeight: 700, borderBottomColor: "#1a365d" },
  twoCol:  { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" },
  card:    { background: "#fff", borderRadius: 10, padding: "1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", marginBottom: "1rem" },
  cardHeader: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" },
  cardTitle: { fontWeight: 700, color: "#1a365d", fontSize: "0.95rem", margin: 0 },
  infoRow: { display: "flex", justifyContent: "space-between", padding: "0.3rem 0", borderBottom: "1px solid #f9fafb", fontSize: "0.825rem" },
  infoKey: { color: "#6b7280", fontWeight: 500 },
  docRow:  { display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.5rem 0", borderBottom: "1px solid #f3f4f6" },
  msgList: { maxHeight: 350, overflowY: "auto", display: "flex", flexDirection: "column", gap: "0.5rem", padding: "0.5rem", background: "#f8fafc", borderRadius: 7, marginBottom: "0.75rem" },
  msgBubble: { maxWidth: "75%", padding: "0.5rem 0.75rem", borderRadius: 10, background: "#fff", boxShadow: "0 1px 3px rgba(0,0,0,0.08)" },
  msgForm: { display: "flex", flexDirection: "column", gap: "0.5rem" },
  msgInput: { padding: "0.5rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 7, resize: "none", fontSize: "0.875rem" },
  sendBtn: { padding: "0.4rem 1rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", alignSelf: "flex-end" },
  internalTag: { background: "#7c3aed", color: "#fff", padding: "1px 5px", borderRadius: 4, fontSize: "0.65rem", marginLeft: 4 },
  remarkCard: { background: "#fff", borderRadius: 10, padding: "1rem", boxShadow: "0 1px 6px rgba(0,0,0,0.07)", marginBottom: "0.75rem", border: "1px solid #e5e7eb" },
  remarkHeader: { display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.4rem", flexWrap: "wrap" },
  remarkType: { background: "#ede9fe", color: "#5b21b6", padding: "1px 7px", borderRadius: 10, fontSize: "0.75rem", display: "inline-block", marginBottom: "0.3rem" },
  verifyRow: { display: "flex", alignItems: "center", gap: "0.5rem", marginTop: 4 },
  timelineItem: { display: "flex", gap: "1rem", marginBottom: "1rem", position: "relative", paddingLeft: "1rem" },
  timelineDot: { position: "absolute", left: 0, top: 4, width: 10, height: 10, borderRadius: "50%", background: "#1a365d", flexShrink: 0 },
  fieldGrid2: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem" },
  fieldGroup: { marginBottom: "0.6rem" },
  label:   { display: "block", fontSize: "0.82rem", fontWeight: 600, color: "#374151", marginBottom: 4 },
  inputFull: { width: "100%", padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.875rem", boxSizing: "border-box" },
  submitBtn: { padding: "0.55rem 1.5rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 7, cursor: "pointer", fontWeight: 600, fontSize: "0.9rem" },
  toggleBtn: { padding: "0.3rem 0.9rem", background: "#f1f5f9", color: "#374151", border: "1px solid #e2e8f0", borderRadius: 5, cursor: "pointer", fontSize: "0.8rem" },
  searchBtn: { padding: "0.4rem 1rem", background: "#2563eb", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontSize: "0.8rem" },
  // Documents Needed (citizen upload)
  docsAlertBanner: { background: "#fff7ed", border: "1px solid #fb923c", color: "#9a3412", borderRadius: 8, padding: "10px 14px", fontSize: "0.9rem", fontWeight: 600, marginBottom: "1rem" },
  docReqCard: { background: "#fff", borderRadius: 10, padding: "1.1rem 1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", marginBottom: "0.9rem", borderLeft: "4px solid #d97706" },
  docReqHeader: { display: "flex", justifyContent: "space-between", alignItems: "flex-start", gap: "0.75rem" },
  docReqMeta: { display: "flex", gap: "1.25rem", fontSize: "0.78rem", color: "#6b7280", margin: "0.5rem 0 0.75rem" },
  uploadBox: { background: "#f8fafc", border: "1px dashed #cbd5e1", borderRadius: 8, padding: "0.9rem", marginTop: "0.5rem" },
  fileInput: { width: "100%", fontSize: "0.85rem", padding: "0.35rem", border: "1px solid #d1d5db", borderRadius: 6, background: "#fff", boxSizing: "border-box" },
  uploadCtaBtn: { padding: "0.5rem 1.25rem", background: "#d97706", color: "#fff", border: "none", borderRadius: 7, cursor: "pointer", fontWeight: 600, fontSize: "0.875rem", marginTop: "0.25rem" },
};
