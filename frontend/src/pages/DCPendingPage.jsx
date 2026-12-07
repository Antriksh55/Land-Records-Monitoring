/**
 * DCPendingPage — Pending Collector Actions (Phase 9).
 *
 * Shows all escalated cases that require the Collector's attention.
 * Data comes from the `escalations` collection via the existing
 * GET /api/cases/collector/escalations/?pending_action=true endpoint
 * (uses the pending_action filter that maps to statuses requiring DC input).
 *
 * Route: /dc/pending
 */
import React, { useEffect, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { getCollectorEscalations } from "../api/collector";

const PRIORITY_COLOR = { urgent: "#dc2626", high: "#d97706", normal: "#0369a1", low: "#6b7280" };

const ACTION_LABEL = {
  AWAITING_COLLECTOR_REVIEW:         "Review and record observations",
  UNDER_COLLECTOR_REVIEW:            "Continue review / take action",
  CLARIFICATION_REQUIRED:            "Awaiting officer clarification",
  RETURNED_FOR_FURTHER_INVESTIGATION:"Monitor officer response",
  AWAITING_REVENUE_OFFICER_RESPONSE: "Awaiting officer response",
  FURTHER_SURVEY_REQUIRED:           "Awaiting survey report",
  AWAITING_ADDITIONAL_EVIDENCE:      "Awaiting additional evidence",
  AWAITING_COLLECTOR_DECISION:       "Record final decision",
  INSTRUCTED_FOR_COMPLIANCE:         "Verify compliance",
};

const PENDING_STATUSES = [
  "AWAITING_COLLECTOR_REVIEW",
  "UNDER_COLLECTOR_REVIEW",
  "AWAITING_COLLECTOR_DECISION",
  "CLARIFICATION_REQUIRED",
  "FURTHER_SURVEY_REQUIRED",
  "AWAITING_REVENUE_OFFICER_RESPONSE",
  "AWAITING_ADDITIONAL_EVIDENCE",
  "RETURNED_FOR_FURTHER_INVESTIGATION",
  "INSTRUCTED_FOR_COMPLIANCE",
];

export default function DCPendingPage() {
  const navigate = useNavigate();
  const [items,   setItems]   = useState([]);
  const [total,   setTotal]   = useState(0);
  const [page,    setPage]    = useState(1);
  const [loading, setLoading] = useState(false);
  const [priority, setPriority] = useState("");
  const [status,   setStatus]   = useState("");
  const [appType,  setAppType]  = useState("");
  const [overdue,  setOverdue]  = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = { page, page_size: 20, pending_action: "true" };
      if (priority) params.priority = priority;
      if (status)   params.status   = status;
      if (appType)  params.app_type = appType;
      if (overdue)  params.overdue  = "true";
      const r = await getCollectorEscalations(params);
      setItems(r.data.data.results || []);
      setTotal(r.data.data.total || 0);
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  }, [page, priority, status, appType, overdue]);

  useEffect(() => { load(); }, [load]);

  const daysAgo = (dt) => {
    if (!dt) return "—";
    const d = Math.floor((Date.now() - new Date(dt)) / 86400000);
    return d === 0 ? "Today" : `${d}d ago`;
  };

  const daysLeft = (dt) => {
    if (!dt) return null;
    return Math.ceil((new Date(dt) - Date.now()) / 86400000);
  };

  const openCase = (item) => {
    const path = item.app_type === "mutation"
      ? `/mutations/${item.app_id}`
      : `/disputes/${item.app_id}`;
    navigate(path);
  };

  return (
    <div>
      <Navbar />
      <div style={S.page}>
        <div style={S.headerRow}>
          <div>
            <button style={S.backBtn} onClick={() => navigate("/dc")}>← Dashboard</button>
            <h1 style={S.heading}>⏳ Pending Collector Actions</h1>
            <p style={S.sub}>{total} escalated case{total !== 1 ? "s" : ""} require your attention.</p>
          </div>
          <button style={S.refreshBtn} onClick={load}>↺ Refresh</button>
        </div>

        {/* Filters */}
        <div style={S.filters}>
          <select style={S.sel} value={priority} onChange={e => { setPriority(e.target.value); setPage(1); }}>
            <option value="">All priorities</option>
            {["urgent","high","normal","low"].map(p => <option key={p} value={p}>{p}</option>)}
          </select>
          <select style={S.sel} value={status} onChange={e => { setStatus(e.target.value); setPage(1); }}>
            <option value="">All statuses</option>
            {PENDING_STATUSES.map(s => <option key={s} value={s}>{s.replace(/_/g," ")}</option>)}
          </select>
          <select style={S.sel} value={appType} onChange={e => { setAppType(e.target.value); setPage(1); }}>
            <option value="">Mutations + Disputes</option>
            <option value="mutation">Mutations only</option>
            <option value="dispute">Disputes only</option>
          </select>
          <label style={S.checkLabel}>
            <input type="checkbox" checked={overdue} onChange={e => { setOverdue(e.target.checked); setPage(1); }} />
            Overdue only
          </label>
          <button style={S.clearBtn} onClick={() => { setPriority(""); setStatus(""); setAppType(""); setOverdue(false); setPage(1); }}>
            ✕ Clear
          </button>
        </div>

        {loading && <p style={{ color: "#6b7280" }}>Loading…</p>}

        {!loading && items.length === 0 && (
          <div style={S.empty}>
            <div style={{ fontSize: "3rem" }}>✅</div>
            <p style={{ color: "#6b7280", marginTop: "0.5rem" }}>No pending actions. All caught up!</p>
          </div>
        )}

        {!loading && items.map(item => {
          const dl   = daysLeft(item.deadline_at);
          const late = dl !== null && dl < 0;
          const pColor = PRIORITY_COLOR[item.priority] || "#6b7280";
          return (
            <div key={item.escalation_id || item._id} style={S.card(late)}>
              <div style={S.cardTop}>
                {/* Left: identifiers */}
                <div style={{ flex: 1 }}>
                  <div style={{ display: "flex", gap: "0.4rem", flexWrap: "wrap", marginBottom: "0.3rem" }}>
                    <span style={{ ...S.badge, background: item.app_type === "mutation" ? "#7c3aed" : "#0369a1" }}>
                      {item.app_type === "mutation" ? "📋 MUTATION" : "⚖ DISPUTE"}
                    </span>
                    <span style={{ ...S.badge, background: pColor }}>
                      {item.priority?.toUpperCase()}
                    </span>
                    {late && <span style={{ ...S.badge, background: "#e53e3e" }}>⏰ OVERDUE</span>}
                  </div>
                  <div style={{ fontWeight: 700, fontSize: "1rem", color: "#1a365d" }}>
                    {item.application_id}
                  </div>
                  <div style={{ fontSize: "0.78rem", color: "#6b7280", marginTop: 2 }}>
                    {item.category?.replace(/_/g, " ")}
                    {item.village_name ? ` · ${item.village_name}` : ""}
                    {item.district_name ? `, ${item.district_name}` : ""}
                  </div>
                </div>

                {/* Right: dates */}
                <div style={{ textAlign: "right", fontSize: "0.75rem", color: "#9ca3af" }}>
                  <div>Received {daysAgo(item.escalated_at)}</div>
                  <div style={{ marginTop: 2, fontWeight: late ? 700 : 400, color: late ? "#e53e3e" : "#6b7280" }}>
                    {dl !== null ? (late ? `${Math.abs(dl)}d overdue` : `${dl}d left`) : "No deadline"}
                  </div>
                </div>
              </div>

              {/* Reason */}
              <div style={S.reasonBox}>{item.reason}</div>

              {/* Next action */}
              <div style={S.actionRow}>
                <div style={{ fontSize: "0.78rem" }}>
                  <span style={{ color: "#6b7280" }}>Next required: </span>
                  <strong style={{ color: "#1a365d" }}>
                    {ACTION_LABEL[item.status] || item.status?.replace(/_/g, " ")}
                  </strong>
                </div>
                <button style={S.openBtn} onClick={() => openCase(item)}>
                  Open Case →
                </button>
              </div>
            </div>
          );
        })}

        {total > 20 && (
          <div style={S.pager}>
            <button style={S.pageBtn} disabled={page <= 1} onClick={() => setPage(p => p - 1)}>← Prev</button>
            <span style={{ fontSize: "0.85rem", color: "#6b7280" }}>Page {page} · {total} total</span>
            <button style={S.pageBtn} disabled={page * 20 >= total} onClick={() => setPage(p => p + 1)}>Next →</button>
          </div>
        )}
      </div>
    </div>
  );
}

