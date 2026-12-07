/**
 * DisputeDetailPage — full case view matching MutationDetailPage.
 *
 * Tabs:
 *  1. Overview       — dispute summary, complainant, parcel, land details
 *  2. Land Records   — parcel geometry, ownership history, govt record search
 *  3. Messages       — citizen ↔ officer private conversation
 *  4. Findings       — officer verification remarks (public/internal)
 *  5. Timeline       — complete status history
 *  6. Actions        — officer: update status / request doc / escalate to DC
 */
import React, { useEffect, useState, useRef } from "react";
import { useParams, useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import {
  getDisputeOfficerDetail, getCaseMessages, sendCaseMessage,
  getCaseRemarks, addCaseRemark, escalateToCollector, searchGovtLandRecord,
} from "../api/cases";
import { updateDispute, getDisputeHistory, requestDocumentDispute, respondDocumentDispute } from "../api/disputes";
import { collectorAction, ESCALATION_CATEGORIES as ESC_CATEGORIES } from "../api/collector";
import { CollectorActionsPanel } from "./MutationDetailPage";
import { useAuthStore } from "../store/authStore";

const STATUS_COLORS = {
  open: "#e53e3e", under_investigation: "#d97706",
  resolved: "#2d6a4f", closed: "#9ca3af",
};

const VERIFICATION_OPTIONS = [
  { value: "verified",                      label: "✓ Verified" },
  { value: "discrepancy_found",             label: "⚠ Discrepancy Found" },
  { value: "not_verified",                  label: "✕ Not Verified" },
  { value: "further_verification_required", label: "🔍 Further Verification Required" },
  { value: "not_applicable",                label: "— Not Applicable" },
];

export default function DisputeDetailPage() {
  const { disputeId } = useParams();
  const navigate      = useNavigate();
  const { user }      = useAuthStore();

  const isOfficer = ["revenue_officer", "district_collector", "admin"].includes(user?.role);
  const isCitizen = user?.role === "citizen";
  const isDC = user?.role === "district_collector" || user?.role === "admin";

  const [data,         setData]         = useState(null);
  const [loading,      setLoading]      = useState(true);
  const [activeTab,    setActiveTab]    = useState("overview");
  const [messages,     setMessages]     = useState([]);
  const [remarks,      setRemarks]      = useState([]);
  const [actionMsg,    setActionMsg]    = useState("");

  // Message form
  const [newMessage,   setNewMessage]   = useState("");
  const [isInternal,   setIsInternal]   = useState(false);
  const [sending,      setSending]      = useState(false);
  const msgEndRef = useRef(null);

  // Remark form
  const [remarkText,   setRemarkText]   = useState("");
  const [remarkType,   setRemarkType]   = useState("general");
  const [verifyField,  setVerifyField]  = useState("");
  const [verifyStatus, setVerifyStatus] = useState("");
  const [remarkPublic, setRemarkPublic] = useState(false);
  const [nextAction,   setNextAction]   = useState("");
  const [addingRemark, setAddingRemark] = useState(false);

  // Status update
  const [newStatus,    setNewStatus]    = useState("");
  const [publicRemark, setPublicRemark] = useState("");
  const [internalNote, setInternalNote] = useState("");
  const [updating,     setUpdating]     = useState(false);

  // Escalation form
  const [showEscForm,  setShowEscForm]  = useState(false);
  const [escReason,    setEscReason]    = useState("");
  const [escPriority,  setEscPriority]  = useState("normal");
  const [escCategory,  setEscCategory]  = useState("");
  const [escExplanation,setEscExplanation]= useState("");
  const [escActions,   setEscActions]   = useState("");
  const [escEvidence,  setEscEvidence]  = useState("");
  const [escUnresolved,setEscUnresolved]= useState("");
  const [escSurveyReq, setEscSurveyReq] = useState("unknown");
  const [escRecommend, setEscRecommend] = useState("");
  const [escalating,   setEscalating]   = useState(false);

  // Collector action form
  const [dcAction,     setDCAction]     = useState("");
  const [dcField,      setDCField]      = useState({});
  const [submittingDC, setSubmittingDC] = useState(false);

  // Govt record
  const [govtRecords,  setGovtRecords]  = useState(null);
  const [govtLoading,  setGovtLoading]  = useState(false);

  // Officer doc request form
  const [showDocReq,    setShowDocReq]    = useState(false);
  const [docName,       setDocName]       = useState("");
  const [docReason,     setDocReason]     = useState("");
  const [docDays,       setDocDays]       = useState(7);
  const [requestingDoc, setRequestingDoc] = useState(false);

  // Citizen document response
  const [respondingIdx,  setRespondingIdx]  = useState(null);
  const [respondFile,    setRespondFile]    = useState(null);
  const [respondDocType, setRespondDocType] = useState("other");
  const [submittingDoc,  setSubmittingDoc]  = useState(false);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [detRes, msgRes, remRes] = await Promise.all([
        getDisputeOfficerDetail(disputeId),
        getCaseMessages("dispute", disputeId).catch(() => ({ data: { data: [] } })),
        getCaseRemarks("dispute", disputeId).catch(() => ({ data: { data: [] } })),
      ]);
      setData(detRes.data.data);
      setMessages(msgRes.data.data || []);
      setRemarks(remRes.data.data || []);
      // Citizens land directly on "Documents Needed" when requests are pending
      if (user?.role === "citizen" && (detRes.data.data?.document_requests || []).some(r => r.status === "pending")) {
        setActiveTab("docs_needed");
      }
    } catch (e) {
      console.error("Failed to load dispute detail:", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { loadAll(); }, [disputeId]);
  useEffect(() => { msgEndRef.current?.scrollIntoView({ behavior: "smooth" }); }, [messages]);

  const handleSendMessage = async (e) => {
    e.preventDefault();
    if (!newMessage.trim()) return;
    setSending(true);
    try {
      await sendCaseMessage("dispute", disputeId, { message: newMessage, is_internal: isInternal });
      setNewMessage("");
      const r = await getCaseMessages("dispute", disputeId);
      setMessages(r.data.data || []);
    } catch (err) { setActionMsg(err.response?.data?.message || "Send failed."); }
    finally { setSending(false); }
  };

  const handleAddRemark = async (e) => {
    e.preventDefault();
    setAddingRemark(true);
    try {
      await addCaseRemark("dispute", disputeId, {
        remark: remarkText, remark_type: remarkType,
        verification_field: verifyField, verification_status: verifyStatus,
        is_public: remarkPublic, next_action: nextAction,
      });
      setRemarkText(""); setVerifyField(""); setVerifyStatus(""); setNextAction("");
      const r = await getCaseRemarks("dispute", disputeId);
      setRemarks(r.data.data || []);
      setActionMsg("Finding recorded.");
    } catch (err) { setActionMsg(err.response?.data?.message || "Failed."); }
    finally { setAddingRemark(false); }
  };

  const handleStatusUpdate = async () => {
    if (!newStatus) { setActionMsg("Select a status."); return; }
    if ((newStatus === "resolved" || newStatus === "closed") && !publicRemark.trim()) {
      setActionMsg("Public remarks are required when resolving or closing a dispute.");
      return;
    }
    setUpdating(true);
    try {
      await updateDispute(disputeId, {
        status: newStatus,
        public_remarks:   publicRemark,
        internal_remarks: internalNote,
      });
      setActionMsg(`Status updated to ${newStatus}.`);
      setNewStatus(""); setPublicRemark(""); setInternalNote("");
      loadAll();
    } catch (err) { setActionMsg(err.response?.data?.message || "Update failed."); }
    finally { setUpdating(false); }
  };

  const handleEscalate = async (e) => {
    e.preventDefault();
    setEscalating(true);
    try {
      const r = await escalateToCollector("dispute", disputeId, {
        category: escCategory, reason: escReason,
        detailed_explanation: escExplanation, priority: escPriority,
        actions_taken: escActions, evidence_examined: escEvidence,
        unresolved_matters: escUnresolved, survey_required: escSurveyReq,
        guidance_requested: escRecommend, deadline_days: 7,
      });
      setActionMsg(r.data.message);
      setShowEscForm(false);
      loadAll();
    } catch (err) { setActionMsg(err.response?.data?.message || "Escalation failed."); }
    finally { setEscalating(false); }
  };

  const handleDCAction = async () => {
    if (!dcAction) { setActionMsg("Select an action."); return; }
    const esc = data?.escalation;
    if (!esc?.escalation_id) { setActionMsg("No escalation record found for this case."); return; }
    setSubmittingDC(true);
    try {
      const r = await collectorAction(esc.escalation_id, { action: dcAction, ...dcField });
      setActionMsg(r.data.message);
      setDCAction(""); setDCField({});
      loadAll();
    } catch (err) { setActionMsg(err.response?.data?.message || "Action failed."); }
    finally { setSubmittingDC(false); }
  };

  const handleGovtSearch = async () => {
    setGovtLoading(true);
    try {
      const r = await searchGovtLandRecord({
        khasra:    data?.parcel_detail?.survey_number,
        parcel_id: data?.parcel_detail?._id,
      });
      setGovtRecords(r.data.data);
    } catch { setGovtRecords({ error: "Search failed." }); }
    finally { setGovtLoading(false); }
  };

  const handleRequestDoc = async (e) => {
    e.preventDefault();
    setRequestingDoc(true);
    try {
      await requestDocumentDispute(disputeId, {
        document_name: docName, reason: docReason, deadline_days: docDays,
      });
      setActionMsg("Document request sent to complainant.");
      setShowDocReq(false);
      setDocName(""); setDocReason("");
      loadAll();
    } catch (err) { setActionMsg(err.response?.data?.message || "Request failed."); }
    finally { setRequestingDoc(false); }
  };

  const handleRespondDoc = async (requestIndex) => {
    if (!respondFile) { setActionMsg("Please select a file to upload."); return; }
    setSubmittingDoc(true);
    try {
      const fd = new FormData();
      fd.append("file", respondFile);
      fd.append("document_type", respondDocType);
      await respondDocumentDispute(disputeId, requestIndex, fd);
      setActionMsg("Document submitted successfully. The officer has been notified.");
      setRespondingIdx(null);
      setRespondFile(null);
      loadAll();
    } catch (err) {
      setActionMsg(err.response?.data?.message || "Upload failed.");
    } finally { setSubmittingDoc(false); }
  };

  if (loading) return <div><Navbar /><div style={S.page}><p style={{ color: "#6b7280" }}>Loading dispute…</p></div></div>;
  if (!data)   return <div><Navbar /><div style={S.page}><p style={{ color: "#e53e3e" }}>Dispute not found or access denied.</p></div></div>;

  const pendingDocRequests = (data?.document_requests || []).filter(r => r.status === "pending");

  const TABS = [
    { key: "overview", label: "Overview" },
    { key: "records",  label: "Land Records" },
    ...(isCitizen && pendingDocRequests.length > 0
      ? [{ key: "docs_needed", label: `📎 Documents Needed (${pendingDocRequests.length})`, alert: true }]
      : []),
    { key: "messages", label: `Messages (${messages.length})` },
    { key: "findings", label: `Findings (${remarks.length})` },
    { key: "timeline", label: "Timeline" },
    ...(isOfficer ? [{ key: "actions", label: "⚡ Actions" }] : []),
    ...(isDC && data?.escalation ? [{ key: "dc_actions", label: "🏛 Collector Actions" }] : []),
  ];

  return (
    <div>
      <Navbar />
      <div style={S.page}>

        {/* ── Header ───────────────────────────────────────────────────── */}
        <div style={S.header}>
          <div>
            <button style={S.backBtn} onClick={() => navigate("/disputes")}>← Back to Disputes</button>
            <h1 style={S.heading}>{data.dispute_id}</h1>
            <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", marginTop: 4, flexWrap: "wrap" }}>
              <span style={{ ...S.badge, background: STATUS_COLORS[data.status] || "#6b7280" }}>
                {data.status?.replace(/_/g, " ")}
              </span>
              <span style={S.trackId}>{data.tracking_id}</span>
              <span style={S.dispType}>{data.dispute_type?.replace(/_/g, " ")}</span>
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

        {/* ── Tabs ─────────────────────────────────────────────────────── */}
        <div style={S.tabRow}>
          {TABS.map(t => (
            <button key={t.key}
              style={{ ...S.tab, ...(activeTab === t.key ? S.tabActive : {}) }}
              onClick={() => setActiveTab(t.key)}>
              {t.label}
            </button>
          ))}
        </div>

        {/* ════════════════════════════════════════════════════════════════
            TAB: OVERVIEW
        ════════════════════════════════════════════════════════════════ */}
        {activeTab === "overview" && (
          <div style={S.twoCol}>

            {/* Left — Dispute details */}
            <div style={S.card}>
              <h3 style={S.cardTitle}>📋 Dispute Details</h3>
              {[
                ["Dispute ID",    data.dispute_id],
                ["Type",          data.dispute_type?.replace(/_/g, " ")],
                ["Status",        data.status?.replace(/_/g, " ")],
                ["Filed On",      data.filed_at ? new Date(data.filed_at).toLocaleDateString("en-IN", { day:"2-digit", month:"long", year:"numeric" }) : "—"],
                ["Last Updated",  data.updated_at ? new Date(data.updated_at).toLocaleDateString("en-IN") : "—"],
              ].map(([k,v]) => (
                <div key={k} style={S.infoRow}><span style={S.infoKey}>{k}</span><span>{v || "—"}</span></div>
              ))}

              <h3 style={{ ...S.cardTitle, marginTop: "1.25rem" }}>📝 Complainant's Description</h3>
              <div style={S.descBox}>{data.description || "No description provided."}</div>

              {/* Public remarks from officer */}
              {data.public_remarks && (
                <>
                  <h3 style={{ ...S.cardTitle, marginTop: "1.25rem" }}>💬 Latest Public Remarks</h3>
                  <div style={{ ...S.descBox, background: "#eff6ff", borderColor: "#bfdbfe", color: "#1e40af" }}>
                    {data.public_remarks}
                  </div>
                </>
              )}

              {/* Form answers (conditional questions answered by citizen) */}
              {data.form_answers && Object.keys(data.form_answers).length > 0 && (
                <>
                  <h3 style={{ ...S.cardTitle, marginTop: "1.25rem" }}>❓ Citizen's Answers</h3>
                  {Object.entries(data.form_answers).map(([k, v]) => (
                    <div key={k} style={S.infoRow}>
                      <span style={S.infoKey}>{k.replace(/_/g, " ")}</span>
                      <span style={{ textTransform: "capitalize" }}>{String(v)}</span>
                    </div>
                  ))}
                </>
              )}

              {/* Type-specific data */}
              {data.type_specific_data && Object.keys(data.type_specific_data).length > 0 && (
                <>
                  <h3 style={{ ...S.cardTitle, marginTop: "1.25rem" }}>📌 Specific Details</h3>
                  {Object.entries(data.type_specific_data).filter(([,v]) => v).map(([k, v]) => (
                    <div key={k} style={S.infoRow}>
                      <span style={S.infoKey}>{k.replace(/_/g, " ")}</span>
                      <span>{String(v)}</span>
                    </div>
                  ))}
                </>
              )}
            </div>

            {/* Right — People + Parcel */}
            <div>
              <div style={S.card}>
                <h3 style={S.cardTitle}>👤 Complainant</h3>
                {[
                  ["Name",   data.complainant_profile?.full_name],
                  ["Email",  data.complainant_user?.email],
                  ["Phone",  data.complainant_profile?.phone],
                ].map(([k,v]) => (
                  <div key={k} style={S.infoRow}><span style={S.infoKey}>{k}</span><span>{v || "—"}</span></div>
                ))}
              </div>

              <div style={S.card}>
                <h3 style={S.cardTitle}>🏡 Disputed Parcel</h3>
                {[
                  ["Parcel ID",   data.parcel_detail?.parcel_id],
                  ["ULPIN",       data.parcel_detail?.ulpin],
                  ["Survey No.",  data.parcel_detail?.survey_number],
                  ["Khata No.",   data.parcel_detail?.khata_number],
                  ["Area (m²)",   data.parcel_detail?.area_sqm?.toFixed(2)],
                  ["Land Use",    data.parcel_detail?.land_use_code],
                  ["Status",      data.parcel_detail?.status],
                  ["Village",     data.village_name],
                  ["Block",       data.block_name],
                  ["District",    data.district_name],
                ].map(([k,v]) => (
                  <div key={k} style={S.infoRow}><span style={S.infoKey}>{k}</span><span>{v || "—"}</span></div>
                ))}
              </div>

              {data.current_owner && (
                <div style={S.card}>
                  <h3 style={S.cardTitle}>📜 Current Recorded Owner</h3>
                  {[
                    ["Name",          data.current_owner.name],
                    ["Transfer Type", data.current_owner.type],
                    ["Deed Ref",      data.current_owner.deed],
                    ["Since",         data.current_owner.date ? new Date(data.current_owner.date).toLocaleDateString("en-IN") : "—"],
                  ].map(([k,v]) => (
                    <div key={k} style={S.infoRow}><span style={S.infoKey}>{k}</span><span>{v || "—"}</span></div>
                  ))}
                </div>
              )}

              {/* Uploaded docs */}
              <div style={S.card}>
                <h3 style={S.cardTitle}>📄 Submitted Documents ({(data.documents || []).length})</h3>
                {(data.documents || []).map(d => (
                  <div key={d._id} style={S.docRow}>
                    <div>
                      <div style={{ fontWeight: 600, fontSize: "0.875rem" }}>{d.title || d.original_filename}</div>
                      <div style={{ fontSize: "0.75rem", color: "#6b7280" }}>
                        {d.document_type} · {d.file_size_bytes ? `${(d.file_size_bytes/1024).toFixed(0)} KB` : ""}
                      </div>
                    </div>
                    <span style={{ ...S.badge, background: d.verification_status === "approved" ? "#2d6a4f" : d.verification_status === "rejected" ? "#e53e3e" : "#d97706" }}>
                      {d.verification_status || "pending"}
                    </span>
                  </div>
                ))}
                {!data.documents?.length && <p style={{ color: "#9ca3af", fontSize: "0.875rem" }}>No documents submitted.</p>}
              </div>
            </div>
          </div>
        )}

        {/* ════════════════════════════════════════════════════════════════
            TAB: LAND RECORDS
        ════════════════════════════════════════════════════════════════ */}
        {activeTab === "records" && (
          <div>
            {/* Govt record search */}
            <div style={S.card}>
              <div style={S.cardHeader}>
                <h3 style={S.cardTitle}>🏛 Government Land Record Verification</h3>
                <button style={S.searchBtn} onClick={handleGovtSearch} disabled={govtLoading}>
                  {govtLoading ? "Searching…" : "🔍 Search Records"}
                </button>
              </div>
              <div style={S.demoBanner}>
                ⚠ DEMO DATA ONLY — Not connected to official government records. Integration requires authorized state API credentials.
              </div>
              {govtRecords && (
                govtRecords.error ? (
                  <p style={{ color: "#e53e3e" }}>{govtRecords.error}</p>
                ) : (
                  <div>
                    <p style={{ fontSize: "0.78rem", color: "#9ca3af", marginBottom: "0.5rem" }}>{govtRecords.disclaimer}</p>
                    {(govtRecords.results || []).map((r, i) => (
                      <div key={i} style={S.govtRecord}>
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
                    {!govtRecords.results?.length && <p style={{ color: "#9ca3af" }}>No records found for this parcel.</p>}
                  </div>
                )
              )}
            </div>

            {/* Ownership history */}
            {(data.ownership_history || []).length > 0 && (
              <div style={S.card}>
                <h3 style={S.cardTitle}>🔄 Ownership History</h3>
                {data.ownership_history.map((o, i) => (
                  <div key={i} style={S.ownershipRow}>
                    <div style={{ flex: 1 }}>
                      <div style={{ fontWeight: 600, fontSize: "0.875rem" }}>
                        {o.owner_id || "Unknown"}
                        {o.is_current && <span style={{ ...S.badge, background: "#2d6a4f", marginLeft: 8, fontSize: "0.72rem" }}>Current</span>}
                      </div>
                      <div style={{ fontSize: "0.75rem", color: "#6b7280" }}>
                        {o.transfer_type} · {o.deed_reference} · {o.acquired_date ? new Date(o.acquired_date).toLocaleDateString("en-IN") : ""}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}

            {/* Parcel geometry preview */}
            {data.parcel_detail?.geometry && (
              <div style={S.card}>
                <h3 style={S.cardTitle}>🗺 Parcel Geometry (GeoJSON)</h3>
                <pre style={S.geoBox}>{JSON.stringify(data.parcel_detail.geometry, null, 2)}</pre>
                <button style={{ ...S.searchBtn, marginTop: "0.5rem" }}
                  onClick={() => navigate(`/map?parcel=${data.parcel_detail._id}`)}>
                  View on Map →
                </button>
              </div>
            )}
          </div>
        )}

        {/* ════════════════════════════════════════════════════════════════
            TAB: DOCUMENTS NEEDED (CITIZEN UPLOAD)
        ════════════════════════════════════════════════════════════════ */}
        {activeTab === "docs_needed" && isCitizen && (
          <div>
            <div style={S.docsAlertBanner}>
              ⚠ The Revenue Officer has requested {pendingDocRequests.length} document{pendingDocRequests.length > 1 ? "s" : ""} for this dispute.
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
                          {["sale_deed","khasra","khatauni","will","partition_deed","death_certificate","power_of_attorney","affidavit","other"]
                            .map(v => <option key={v} value={v}>{v.replace(/_/g," ")}</option>)}
                        </select>
                      </div>
                      <div style={{ display: "flex", gap: "0.5rem" }}>
                        <button style={S.submitBtn} onClick={() => handleRespondDoc(idx)} disabled={submittingDoc}>
                          {submittingDoc ? "Uploading…" : "⬆ Submit Document"}
                        </button>
                        <button style={S.toggleBtn}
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
              <div style={S.card}>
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

        {/* ════════════════════════════════════════════════════════════════
            TAB: MESSAGES
        ════════════════════════════════════════════════════════════════ */}
        {activeTab === "messages" && (
          <div style={S.card}>
            <h3 style={S.cardTitle}>💬 Case Communication</h3>
            <p style={{ fontSize: "0.78rem", color: "#9ca3af", marginBottom: "0.5rem" }}>
              Private conversation between complainant and Revenue Officer for this dispute.
            </p>
            <div style={S.msgList}>
              {messages.length === 0 && (
                <p style={{ color: "#9ca3af", textAlign: "center", padding: "1.5rem" }}>No messages yet.</p>
              )}
              {messages.map((m, i) => (
                <div key={i} style={{
                  ...S.msgBubble,
                  alignSelf: m.sender_role === "citizen" ? "flex-start" : "flex-end",
                  background: m.sender_role === "citizen" ? "#fff" : "#eff6ff",
                }}>
                  <div style={{ fontSize: "0.72rem", color: "#9ca3af", marginBottom: 2 }}>
                    <strong>{m.sender_role === "citizen" ? "Citizen" : "Revenue Officer"}</strong>
                    {m.is_internal && isOfficer && <span style={S.internalTag}>INTERNAL</span>}
                    {" · "}{m.sent_at ? new Date(m.sent_at).toLocaleString("en-IN") : ""}
                  </div>
                  <div style={{ fontSize: "0.875rem", lineHeight: 1.5 }}>{m.message}</div>
                </div>
              ))}
              <div ref={msgEndRef} />
            </div>
            <form onSubmit={handleSendMessage} style={S.msgForm}>
              <textarea style={S.msgInput} rows={2}
                placeholder="Type your message…"
                value={newMessage} onChange={e => setNewMessage(e.target.value)} required />
              {isOfficer && (
                <label style={{ fontSize: "0.78rem", cursor: "pointer", display: "flex", alignItems: "center", gap: 4 }}>
                  <input type="checkbox" checked={isInternal} onChange={e => setIsInternal(e.target.checked)} />
                  Internal note (hidden from citizen)
                </label>
              )}
              <button type="submit" style={S.sendBtn} disabled={sending}>
                {sending ? "Sending…" : "Send →"}
              </button>
            </form>
          </div>
        )}

        {/* ════════════════════════════════════════════════════════════════
            TAB: FINDINGS
        ════════════════════════════════════════════════════════════════ */}
        {activeTab === "findings" && (
          <div>
            {remarks.length === 0 && (
              <p style={{ color: "#9ca3af", fontSize: "0.875rem", marginBottom: "0.75rem" }}>No officer findings recorded yet.</p>
            )}
            {remarks.map((r, i) => (
              <div key={i} style={S.remarkCard}>
                <div style={S.remarkHeader}>
                  <span style={{ fontWeight: 700, fontSize: "0.875rem" }}>{r.officer_name || "Officer"}</span>
                  <span style={{ fontSize: "0.75rem", color: "#6b7280" }}>{r.designation}</span>
                  <span style={{ ...S.badge, background: r.is_public ? "#2d6a4f" : "#7c3aed", fontSize: "0.7rem", marginLeft: "auto" }}>
                    {r.is_public ? "Public" : "Internal"}
                  </span>
                  <span style={{ fontSize: "0.72rem", color: "#9ca3af" }}>
                    {r.created_at ? new Date(r.created_at).toLocaleString("en-IN") : ""}
                  </span>
                </div>
                {r.remark_type && (
                  <div style={S.remarkType}>{r.remark_type.replace(/_/g, " ")}</div>
                )}
                <div style={{ fontSize: "0.875rem", lineHeight: 1.6, marginBottom: "0.4rem" }}>{r.remark}</div>
                {r.verification_field && (
                  <div style={S.verifyRow}>
                    <span style={{ fontSize: "0.75rem", color: "#6b7280" }}>Field: {r.verification_field}</span>
                    <span style={{ ...S.badge, background: r.verification_status === "verified" ? "#2d6a4f" : "#d97706", fontSize: "0.72rem" }}>
                      {r.verification_status?.replace(/_/g, " ")}
                    </span>
                  </div>
                )}
                {r.next_action && (
                  <div style={{ fontSize: "0.78rem", color: "#0369a1", marginTop: 4 }}>→ Next: {r.next_action}</div>
                )}
              </div>
            ))}

            {/* Add finding — officer only */}
            {isOfficer && (
              <div style={S.card}>
                <h3 style={S.cardTitle}>Add Investigation Finding</h3>
                <form onSubmit={handleAddRemark}>
                  <div style={S.fieldGrid2}>
                    <div style={S.fieldGroup}>
                      <label style={S.label}>Finding Type</label>
                      <select style={S.inputFull} value={remarkType} onChange={e => setRemarkType(e.target.value)}>
                        {["general","verification","survey_required","evidence_review","escalation"].map(v =>
                          <option key={v} value={v}>{v.replace(/_/g," ")}</option>)}
                      </select>
                    </div>
                    <div style={S.fieldGroup}>
                      <label style={S.label}>Record / Field Examined</label>
                      <input style={S.inputFull} value={verifyField}
                        onChange={e => setVerifyField(e.target.value)}
                        placeholder="e.g. Jamabandi, ownership_record" />
                    </div>
                    <div style={S.fieldGroup}>
                      <label style={S.label}>Verification Status</label>
                      <select style={S.inputFull} value={verifyStatus} onChange={e => setVerifyStatus(e.target.value)}>
                        <option value="">— Select —</option>
                        {VERIFICATION_OPTIONS.map(v => <option key={v.value} value={v.value}>{v.label}</option>)}
                      </select>
                    </div>
                    <div style={S.fieldGroup}>
                      <label style={S.label}>Proposed Next Action</label>
                      <input style={S.inputFull} value={nextAction} onChange={e => setNextAction(e.target.value)}
                        placeholder="e.g. assign_survey, await_citizen_response" />
                    </div>
                  </div>
                  <div style={S.fieldGroup}>
                    <label style={S.label}>Finding / Observation <span style={{ color: "#e53e3e" }}>*</span></label>
                    <textarea style={{ ...S.inputFull, minHeight: 90 }} rows={3}
                      value={remarkText} onChange={e => setRemarkText(e.target.value)}
                      placeholder="Describe the records examined, evidence reviewed, discrepancies found…"
                      required />
                  </div>
                  <label style={{ fontSize: "0.82rem", cursor: "pointer", display: "flex", alignItems: "center", gap: 4, marginBottom: "0.75rem" }}>
                    <input type="checkbox" checked={remarkPublic} onChange={e => setRemarkPublic(e.target.checked)} />
                    Make visible to citizen (public finding)
                  </label>
                  <button type="submit" style={S.submitBtn} disabled={addingRemark}>
                    {addingRemark ? "Recording…" : "Record Finding"}
                  </button>
                </form>
              </div>
            )}
          </div>
        )}

        {/* ════════════════════════════════════════════════════════════════
            TAB: TIMELINE
        ════════════════════════════════════════════════════════════════ */}
        {activeTab === "timeline" && (
          <div style={S.card}>
            <h3 style={S.cardTitle}>📅 Dispute Timeline</h3>
            {(data.history || []).length === 0 ? (
              <p style={{ color: "#9ca3af" }}>No history recorded yet.</p>
            ) : (
              <div style={{ position: "relative", paddingLeft: "1.5rem" }}>
                {data.history.map((h, i) => (
                  <div key={i} style={S.timelineItem}>
                    <div style={S.timelineDot} />
                    {i < data.history.length - 1 && <div style={S.timelineLine} />}
                    <div>
                      <div style={{ fontWeight: 700, fontSize: "0.875rem", textTransform: "capitalize" }}>
                        {(h.new_status || h.status || "update")?.replace(/_/g, " ")}
                      </div>
                      <div style={{ fontSize: "0.75rem", color: "#9ca3af" }}>
                        {h.changed_at ? new Date(h.changed_at).toLocaleString("en-IN") : ""}
                      </div>
                      {h.public_remarks && (
                        <div style={{ fontSize: "0.82rem", color: "#374151", marginTop: 2 }}>
                          {h.public_remarks}
                        </div>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}

        {/* ════════════════════════════════════════════════════════════════
            TAB: ACTIONS (OFFICER ONLY)
        ════════════════════════════════════════════════════════════════ */}
        {activeTab === "actions" && isOfficer && (
          <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>

            {/* Update status */}
            {!["resolved","closed"].includes(data.status) && (
              <div style={S.card}>
                <h3 style={S.cardTitle}>Update Dispute Status</h3>
                <div style={S.fieldGrid2}>
                  <div style={S.fieldGroup}>
                    <label style={S.label}>New Status</label>
                    <select style={S.inputFull} value={newStatus} onChange={e => setNewStatus(e.target.value)}>
                      <option value="">— Select —</option>
                      {data.status === "open" && <option value="under_investigation">Move to Under Investigation</option>}
                      {data.status === "under_investigation" && (
                        <>
                          <option value="resolved">Mark as Resolved</option>
                          <option value="closed">Close Case</option>
                        </>
                      )}
                    </select>
                  </div>
                  <div style={S.fieldGroup}>
                    <label style={S.label}>Public Remarks {(newStatus === "resolved" || newStatus === "closed") && <span style={{ color: "#e53e3e" }}>*</span>}</label>
                    <input style={S.inputFull} value={publicRemark} onChange={e => setPublicRemark(e.target.value)}
                      placeholder="Visible to citizen…" />
                  </div>
                </div>
                {isOfficer && (
                  <div style={S.fieldGroup}>
                    <label style={S.label}>Internal Notes (officer only)</label>
                    <input style={S.inputFull} value={internalNote} onChange={e => setInternalNote(e.target.value)}
                      placeholder="Not visible to citizen…" />
                  </div>
                )}
                <button style={S.submitBtn} onClick={handleStatusUpdate} disabled={updating}>
                  {updating ? "Updating…" : "Update Status"}
                </button>
              </div>
            )}

            {/* Request document from complainant */}
            <div style={S.card}>
              <div style={S.cardHeader}>
                <h3 style={S.cardTitle}>Request Document from Complainant</h3>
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
                    {requestingDoc ? "Sending…" : "Send Request to Complainant"}
                  </button>
                </form>
              )}
            </div>

            {/* Escalate to DC */}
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
                    <label style={S.label}>Recommendation for DC</label>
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

        {/* ── DC Collector Actions tab ──────────────────────────────────── */}
        {activeTab === "dc_actions" && isDC && data?.escalation && (
          <CollectorActionsPanel
            escalation={data.escalation}
            dcAction={dcAction} setDCAction={setDCAction}
            dcField={dcField} setDCField={setDCField}
            submittingDC={submittingDC}
            handleDCAction={handleDCAction}
            S={S}
          />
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
  dispType:{ background: "#fce7f3", color: "#9d174d", padding: "2px 8px", borderRadius: 4, fontSize: "0.75rem", textTransform: "capitalize" },
  overdueBadge: { background: "#fee2e2", color: "#dc2626", padding: "2px 8px", borderRadius: 4, fontSize: "0.75rem", fontWeight: 700 },
  escalatedBadge: { background: "#dbeafe", color: "#1e40af", padding: "2px 8px", borderRadius: 4, fontSize: "0.75rem", fontWeight: 700 },
  actionBanner: { background: "#dcfce7", border: "1px solid #86efac", color: "#166534", borderRadius: 7, padding: "8px 14px", marginBottom: "0.75rem", display: "flex", alignItems: "center", gap: "0.5rem" },
  tabRow:  { display: "flex", borderBottom: "2px solid #e5e7eb", marginBottom: "1rem", flexWrap: "wrap" },
  tab:     { padding: "0.5rem 1rem", border: "none", background: "none", cursor: "pointer", fontSize: "0.875rem", color: "#6b7280", borderBottom: "2px solid transparent", marginBottom: "-2px" },
  tabActive: { color: "#1a365d", fontWeight: 700, borderBottomColor: "#1a365d" },
  twoCol:  { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" },
  card:    { background: "#fff", borderRadius: 10, padding: "1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", marginBottom: "1rem" },
  cardHeader: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" },
  cardTitle: { fontWeight: 700, color: "#1a365d", fontSize: "0.95rem", margin: "0 0 0.75rem" },
  infoRow: { display: "flex", justifyContent: "space-between", padding: "0.3rem 0", borderBottom: "1px solid #f9fafb", fontSize: "0.825rem" },
  infoKey: { color: "#6b7280", fontWeight: 500 },
  descBox: { background: "#f9fafb", border: "1px solid #e5e7eb", borderRadius: 7, padding: "0.75rem", fontSize: "0.875rem", lineHeight: 1.6 },
  docRow:  { display: "flex", justifyContent: "space-between", alignItems: "center", padding: "0.5rem 0", borderBottom: "1px solid #f3f4f6" },
  govtRecord: { background: "#f8fafc", borderRadius: 7, padding: "0.75rem", marginBottom: "0.5rem", border: "1px solid #e2e8f0" },
  demoBanner: { background: "#fef3c7", border: "1px solid #fcd34d", borderRadius: 7, padding: "8px 12px", fontSize: "0.78rem", color: "#92400e", marginBottom: "0.75rem" },
  ownershipRow: { display: "flex", padding: "0.6rem 0", borderBottom: "1px solid #f3f4f6" },
  geoBox:  { background: "#f9fafb", padding: "0.75rem", borderRadius: 6, fontSize: "0.72rem", overflowX: "auto", maxHeight: 200 },
  msgList: { maxHeight: 350, overflowY: "auto", display: "flex", flexDirection: "column", gap: "0.5rem", padding: "0.5rem", background: "#f8fafc", borderRadius: 7, marginBottom: "0.75rem" },
  msgBubble: { maxWidth: "78%", padding: "0.5rem 0.75rem", borderRadius: 10, boxShadow: "0 1px 3px rgba(0,0,0,0.08)" },
  msgForm: { display: "flex", flexDirection: "column", gap: "0.5rem" },
  msgInput: { padding: "0.5rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 7, resize: "none", fontSize: "0.875rem" },
  sendBtn: { padding: "0.4rem 1rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", alignSelf: "flex-end", fontWeight: 600 },
  internalTag: { background: "#7c3aed", color: "#fff", padding: "1px 5px", borderRadius: 4, fontSize: "0.65rem", marginLeft: 4 },
  remarkCard: { background: "#fff", borderRadius: 10, padding: "1rem", boxShadow: "0 1px 6px rgba(0,0,0,0.07)", marginBottom: "0.75rem", border: "1px solid #e5e7eb" },
  remarkHeader: { display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.4rem", flexWrap: "wrap" },
  remarkType: { background: "#fce7f3", color: "#9d174d", padding: "1px 7px", borderRadius: 10, fontSize: "0.75rem", display: "inline-block", marginBottom: "0.3rem" },
  verifyRow: { display: "flex", alignItems: "center", gap: "0.5rem", marginTop: 4 },
  timelineItem: { position: "relative", marginBottom: "1.25rem" },
  timelineDot: { position: "absolute", left: "-1.5rem", top: 4, width: 10, height: 10, borderRadius: "50%", background: "#e53e3e", border: "2px solid #fca5a5" },
  timelineLine: { position: "absolute", left: "-1.46rem", top: 14, width: 2, height: "calc(100% + 0.5rem)", background: "#fee2e2" },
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
