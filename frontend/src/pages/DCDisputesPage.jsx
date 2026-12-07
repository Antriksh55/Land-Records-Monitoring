/**
 * DCDisputesPage — District Collector district-wide dispute monitoring.
 * Route: /dc/disputes
 */
import React, { useEffect, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { listDisputes } from "../api/disputes";

const STATUS_COLORS = {
  open: "#e53e3e", under_investigation: "#d97706", resolved: "#2d6a4f", closed: "#9ca3af",
};

const DISPUTE_TYPES = [
  "ownership_dispute","illegal_land_encroachment","family_property_dispute",
  "boundary_dispute","fraudulent_mutation","possession_dispute",
  "government_land_encroachment","land_record_manipulation",
  "double_registration","right_of_way_dispute",
];

const STATUSES = ["open","under_investigation","resolved","closed"];

export default function DCDisputesPage() {
  const navigate = useNavigate();

  const [disputes,  setDisputes]  = useState([]);
  const [total,     setTotal]     = useState(0);
  const [page,      setPage]      = useState(1);
  const [loading,   setLoading]   = useState(false);

  const [statusF,   setStatusF]   = useState("");
  const [typeF,     setTypeF]     = useState("");
  const [escalated, setEscalated] = useState("");
  const [search,    setSearch]    = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = { page, page_size: 25 };
      if (statusF)   params.status       = statusF;
      if (typeF)     params.dispute_type = typeF;
      if (escalated) params.escalated    = escalated;
      if (search)    params.search       = search;
      const r = await listDisputes(params);
      setDisputes(r.data.data.results || []);
      setTotal(r.data.data.total || 0);
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  }, [page, statusF, typeF, escalated, search]);

  useEffect(() => { load(); }, [load]);

  const daysAgo = (dt) => {
    if (!dt) return "—";
    const d = Math.floor((Date.now() - new Date(dt)) / 86400000);
    return d === 0 ? "Today" : `${d}d ago`;
  };

  return (
    <div>
      <Navbar />
      <div style={S.page}>
        <div style={S.headerRow}>
          <div>
            <button style={S.backBtn} onClick={() => navigate("/dc")}>← Dashboard</button>
            <h1 style={S.heading}>⚖ All Disputes — District Monitoring</h1>
            <p style={S.sub}>{total} dispute applications in your district.</p>
          </div>
        </div>

        {/* Filters */}
        <div style={S.filtersRow}>
          <select style={S.sel} value={statusF} onChange={e => { setStatusF(e.target.value); setPage(1); }}>
            <option value="">All statuses</option>
            {STATUSES.map(s => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
          </select>
          <select style={S.sel} value={typeF} onChange={e => { setTypeF(e.target.value); setPage(1); }}>
            <option value="">All types</option>
            {DISPUTE_TYPES.map(t => <option key={t} value={t}>{t.replace(/_/g, " ")}</option>)}
          </select>
          <select style={S.sel} value={escalated} onChange={e => { setEscalated(e.target.value); setPage(1); }}>
            <option value="">All cases</option>
            <option value="true">Escalated only</option>
            <option value="false">Non-escalated only</option>
          </select>
          <input style={S.searchInput} placeholder="Search Dispute ID…" value={search}
            onChange={e => { setSearch(e.target.value); setPage(1); }} />
          <button style={S.clearBtn} onClick={() => { setStatusF(""); setTypeF(""); setEscalated(""); setSearch(""); setPage(1); }}>
            ✕ Clear
          </button>
        </div>

        {loading ? <p style={{ color: "#6b7280" }}>Loading…</p> : (
          <div style={S.tableWrapper}>
            <table style={S.table}>
              <thead>
                <tr>
                  {["Dispute ID", "Type", "Status", "Filed", "Tracking ID", "Escalated", "Actions"].map(h =>
                    <th key={h} style={S.th}>{h}</th>)}
                </tr>
              </thead>
              <tbody>
                {disputes.map(d => (
                  <tr key={d._id} style={S.tr}>
                    <td style={S.td}><span style={{ fontWeight: 600, color: "#1a365d" }}>{d.dispute_id}</span></td>
                    <td style={S.td}><span style={{ textTransform: "capitalize" }}>{d.dispute_type?.replace(/_/g, " ")}</span></td>
                    <td style={S.td}>
                      <span style={{ ...S.badge, background: STATUS_COLORS[d.status] || "#6b7280" }}>
                        {d.status?.replace(/_/g, " ")}
                      </span>
                      {d.is_overdue && <span style={{ ...S.badge, background: "#e53e3e", marginLeft: 3 }}>⏰</span>}
                    </td>
                    <td style={S.td}>{daysAgo(d.filed_at)}</td>
                    <td style={S.td}><code style={{ fontSize: "0.73rem" }}>{d.tracking_id || "—"}</code></td>
                    <td style={S.td}>
                      {d.escalation_level > 0
                        ? <span style={{ ...S.badge, background: "#dc2626" }}>⬆ L{d.escalation_level}</span>
                        : <span style={{ color: "#9ca3af", fontSize: "0.75rem" }}>—</span>}
                    </td>
                    <td style={S.td}>
                      <button style={S.viewBtn} onClick={() => navigate(`/disputes/${d._id}`)}>Details</button>
                      {d.escalation_level > 0 && (
                        <button style={{ ...S.viewBtn, background: "#fee2e2", color: "#dc2626", borderColor: "#fca5a5", marginLeft: 4 }}
                          onClick={() => navigate("/dc/escalations")}>
                          Escalation
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
                {disputes.length === 0 && (
                  <tr><td colSpan={7} style={{ ...S.td, textAlign: "center", color: "#9ca3af", padding: "2rem" }}>
                    No disputes found.
                  </td></tr>
                )}
              </tbody>
            </table>
            <div style={S.pager}>
              <button style={S.pageBtn} disabled={page <= 1} onClick={() => setPage(p => p - 1)}>← Prev</button>
              <span style={{ padding: "0 1rem", fontSize: "0.85rem", color: "#6b7280" }}>Page {page} · {total} total</span>
              <button style={S.pageBtn} disabled={page * 25 >= total} onClick={() => setPage(p => p + 1)}>Next →</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

const S = {
  page:        { padding: "1.5rem", maxWidth: 1300, margin: "0 auto" },
  headerRow:   { marginBottom: "1rem" },
  backBtn:     { background: "none", border: "none", color: "#1a365d", cursor: "pointer", fontSize: "0.875rem", display: "block", marginBottom: 2 },
  heading:     { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  sub:         { fontSize: "0.85rem", color: "#6b7280", marginTop: 2 },
  filtersRow:  { display: "flex", gap: "0.5rem", flexWrap: "wrap", marginBottom: "0.75rem", alignItems: "center" },
  sel:         { padding: "0.35rem 0.6rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.82rem" },
  searchInput: { padding: "0.35rem 0.6rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.82rem", minWidth: 180 },
  clearBtn:    { padding: "0.35rem 0.75rem", background: "#fee2e2", color: "#dc2626", border: "1px solid #fca5a5", borderRadius: 5, cursor: "pointer", fontSize: "0.78rem" },
  tableWrapper:{ background: "#fff", borderRadius: 8, boxShadow: "0 1px 6px rgba(0,0,0,0.08)", overflow: "auto" },
  table:       { width: "100%", borderCollapse: "collapse", minWidth: 800 },
  th:          { padding: "0.6rem 0.75rem", background: "#f9fafb", textAlign: "left", fontSize: "0.75rem", color: "#6b7280", fontWeight: 600, borderBottom: "1px solid #e5e7eb" },
  tr:          { borderBottom: "1px solid #f3f4f6" },
  td:          { padding: "0.6rem 0.75rem", fontSize: "0.825rem" },
  badge:       { color: "#fff", padding: "2px 7px", borderRadius: 10, fontSize: "0.72rem" },
  viewBtn:     { padding: "3px 8px", background: "#eff6ff", color: "#1d4ed8", border: "1px solid #bfdbfe", borderRadius: 4, cursor: "pointer", fontSize: "0.75rem" },
  pager:       { display: "flex", justifyContent: "center", alignItems: "center", padding: "0.75rem" },
  pageBtn:     { padding: "0.3rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 4, cursor: "pointer", background: "#fff" },
};
