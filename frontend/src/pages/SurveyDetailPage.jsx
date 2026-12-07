/**
 * SurveyDetailPage — full survey verification view.
 *
 * Shows:
 *  - Survey overview (ID, status, surveyed date, equipment)
 *  - Surveyor details (name, designation, employee ID)
 *  - Land parcel details (survey no., khata, area, land use, village, district)
 *  - Current ownership
 *  - Assignment details (notes, due date, assigned by)
 *  - Proposed geometry & area
 *  - Overlap / conflict flags
 *  - Original geometry (before this survey)
 *  - Field notes
 *  - Officer actions: approve / reject
 */
import React, { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { getSurveyDetail } from "../api/cases";
import { approveSurvey } from "../api/surveys";
import { useAuthStore } from "../store/authStore";

const STATUS_COLORS = {
  pending_review: "#d97706",
  approved:       "#2d6a4f",
  rejected:       "#e53e3e",
};

export default function SurveyDetailPage() {
  const { surveyId } = useParams();
  const navigate     = useNavigate();
  const { user }     = useAuthStore();

  const isOfficer = ["revenue_officer", "district_collector", "admin"].includes(user?.role);
  const isSurveyor = user?.role === "surveyor";

  const [data,       setData]       = useState(null);
  const [loading,    setLoading]    = useState(true);
  const [activeTab,  setActiveTab]  = useState("overview");
  const [approving,  setApproving]  = useState(false);
  const [rejectNote, setRejectNote] = useState("");
  const [msg,        setMsg]        = useState("");

  const load = async () => {
    setLoading(true);
    try {
      const r = await getSurveyDetail(surveyId);
      setData(r.data.data);
    } catch (e) {
      console.error(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, [surveyId]);

  const handleApprove = async () => {
    setApproving(true);
    try {
      await approveSurvey(surveyId);
      setMsg("Survey approved. Parcel geometry updated.");
      load();
    } catch (err) {
      setMsg(err.response?.data?.message || "Approval failed.");
    } finally { setApproving(false); }
  };

  if (loading) return <div><Navbar /><div style={S.page}><p style={{ color: "#6b7280" }}>Loading survey…</p></div></div>;
  if (!data)   return <div><Navbar /><div style={S.page}><p style={{ color: "#e53e3e" }}>Survey not found.</p></div></div>;

  const TABS = [
    { key: "overview",  label: "Overview" },
    { key: "parcel",    label: "Land Details" },
    { key: "geometry",  label: "Geometry & Area" },
    { key: "conflicts", label: `Conflicts (${data.overlap_flags?.length || 0})` },
    ...(isOfficer ? [{ key: "actions", label: "⚡ Actions" }] : []),
  ];

  return (
    <div>
      <Navbar />
      <div style={S.page}>

        {/* Header */}
        <div style={S.header}>
          <div>
            <button style={S.backBtn} onClick={() => navigate("/surveys")}>← Back to Surveys</button>
            <h1 style={S.heading}>{data.survey_id}</h1>
            <div style={{ display: "flex", gap: "0.5rem", alignItems: "center", marginTop: 4, flexWrap: "wrap" }}>
              <span style={{ ...S.badge, background: STATUS_COLORS[data.review_status] || "#6b7280" }}>
                {data.review_status?.replace(/_/g, " ")}
              </span>
              {data.has_conflicts && (
                <span style={S.conflictBadge}>⚠ {data.overlap_flags?.length} Overlap(s) Detected</span>
              )}
              {data.is_overdue && <span style={S.overdueBadge}>⏰ OVERDUE</span>}
            </div>
          </div>
        </div>

        {msg && (
          <div style={{ background: msg.includes("failed") || msg.includes("cannot") ? "#fee2e2" : "#dcfce7",
            border: `1px solid ${msg.includes("failed") ? "#fca5a5" : "#86efac"}`,
            color: msg.includes("failed") ? "#dc2626" : "#166534",
            borderRadius: 7, padding: "8px 14px", marginBottom: "0.75rem",
            display: "flex", justifyContent: "space-between" }}>
            {msg}
            <button style={{ background: "none", border: "none", cursor: "pointer" }} onClick={() => setMsg("")}>✕</button>
          </div>
        )}

        {/* Tabs */}
        <div style={S.tabRow}>
          {TABS.map(t => (
            <button key={t.key} style={{ ...S.tab, ...(activeTab === t.key ? S.tabActive : {}) }}
              onClick={() => setActiveTab(t.key)}>
              {t.label}
            </button>
          ))}
        </div>

        {/* ── OVERVIEW ─────────────────────────────────────────────── */}
        {activeTab === "overview" && (
          <div style={S.twoCol}>
            <div>
              <div style={S.card}>
                <h3 style={S.cardTitle}>📐 Survey Information</h3>
                {[
                  ["Survey ID",       data.survey_id],
                  ["Status",          data.review_status?.replace(/_/g, " ")],
                  ["Surveyed On",     data.surveyed_at ? new Date(data.surveyed_at).toLocaleString("en-IN") : "—"],
                  ["Equipment Used",  data.equipment_used || "—"],
                  ["Proposed Area",   data.proposed_area_sqm ? `${data.proposed_area_sqm.toFixed(2)} m² (${(data.proposed_area_sqm/10000).toFixed(4)} ha)` : "—"],
                  ["Conflicts",       data.has_conflicts ? `⚠ ${data.overlap_flags?.length} overlap(s)` : "✓ None"],
                ].map(([k,v]) => (
                  <div key={k} style={S.infoRow}>
                    <span style={S.infoKey}>{k}</span>
                    <span style={{ color: k === "Conflicts" && data.has_conflicts ? "#e53e3e" : "inherit" }}>{v}</span>
                  </div>
                ))}
              </div>

              <div style={S.card}>
                <h3 style={S.cardTitle}>📝 Field Notes</h3>
                <div style={S.descBox}>{data.field_notes || "No field notes recorded."}</div>
              </div>

              {data.approved_by_name && (
                <div style={S.card}>
                  <h3 style={S.cardTitle}>✅ Approval Info</h3>
                  {[
                    ["Approved By",  data.approved_by_name],
                    ["Approved At",  data.approved_at ? new Date(data.approved_at).toLocaleString("en-IN") : "—"],
                  ].map(([k,v]) => (
                    <div key={k} style={S.infoRow}><span style={S.infoKey}>{k}</span><span>{v}</span></div>
                  ))}
                </div>
              )}
            </div>

            <div>
              {/* Surveyor */}
              <div style={S.card}>
                <h3 style={S.cardTitle}>👷 Surveyor Details</h3>
                {[
                  ["Name",          data.surveyor_profile?.full_name || data.surveyor_user?.username],
                  ["Email",         data.surveyor_user?.email],
                  ["Phone",         data.surveyor_profile?.phone],
                  ["Designation",   data.surveyor_profile?.designation || "Land Surveyor"],
                  ["Employee ID",   data.surveyor_profile?.employee_id],
                  ["Department",    data.surveyor_profile?.department],
                ].filter(([,v]) => v).map(([k,v]) => (
                  <div key={k} style={S.infoRow}><span style={S.infoKey}>{k}</span><span>{v}</span></div>
                ))}
              </div>

              {/* Assignment */}
              {data.assignment && (
                <div style={S.card}>
                  <h3 style={S.cardTitle}>📋 Assignment Details</h3>
                  {[
                    ["Assignment ID", data.assignment.assignment_id],
                    ["Assigned By",   data.assigned_by_name || "—"],
                    ["Due Date",      data.assignment.due_date ? new Date(data.assignment.due_date).toLocaleDateString("en-IN") : "—"],
                    ["Assignment Status", data.assignment.status],
                    ["Notes",         data.assignment.notes || "—"],
                  ].map(([k,v]) => (
                    <div key={k} style={S.infoRow}><span style={S.infoKey}>{k}</span><span>{v}</span></div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}

        {/* ── LAND DETAILS ─────────────────────────────────────────── */}
        {activeTab === "parcel" && (
          <div style={S.twoCol}>
            <div style={S.card}>
              <h3 style={S.cardTitle}>🏡 Land Parcel</h3>
              {[
                ["Parcel ID",    data.parcel_detail?.parcel_id],
                ["ULPIN",        data.parcel_detail?.ulpin],
                ["Survey No.",   data.parcel_detail?.survey_number],
                ["Khata No.",    data.parcel_detail?.khata_number],
                ["Area (m²)",    data.parcel_detail?.area_sqm?.toFixed(2)],
                ["Land Use",     data.parcel_detail?.land_use_code],
                ["Status",       data.parcel_detail?.status],
                ["Village",      data.village_name],
                ["Block",        data.block_name],
                ["District",     data.district_name],
              ].map(([k,v]) => (
                <div key={k} style={S.infoRow}><span style={S.infoKey}>{k}</span><span>{v || "—"}</span></div>
              ))}
              <button style={{ ...S.btn, marginTop: "0.75rem", background: "#2563eb" }}
                onClick={() => window.open(`/parcels/${data.parcel_detail?._id}`, "_blank")}>
                View Full Parcel Details →
              </button>
            </div>

            <div style={S.card}>
              <h3 style={S.cardTitle}>📜 Current Recorded Owner</h3>
              {data.current_owner_name ? (
                <>
                  <div style={S.infoRow}><span style={S.infoKey}>Name</span><span>{data.current_owner_name}</span></div>
                  <div style={S.infoRow}><span style={S.infoKey}>Deed Reference</span><span>{data.current_owner_deed || "—"}</span></div>
                </>
              ) : (
                <p style={{ color: "#9ca3af", fontSize: "0.875rem" }}>Ownership record not available.</p>
              )}

              <h3 style={{ ...S.cardTitle, marginTop: "1.25rem" }}>📍 Original Geometry (Before Survey)</h3>
              {data.original_geometry ? (
                <>
                  <div style={S.infoRow}>
                    <span style={S.infoKey}>Area (before)</span>
                    <span>{data.original_geometry.area_sqm?.toFixed(2)} m²</span>
                  </div>
                  <div style={S.infoRow}>
                    <span style={S.infoKey}>Recorded At</span>
                    <span>{data.original_geometry.recorded_at ? new Date(data.original_geometry.recorded_at).toLocaleDateString("en-IN") : "—"}</span>
                  </div>
                </>
              ) : (
                <p style={{ color: "#9ca3af", fontSize: "0.875rem" }}>No previous geometry record. This may be the first survey.</p>
              )}
            </div>
          </div>
        )}

        {/* ── GEOMETRY & AREA ──────────────────────────────────────── */}
        {activeTab === "geometry" && (
          <div>
            <div style={S.card}>
              <h3 style={S.cardTitle}>📐 Proposed Geometry</h3>
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem", marginBottom: "1rem" }}>
                <div>
                  <div style={S.infoRow}><span style={S.infoKey}>Proposed Area</span><strong>{data.proposed_area_sqm?.toFixed(2)} m²</strong></div>
                  <div style={S.infoRow}><span style={S.infoKey}>Proposed Area (ha)</span><strong>{data.proposed_area_sqm ? (data.proposed_area_sqm/10000).toFixed(4) : "—"} ha</strong></div>
                  {data.parcel_detail?.area_sqm && (
                    <>
                      <div style={S.infoRow}><span style={S.infoKey}>Original Area</span><span>{data.parcel_detail.area_sqm.toFixed(2)} m²</span></div>
                      <div style={S.infoRow}>
                        <span style={S.infoKey}>Difference</span>
                        <span style={{ color: Math.abs(data.proposed_area_sqm - data.parcel_detail.area_sqm) > 100 ? "#e53e3e" : "#2d6a4f", fontWeight: 600 }}>
                          {(data.proposed_area_sqm - data.parcel_detail.area_sqm).toFixed(2)} m²
                          {Math.abs(data.proposed_area_sqm - data.parcel_detail.area_sqm) > 100 && " ⚠ Significant difference"}
                        </span>
                      </div>
                    </>
                  )}
                  <div style={S.infoRow}><span style={S.infoKey}>Geometry Type</span><span>{data.proposed_geometry?.type}</span></div>
                </div>
              </div>
              {data.proposed_geometry && (
                <>
                  <h4 style={{ fontSize: "0.85rem", fontWeight: 600, color: "#374151", marginBottom: "0.4rem" }}>GeoJSON</h4>
                  <pre style={S.geoBox}>{JSON.stringify(data.proposed_geometry, null, 2)}</pre>
                </>
              )}
            </div>
          </div>
        )}

        {/* ── CONFLICTS ────────────────────────────────────────────── */}
        {activeTab === "conflicts" && (
          <div style={S.card}>
            <h3 style={S.cardTitle}>⚠ Overlap / Conflict Flags</h3>
            {!data.has_conflicts ? (
              <div style={{ background: "#dcfce7", border: "1px solid #86efac", borderRadius: 8, padding: "1rem", color: "#166534" }}>
                ✓ No overlaps detected. The proposed geometry does not intersect with any existing parcel.
              </div>
            ) : (
              <>
                <div style={{ background: "#fee2e2", border: "1px solid #fca5a5", borderRadius: 8, padding: "0.75rem", color: "#991b1b", marginBottom: "0.75rem" }}>
                  ⚠ {data.overlap_flags?.length} overlap(s) detected. Human review required before approving.
                </div>
                {(data.overlap_flags || []).map((f, i) => (
                  <div key={i} style={{ background: "#fff7ed", border: "1px solid #fed7aa", borderRadius: 8, padding: "0.75rem", marginBottom: "0.5rem" }}>
                    <div style={{ fontWeight: 600, fontSize: "0.875rem" }}>
                      Overlap with Parcel: {f.parcel_id || f.parcel_object_id}
                    </div>
                    {f.survey_number && (
                      <div style={{ fontSize: "0.78rem", color: "#6b7280" }}>Survey No: {f.survey_number}</div>
                    )}
                    {f.overlap_area_sqm !== undefined && (
                      <div style={{ fontSize: "0.78rem", color: "#92400e", marginTop: 2 }}>
                        Overlap Area: {f.overlap_area_sqm.toFixed(2)} m²
                        {f.overlap_percentage_of_new !== undefined && ` (${f.overlap_percentage_of_new.toFixed(1)}% of proposed area)`}
                      </div>
                    )}
                    {f.note && <div style={{ fontSize: "0.78rem", color: "#374151", marginTop: 2 }}>{f.note}</div>}
                  </div>
                ))}
                <div style={{ background: "#fef3c7", border: "1px solid #fcd34d", borderRadius: 7, padding: "8px 12px", fontSize: "0.8rem", color: "#92400e" }}>
                  ⚠ An intersection does not automatically establish encroachment or illegal ownership. Human review is required.
                </div>
              </>
            )}
          </div>
        )}

        {/* ── ACTIONS (OFFICER ONLY) ────────────────────────────────── */}
        {activeTab === "actions" && isOfficer && (
          <div style={{ display: "flex", flexDirection: "column", gap: "1rem" }}>

            {data.review_status === "pending_review" ? (
              <>
                {data.has_conflicts && (
                  <div style={{ background: "#fee2e2", border: "1px solid #fca5a5", borderRadius: 8, padding: "1rem", color: "#991b1b" }}>
                    ⚠ This survey has {data.overlap_flags?.length} overlap(s). Review the Conflicts tab carefully before approving.
                    Approving will update the official parcel boundary.
                  </div>
                )}

                <div style={S.card}>
                  <h3 style={S.cardTitle}>Approve Survey</h3>
                  <p style={{ fontSize: "0.875rem", color: "#6b7280", marginBottom: "1rem" }}>
                    Approving this survey will update the official parcel boundary to the proposed geometry.
                    The previous geometry will be preserved in history. This action cannot be undone.
                  </p>
                  <div style={{ display: "flex", gap: "0.75rem", flexWrap: "wrap" }}>
                    <button style={{ ...S.btn, background: "#2d6a4f" }} onClick={handleApprove} disabled={approving}>
                      {approving ? "Approving…" : "✓ Approve Survey & Update Boundary"}
                    </button>
                  </div>
                </div>
              </>
            ) : (
              <div style={{ background: "#f0fdf4", border: "1px solid #86efac", borderRadius: 8, padding: "1rem", color: "#166534" }}>
                ✓ This survey has already been <strong>{data.review_status}</strong>.
                {data.approved_by_name && ` Approved by ${data.approved_by_name}.`}
              </div>
            )}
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
  conflictBadge: { background: "#fee2e2", color: "#dc2626", padding: "2px 8px", borderRadius: 4, fontSize: "0.75rem", fontWeight: 700 },
  overdueBadge:  { background: "#fef3c7", color: "#92400e", padding: "2px 8px", borderRadius: 4, fontSize: "0.75rem", fontWeight: 700 },
  tabRow:  { display: "flex", borderBottom: "2px solid #e5e7eb", marginBottom: "1rem", flexWrap: "wrap" },
  tab:     { padding: "0.5rem 1rem", border: "none", background: "none", cursor: "pointer", fontSize: "0.875rem", color: "#6b7280", borderBottom: "2px solid transparent", marginBottom: "-2px" },
  tabActive: { color: "#1a365d", fontWeight: 700, borderBottomColor: "#1a365d" },
  twoCol:  { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem" },
  card:    { background: "#fff", borderRadius: 10, padding: "1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", marginBottom: "1rem" },
  cardTitle: { fontWeight: 700, color: "#1a365d", fontSize: "0.95rem", margin: "0 0 0.75rem" },
  infoRow: { display: "flex", justifyContent: "space-between", padding: "0.3rem 0", borderBottom: "1px solid #f9fafb", fontSize: "0.825rem" },
  infoKey: { color: "#6b7280", fontWeight: 500 },
  descBox: { background: "#f9fafb", border: "1px solid #e5e7eb", borderRadius: 7, padding: "0.75rem", fontSize: "0.875rem", lineHeight: 1.6 },
  geoBox:  { background: "#f9fafb", padding: "0.75rem", borderRadius: 6, fontSize: "0.72rem", overflowX: "auto", maxHeight: 250 },
  btn:     { padding: "0.5rem 1.25rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 7, cursor: "pointer", fontWeight: 600, fontSize: "0.9rem" },
};
