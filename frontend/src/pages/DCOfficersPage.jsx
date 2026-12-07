/**
 * DCOfficersPage — District-level Officer & Surveyor monitoring (Phase 10).
 *
 * Fetches data from GET /api/cases/collector/officers/
 * Displays Revenue Officer workload and Surveyor performance
 * from actual backend records. No invented scores.
 *
 * Route: /dc/officers
 */
import React, { useEffect, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { getCollectorOfficers } from "../api/collector";

export default function DCOfficersPage() {
  const navigate = useNavigate();
  const [data,    setData]    = useState(null);
  const [loading, setLoading] = useState(true);
  const [tab,     setTab]     = useState("officers"); // officers | surveyors

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const r = await getCollectorOfficers();
      setData(r.data.data);
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const officers  = data?.revenue_officers || [];
  const surveyors = data?.surveyors        || [];

  return (
    <div>
      <Navbar />
      <div style={S.page}>
        <div style={S.headerRow}>
          <div>
            <button style={S.backBtn} onClick={() => navigate("/dc")}>← Dashboard</button>
            <h1 style={S.heading}>👥 Officer & Surveyor Monitoring</h1>
            <p style={S.sub}>District-wide workload overview. For administrative supervision only — not performance ratings.</p>
          </div>
          <button style={S.refreshBtn} onClick={load}>↺ Refresh</button>
        </div>

        {/* Tabs */}
        <div style={S.tabRow}>
          <button style={{ ...S.tab, ...(tab === "officers"  ? S.tabActive : {}) }} onClick={() => setTab("officers")}>
            Revenue Officers ({officers.length})
          </button>
          <button style={{ ...S.tab, ...(tab === "surveyors" ? S.tabActive : {}) }} onClick={() => setTab("surveyors")}>
            Surveyors ({surveyors.length})
          </button>
        </div>

        {loading && <p style={{ color: "#6b7280" }}>Loading…</p>}

        {/* Revenue Officers */}
        {!loading && tab === "officers" && (
          <>
            {officers.length === 0
              ? <p style={{ color: "#9ca3af" }}>No Revenue Officers found in this district.</p>
              : (
                <div style={S.tableWrapper}>
                  <table style={S.table}>
                    <thead>
                      <tr>
                        {["Officer", "Email", "Mutations Open", "Disputes Open", "Escalated by Officer", "Returned Cases"].map(h =>
                          <th key={h} style={S.th}>{h}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {officers.map(o => (
                        <tr key={o.user_id} style={S.tr}>
                          <td style={S.td}>
                            <div style={{ fontWeight: 600 }}>{o.name || "—"}</div>
                          </td>
                          <td style={S.td}><span style={{ fontSize: "0.78rem", color: "#6b7280" }}>{o.email}</span></td>
                          <td style={S.td}>
                            <span style={numBadge(o.mutations_open, 5)}>{o.mutations_open ?? "—"}</span>
                          </td>
                          <td style={S.td}>
                            <span style={numBadge(o.disputes_open, 3)}>{o.disputes_open ?? "—"}</span>
                          </td>
                          <td style={S.td}>{o.escalated_by_me ?? "—"}</td>
                          <td style={S.td}>{o.returned_cases ?? "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )
            }

            <div style={S.noteBox}>
              ℹ These counts reflect current open workload only. They support administrative oversight
              and do not constitute a formal performance assessment. Outstanding Collector instructions
              are visible on the escalated case detail pages.
            </div>
          </>
        )}

        {/* Surveyors */}
        {!loading && tab === "surveyors" && (
          <>
            {surveyors.length === 0
              ? <p style={{ color: "#9ca3af" }}>No Surveyors found in this district.</p>
              : (
                <div style={S.tableWrapper}>
                  <table style={S.table}>
                    <thead>
                      <tr>
                        {["Surveyor", "Email", "Active Assignments", "Overdue", "Completed"].map(h =>
                          <th key={h} style={S.th}>{h}</th>)}
                      </tr>
                    </thead>
                    <tbody>
                      {surveyors.map(sv => (
                        <tr key={sv.user_id} style={S.tr}>
                          <td style={S.td}><div style={{ fontWeight: 600 }}>{sv.name || "—"}</div></td>
                          <td style={S.td}><span style={{ fontSize: "0.78rem", color: "#6b7280" }}>{sv.email}</span></td>
                          <td style={S.td}>
                            <span style={numBadge(sv.assignments_active, 3)}>{sv.assignments_active ?? "—"}</span>
                          </td>
                          <td style={S.td}>
                            <span style={numBadge(sv.assignments_overdue, 1, true)}>{sv.assignments_overdue ?? "—"}</span>
                          </td>
                          <td style={S.td}>{sv.assignments_completed ?? "—"}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )
            }

            <div style={S.noteBox}>
              ℹ Surveyor figures reflect current assignment status from actual records.
              Overdue assignments are highlighted for administrative follow-up only.
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function numBadge(value, threshold, redAlways = false) {
  const high = redAlways ? value > 0 : value >= threshold;
  return {
    display: "inline-block",
    padding: "2px 8px",
    borderRadius: 10,
    fontSize: "0.78rem",
    fontWeight: 600,
    background: high ? "#fee2e2" : "#f1f5f9",
    color:      high ? "#dc2626" : "#374151",
  };
}

const S = {
  page:       { padding: "1.5rem", maxWidth: 1200, margin: "0 auto" },
  headerRow:  { display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "1rem", flexWrap: "wrap", gap: "0.5rem" },
  backBtn:    { background: "none", border: "none", color: "#1a365d", cursor: "pointer", fontSize: "0.875rem", display: "block", marginBottom: 2 },
  heading:    { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  sub:        { fontSize: "0.82rem", color: "#6b7280", marginTop: 2 },
  refreshBtn: { padding: "0.4rem 1rem", background: "#f1f5f9", border: "1px solid #e2e8f0", borderRadius: 6, cursor: "pointer", fontSize: "0.85rem" },
  tabRow:     { display: "flex", borderBottom: "2px solid #e5e7eb", marginBottom: "1rem" },
  tab:        { padding: "0.5rem 1.25rem", border: "none", background: "none", cursor: "pointer", fontSize: "0.875rem", color: "#6b7280", borderBottom: "2px solid transparent", marginBottom: "-2px" },
  tabActive:  { color: "#1a365d", fontWeight: 700, borderBottomColor: "#1a365d" },
  tableWrapper:{ background: "#fff", borderRadius: 10, boxShadow: "0 1px 6px rgba(0,0,0,0.08)", overflow: "auto" },
  table:      { width: "100%", borderCollapse: "collapse", minWidth: 700 },
  th:         { padding: "0.6rem 0.75rem", background: "#f9fafb", textAlign: "left", fontSize: "0.75rem", color: "#6b7280", fontWeight: 600, borderBottom: "1px solid #e5e7eb" },
  tr:         { borderBottom: "1px solid #f3f4f6" },
  td:         { padding: "0.65rem 0.75rem", fontSize: "0.825rem" },
  noteBox:    { background: "#eff6ff", border: "1px solid #bfdbfe", borderRadius: 7, padding: "0.75rem 1rem", fontSize: "0.82rem", color: "#1e40af", marginTop: "1rem" },
};
