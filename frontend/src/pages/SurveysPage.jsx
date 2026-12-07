import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { listSurveyRecords, approveSurvey, listAssignments } from "../api/surveys";
import { useAuthStore } from "../store/authStore";

const REVIEW_COLORS = {
  pending_review: "#d97706",
  approved:       "#2d6a4f",
  rejected:       "#e53e3e",
};

export default function SurveysPage() {
  const { user }   = useAuthStore();
  const navigate   = useNavigate();
  const isOfficer  = ["revenue_officer", "district_collector", "admin"].includes(user?.role);
  const isSurveyor = user?.role === "surveyor";

  const [tab,          setTab]          = useState("records");
  const [records,      setRecords]      = useState([]);
  const [assignments,  setAssignments]  = useState([]);
  const [total,        setTotal]        = useState(0);
  const [aTotal,       setATotal]       = useState(0);
  const [page,         setPage]         = useState(1);
  const [aPage,        setAPage]        = useState(1);
  const [loading,      setLoading]      = useState(false);
  const [reviewFilter, setReviewFilter] = useState("");

  const fetchRecords = async () => {
    setLoading(true);
    try {
      const params = { page, page_size: 20 };
      if (reviewFilter) params.review_status = reviewFilter;
      const res = await listSurveyRecords(params);
      setRecords(res.data.data.results || []);
      setTotal(res.data.data.total || 0);
    } finally { setLoading(false); }
  };

  const fetchAssignments = async () => {
    setLoading(true);
    try {
      const res = await listAssignments({ page: aPage, page_size: 20 });
      setAssignments(res.data.data.results || []);
      setATotal(res.data.data.total || 0);
    } finally { setLoading(false); }
  };

  useEffect(() => { if (tab === "records") fetchRecords(); }, [page, tab, reviewFilter]);
  useEffect(() => { if (tab === "assignments") fetchAssignments(); }, [aPage, tab]);

  const handleApprove = async (e, id) => {
    e.stopPropagation();
    try {
      await approveSurvey(id);
      fetchRecords();
    } catch (err) { alert(err.response?.data?.message || "Approval failed."); }
  };

  return (
    <div>
      <Navbar />
      <div style={S.page}>
        <div style={S.header}>
          <h1 style={S.heading}>Surveys</h1>
          <div style={S.tabBtns}>
            <button style={{ ...S.tabBtn, ...(tab === "records" ? S.tabBtnActive : {}) }}
              onClick={() => setTab("records")}>📐 Survey Records</button>
            <button style={{ ...S.tabBtn, ...(tab === "assignments" ? S.tabBtnActive : {}) }}
              onClick={() => setTab("assignments")}>📋 Assignments</button>
          </div>
        </div>

        {/* ── SURVEY RECORDS ───────────────────────────────────────── */}
        {tab === "records" && (
          <>
            <div style={S.filters}>
              <select style={S.select} value={reviewFilter}
                onChange={e => { setReviewFilter(e.target.value); setPage(1); }}>
                <option value="">All Statuses</option>
                <option value="pending_review">Pending Review</option>
                <option value="approved">Approved</option>
              </select>
            </div>

            {loading ? <p style={{ color: "#6b7280" }}>Loading…</p> : (
              <div style={S.tableWrapper}>
                <table style={S.table}>
                  <thead>
                    <tr>
                      {["Survey ID", "Parcel", "Area (m²)", "Conflicts", "Status", "Date", "Actions"].map(h =>
                        <th key={h} style={S.th}>{h}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {records.map(r => (
                      <tr key={r._id} style={{ ...S.tr, cursor: "pointer" }}
                        onClick={() => navigate(`/surveys/${r._id}`)}>
                        <td style={S.td}>
                          <span style={{ color: "#1a365d", fontWeight: 600 }}>{r.survey_id}</span>
                        </td>
                        <td style={S.td}>
                          <span style={{ fontSize: "0.78rem", color: "#6b7280" }}>
                            {String(r.parcel_id).substring(0, 12)}…
                          </span>
                        </td>
                        <td style={S.td}>{r.proposed_area_sqm?.toFixed(2) || "—"}</td>
                        <td style={S.td}>
                          {r.has_conflicts
                            ? <span style={{ color: "#e53e3e", fontWeight: 600 }}>⚠ {r.overlap_flags?.length} overlap(s)</span>
                            : <span style={{ color: "#2d6a4f" }}>✓ None</span>}
                        </td>
                        <td style={S.td}>
                          <span style={{ ...S.badge, background: REVIEW_COLORS[r.review_status] || "#6b7280" }}>
                            {r.review_status?.replace(/_/g, " ")}
                          </span>
                        </td>
                        <td style={S.td}>{r.surveyed_at ? new Date(r.surveyed_at).toLocaleDateString("en-IN") : "—"}</td>
                        <td style={S.td} onClick={e => e.stopPropagation()}>
                          <div style={{ display: "flex", gap: "0.3rem" }}>
                            <button style={S.viewBtn} onClick={() => navigate(`/surveys/${r._id}`)}>
                              🔍 Details
                            </button>
                            {isOfficer && r.review_status === "pending_review" && (
                              <button style={S.approveBtn} onClick={e => handleApprove(e, r._id)}>
                                ✓ Approve
                              </button>
                            )}
                          </div>
                        </td>
                      </tr>
                    ))}
                    {records.length === 0 && (
                      <tr><td colSpan={7} style={{ ...S.td, textAlign: "center", color: "#9ca3af", padding: "2rem" }}>
                        No survey records found.
                      </td></tr>
                    )}
                  </tbody>
                </table>
                <div style={S.pagination}>
                  <button disabled={page === 1} onClick={() => setPage(p => p - 1)} style={S.pageBtn}>← Prev</button>
                  <span style={{ padding: "0 1rem" }}>Page {page} · {total} total</span>
                  <button disabled={page * 20 >= total} onClick={() => setPage(p => p + 1)} style={S.pageBtn}>Next →</button>
                </div>
              </div>
            )}
          </>
        )}

        {/* ── ASSIGNMENTS ──────────────────────────────────────────── */}
        {tab === "assignments" && (
          <>
            {loading ? <p style={{ color: "#6b7280" }}>Loading…</p> : (
              <div style={S.tableWrapper}>
                <table style={S.table}>
                  <thead>
                    <tr>
                      {["Assignment ID","Parcel","Status","Due Date","Notes","Actions"].map(h =>
                        <th key={h} style={S.th}>{h}</th>)}
                    </tr>
                  </thead>
                  <tbody>
                    {assignments.map(a => (
                      <tr key={a._id} style={S.tr}>
                        <td style={S.td}><span style={{ fontWeight: 600 }}>{a.assignment_id}</span></td>
                        <td style={S.td}><span style={{ fontSize: "0.78rem", color: "#6b7280" }}>{String(a.parcel_id).substring(0,12)}…</span></td>
                        <td style={S.td}>
                          <span style={{ ...S.badge, background: a.status === "completed" ? "#2d6a4f" : a.status === "submitted" ? "#0369a1" : "#d97706" }}>
                            {a.status}
                          </span>
                          {a.is_overdue && <span style={{ ...S.badge, background: "#e53e3e", marginLeft: 4 }}>Overdue</span>}
                        </td>
                        <td style={S.td}>{a.due_date ? new Date(a.due_date).toLocaleDateString("en-IN") : "—"}</td>
                        <td style={S.td}><span style={{ fontSize: "0.78rem", color: "#6b7280" }}>{a.notes?.substring(0, 40) || "—"}</span></td>
                        <td style={S.td}>
                          <button style={S.viewBtn} onClick={() => navigate(`/parcels/${a.parcel_id}`)}>
                            View Parcel
                          </button>
                        </td>
                      </tr>
                    ))}
                    {assignments.length === 0 && (
                      <tr><td colSpan={6} style={{ ...S.td, textAlign: "center", color: "#9ca3af", padding: "2rem" }}>
                        No assignments found.
                      </td></tr>
                    )}
                  </tbody>
                </table>
                <div style={S.pagination}>
                  <button disabled={aPage === 1} onClick={() => setAPage(p => p - 1)} style={S.pageBtn}>← Prev</button>
                  <span style={{ padding: "0 1rem" }}>Page {aPage} · {aTotal} total</span>
                  <button disabled={aPage * 20 >= aTotal} onClick={() => setAPage(p => p + 1)} style={S.pageBtn}>Next →</button>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

const S = {
  page:    { padding: "1.5rem", maxWidth: 1300, margin: "0 auto" },
  header:  { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", flexWrap: "wrap", gap: "0.5rem" },
  heading: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  tabBtns: { display: "flex", gap: "0.4rem" },
  tabBtn:  { padding: "0.4rem 1rem", background: "#f1f5f9", color: "#374151", border: "1px solid #e2e8f0", borderRadius: 6, cursor: "pointer", fontSize: "0.875rem" },
  tabBtnActive: { background: "#1a365d", color: "#fff", borderColor: "#1a365d" },
  filters: { display: "flex", gap: "0.75rem", marginBottom: "0.75rem" },
  select:  { padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.875rem" },
  tableWrapper: { background: "#fff", borderRadius: 8, boxShadow: "0 1px 6px rgba(0,0,0,0.08)", overflow: "auto" },
  table:   { width: "100%", borderCollapse: "collapse" },
  th:      { padding: "0.65rem 0.75rem", background: "#f9fafb", textAlign: "left", fontSize: "0.75rem", color: "#6b7280", fontWeight: 600, borderBottom: "1px solid #e5e7eb" },
  tr:      { borderBottom: "1px solid #f3f4f6" },
  td:      { padding: "0.65rem 0.75rem", fontSize: "0.825rem" },
  badge:   { color: "#fff", padding: "2px 8px", borderRadius: 12, fontSize: "0.75rem" },
  viewBtn: { padding: "3px 9px", background: "#eff6ff", color: "#1d4ed8", border: "1px solid #bfdbfe", borderRadius: 4, cursor: "pointer", fontSize: "0.78rem", fontWeight: 600 },
  approveBtn: { padding: "3px 9px", background: "#dcfce7", color: "#166534", border: "1px solid #86efac", borderRadius: 4, cursor: "pointer", fontSize: "0.78rem", fontWeight: 600 },
  pagination: { display: "flex", justifyContent: "center", alignItems: "center", padding: "0.75rem", fontSize: "0.875rem" },
  pageBtn:    { padding: "0.3rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 4, cursor: "pointer", background: "#fff" },
};