const S = {
  page:       { padding: "1.5rem", maxWidth: 1100, margin: "0 auto" },
  headerRow:  { display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "1rem", flexWrap: "wrap", gap: "0.5rem" },
  backBtn:    { background: "none", border: "none", color: "#1a365d", cursor: "pointer", fontSize: "0.875rem", display: "block", marginBottom: 2 },
  heading:    { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  sub:        { fontSize: "0.85rem", color: "#6b7280", marginTop: 2 },
  refreshBtn: { padding: "0.4rem 1rem", background: "#f1f5f9", border: "1px solid #e2e8f0", borderRadius: 6, cursor: "pointer", fontSize: "0.85rem" },
  filters:    { display: "flex", gap: "0.5rem", flexWrap: "wrap", marginBottom: "1rem", alignItems: "center" },
  sel:        { padding: "0.35rem 0.6rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.82rem" },
  checkLabel: { fontSize: "0.82rem", display: "flex", alignItems: "center", gap: 4, cursor: "pointer" },
  clearBtn:   { padding: "0.35rem 0.75rem", background: "#fee2e2", color: "#dc2626", border: "1px solid #fca5a5", borderRadius: 5, cursor: "pointer", fontSize: "0.78rem" },
  card:       (late) => ({ background: "#fff", borderRadius: 10, padding: "1rem 1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", marginBottom: "0.9rem", borderLeft: `4px solid ${late ? "#e53e3e" : "#1a365d"}` }),
  cardTop:    { display: "flex", justifyContent: "space-between", gap: "0.75rem", marginBottom: "0.5rem" },
  badge:      { color: "#fff", padding: "2px 7px", borderRadius: 10, fontSize: "0.72rem", fontWeight: 600 },
  reasonBox:  { background: "#f8fafc", borderRadius: 6, padding: "0.5rem 0.75rem", fontSize: "0.825rem", marginBottom: "0.5rem", border: "1px solid #e5e7eb", color: "#374151" },
  actionRow:  { display: "flex", justifyContent: "space-between", alignItems: "center" },
  openBtn:    { padding: "0.4rem 1rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontWeight: 600, fontSize: "0.82rem" },
  empty:      { textAlign: "center", padding: "3rem", color: "#6b7280" },
  pager:      { display: "flex", alignItems: "center", gap: "1rem", justifyContent: "center", marginTop: "1rem" },
  pageBtn:    { padding: "0.35rem 0.9rem", background: "#f1f5f9", border: "1px solid #e2e8f0", borderRadius: 5, cursor: "pointer", fontSize: "0.85rem" },
};
