/**
 * DCEscalationsPage — District Collector Escalated Cases queue.
 *
 * Shows all formally escalated mutations and disputes in the DC's district.
 * Each row links to the standard case detail page (MutationDetailPage /
 * DisputeDetailPage) where the DC can see the full investigation and
 * act via the Collector Actions tab.
 *
 * Route: /dc/escalations
 */
import React, { useEffect, useState, useCallback } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { getCollectorEscalations, ESCALATION_CATEGORIES } from "../api/collector";

const STATUS_COLORS = {
  AWAITING_COLLECTOR_REVIEW:         "#dc2626",
  UNDER_COLLECTOR_REVIEW:            "#d97706",
  CLARIFICATION_REQUIRED:            "#7c3aed",
  RETURNED_FOR_FURTHER_INVESTIGATION:"#0369a1",
  AWAITING_REVENUE_OFFICER_RESPONSE: "#0369a1",
  FURTHER_SURVEY_REQUIRED:           "#0891b2",
  AWAITING_ADDITIONAL_EVIDENCE:      "#b45309",
  AWAITING_COLLECTOR_DECISION:       "#dc2626",
  DECISION_RECORDED:                 "#2d6a4f",
  INSTRUCTED_FOR_COMPLIANCE:         "#0f766e",
  COMPLETED:                         "#2d6a4f",
  REFERRED_TO_COMPETENT_AUTHORITY:   "#6b7280",
};

const PRIORITY_COLORS = { urgent: "#dc2626", high: "#d97706", normal: "#0369a1", low: "#6b7280" };

const ESC_STATUSES = [
  "AWAITING_COLLECTOR_REVIEW", "UNDER_COLLECTOR_REVIEW", "CLARIFICATION_REQUIRED",
  "RETURNED_FOR_FURTHER_INVESTIGATION", "AWAITING_REVENUE_OFFICER_RESPONSE",
  "FURTHER_SURVEY_REQUIRED", "AWAITING_ADDITIONAL_EVIDENCE", "AWAITING_COLLECTOR_DECISION",
  "DECISION_RECORDED", "INSTRUCTED_FOR_COMPLIANCE", "COMPLETED",
  "REFERRED_TO_COMPETENT_AUTHORITY",
];

export default function DCEscalationsPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();

  const [escalations, setEscalations] = useState([]);
  const [total,       setTotal]       = useState(0);
  const [page,        setPage]        = useState(1);
  const [loading,     setLoading]     = useState(false);

  // Filters
  const [appType,   setAppType]   = useState(searchParams.get("app_type") || "");
  const [status,    setStatus]    = useState(searchParams.get("status") || "");
  const [category,  setCategory]  = useState("");
  const [priority,  setPriority]  = useState("");
  const [overdue,   setOverdue]   = useState(searchParams.get("overdue") === "true");
  const [pending,   setPending]   = useState(false);
  const [search,    setSearch]    = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = { page, page_size: 20 };
      if (appType)   params.app_type   = appType;
      if (status)    params.status     = status;
      if (category)  params.category   = category;
      if (priority)  params.priority   = priority;
      if (overdue)   params.overdue    = "true";
      if (pending)   params.pending_action = "true";
      if (search)    params.application_id = search;
      const r = await getCollectorEscalations(params);
      setEscalations(r.data.data.results || []);
      setTotal(r.data.data.total || 0);
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  }, [page, appType, status, category, priority, overdue, pending, search]);

  useEffect(() => { load(); }, [load]);

  const daysAgo = (dt) => {
    if (!dt) return "—";
    const d = Math.floor((Date.now() - new Date(dt)) / 86400000);
    return d === 0 ? "Today" : `${d}d ago`;
  };

  const daysLeft = (dt) => {
    if (!dt) return null;
    const d = Math.ceil((new Date(dt) - Date.now()) / 86400000);
    return d;
  };

  const openCase = (esc) => {
    const path = esc.app_type === "mutation"
      ? `/mutations/${esc.app_id}`
      : `/disputes/${esc.app_id}`;
    navigate(path);
  };

  return (
    <div>
      <Navbar />
      <div style={S.page}>
        {/* Header */}
        <div style={S.headerRow}>
          <div>
            <button style={S.backBtn} onClick={() => navigate("/dc")}>← Dashboard</button>
            <h1 style={S.heading}>🚨 Escalated Cases</h1>
            <p style={S.sub}>Only formally escalated cases appear here. {total} total.</p>
          </div>
        </div>

        {/* Filters */}
        <div style={S.filtersRow}>
          <select style={S.sel} value={appType} onChange={e => { setAppType(e.target.value); setPage(1); }}>
            <option value="">All types</option>
            <option value="mutation">Mutations</option>
            <option value="dispute">Disputes</option>
          </select>
          <select style={S.sel} value={status} onChange={e => { setStatus(e.target.value); setPage(1); }}>
            <option value="">All statuses</option>
            {ESC_STATUSES.map(s => <option key={s} value={s}>{s.replace(/_/g, " ")}</option>)}
          </select>
          <select style={S.sel} value={priority} onChange={e => { setPriority(e.target.value); setPage(1); }}>
            <option value="">All priorities</option>
            {["urgent", "high", "normal", "low"].map(p => <option key={p} value={p}>{p}</option>)}
          </select>
          <select style={S.sel} value={category} onChange={e => { setCategory(e.target.value); setPage(1); }}>
            <option value="">All categories</option>
            {ESCALATION_CATEGORIES.map(c => <option key={c} value={c}>{c.replace(/_/g, " ")}</option>)}
          </select>
          <label style={S.checkLabel}>
            <input type="checkbox" checked={overdue} onChange={e => { setOverdue(e.target.checked); setPage(1); }} />
            Overdue only
          </label>
          <label style={S.checkLabel}>
            <input type="checkbox" checked={pending} onChange={e => { setPending(e.target.checked); setPage(1); }} />
            Pending action
          </label>
          <input style={S.searchInput} placeholder="Search Application ID…" value={search}
            onChange={e => { setSearch(e.target.value); setPage(1); }} />
          <button style={S.clearBtn} onClick={() => { setAppType(""); setStatus(""); setCategory(""); setPriority(""); setOverdue(false); setPending(false); setSearch(""); setPage(1); }}>
            ✕ Clear
          </button>
        </div>

        {loading ? <p style={{ color: "#6b7280" }}>Loading…</p> : (
          <div>
            {escalations.length === 0 ? (
              <div style={S.empty}>
                <div style={{ fontSize: "3rem" }}>✅</div>
                <p style={{ color: "#6b7280", marginTop: "0.5rem" }}>No escalated cases match your filters.</p>
              </div>
            ) : (
              <div>
                {escalations.map(esc => {
                  const dl = daysLeft(esc.deadline_at);
                  const isOverdue = dl !== null && dl < 0;
                  return (
                    <div key={esc.escalation_id || esc._id} style={S.card(isOverdue)}>
                      <div style={S.cardTop}>
                        <div style={{ flex: 1 }}>
                          <div style={{ display: "flex", gap: "0.4rem", alignItems: "center", flexWrap: "wrap", marginBottom: "0.3rem" }}>
                            <span style={S.appTypeBadge(esc.app_type)}>
                              {esc.app_type === "mutation" ? "📋 MUTATION" : "⚖ DISPUTE"}
                            </span>
                            <span style={{ ...S.badge, background: STATUS_COLORS[esc.status] || "#6b7280" }}>
                              {esc.status?.replace(/_/g, " ")}
                            </span>
                            <span style={{ ...S.badge, background: PRIORITY_COLORS[esc.priority] || "#6b7280", fontSize: "0.7rem" }}>
                              {esc.priority?.toUpperCase()}
                            </span>
                            {isOverdue && <span style={{ ...S.badge, background: "#e53e3e" }}>⏰ OVERDUE</span>}
                          </div>
                          <div style={{ fontWeight: 700, fontSize: "1rem", color: "#1a365d" }}>
                            {esc.application_id || esc.escalation_id}
                          </div>
                          <div style={{ fontSize: "0.8rem", color: "#6b7280", marginTop: 2 }}>
                            {esc.village_name && `${esc.village_name} · `}
                            {esc.tehsil_name && `${esc.tehsil_name} · `}
                            {esc.district_name}
                          </div>
                        </div>
                        <div style={{ textAlign: "right", flexShrink: 0 }}>
                          <div style={{ fontSize: "0.75rem", color: "#9ca3af" }}>Escalated {daysAgo(esc.escalated_at)}</div>
                          <div style={{ fontSize: "0.75rem", color: isOverdue ? "#e53e3e" : "#6b7280", marginTop: 2, fontWeight: isOverdue ? 700 : 400 }}>
                            {dl !== null ? (isOverdue ? `${Math.abs(dl)}d overdue` : `${dl}d left`) : ""}
                          </div>
                        </div>
                      </div>

                      <div style={S.reasonBox}>
                        <span style={{ fontWeight: 600, fontSize: "0.8rem", color: "#374151" }}>
                          {esc.category?.replace(/_/g, " ") || "—"}:
                        </span>{" "}
                        <span style={{ fontSize: "0.82rem", color: "#374151" }}>{esc.reason}</span>
                      </div>

                      <div style={S.cardMeta}>
                        <span>Escalated by: <strong>{esc.escalated_by_name || "—"}</strong></span>
                        <span>ID: <code style={{ fontSize: "0.75rem" }}>{esc.escalation_id}</code></span>
                      </div>

                      <div style={{ marginTop: "0.6rem" }}>
                        <button style={S.openBtn} onClick={() => openCase(esc)}>
                          📂 Open Full Case File →
                        </button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {total > 20 && (
              <div style={S.pager}>
                <button style={S.pageBtn} disabled={page <= 1} onClick={() => setPage(p => p - 1)}>← Prev</button>
                <span style={{ fontSize: "0.85rem", color: "#6b7280" }}>Page {page} · {total} total</span>
                <button style={S.pageBtn} disabled={page * 20 >= total} onClick={() => setPage(p => p + 1)}>Next →</button>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

const S = {
  page:       { padding: "1.5rem", maxWidth: 1200, margin: "0 auto" },
  headerRow:  { marginBottom: "1rem" },
  backBtn:    { background: "none", border: "none", color: "#1a365d", cursor: "pointer", fontSize: "0.875rem", display: "block", marginBottom: 2 },
  heading:    { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  sub:        { fontSize: "0.85rem", color: "#6b7280", marginTop: 2 },
  filtersRow: { display: "flex", gap: "0.5rem", flexWrap: "wrap", marginBottom: "1rem", alignItems: "center" },
  sel:        { padding: "0.35rem 0.6rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.82rem" },
  checkLabel: { fontSize: "0.82rem", display: "flex", alignItems: "center", gap: 4, cursor: "pointer" },
  searchInput:{ padding: "0.35rem 0.6rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.82rem", minWidth: 180 },
  clearBtn:   { padding: "0.35rem 0.75rem", background: "#fee2e2", color: "#dc2626", border: "1px solid #fca5a5", borderRadius: 5, cursor: "pointer", fontSize: "0.78rem" },
  card:       (ov) => ({ background: "#fff", borderRadius: 10, padding: "1rem 1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", marginBottom: "0.9rem", borderLeft: `4px solid ${ov ? "#e53e3e" : "#1a365d"}` }),
  cardTop:    { display: "flex", justifyContent: "space-between", gap: "0.75rem", marginBottom: "0.5rem" },
  badge:      { color: "#fff", padding: "2px 7px", borderRadius: 10, fontSize: "0.72rem", fontWeight: 600 },
  appTypeBadge:(t) => ({ background: t === "mutation" ? "#7c3aed" : "#0369a1", color: "#fff", padding: "2px 7px", borderRadius: 10, fontSize: "0.72rem", fontWeight: 700 }),
  reasonBox:  { background: "#f8fafc", borderRadius: 6, padding: "0.5rem 0.75rem", fontSize: "0.825rem", marginBottom: "0.5rem", border: "1px solid #e5e7eb" },
  cardMeta:   { display: "flex", gap: "1.5rem", fontSize: "0.78rem", color: "#6b7280" },
  openBtn:    { padding: "0.45rem 1.1rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontWeight: 600, fontSize: "0.85rem" },
  empty:      { textAlign: "center", padding: "3rem", color: "#6b7280" },
  pager:      { display: "flex", alignItems: "center", gap: "1rem", justifyContent: "center", marginTop: "1rem" },
  pageBtn:    { padding: "0.35rem 0.9rem", background: "#f1f5f9", border: "1px solid #e2e8f0", borderRadius: 5, cursor: "pointer", fontSize: "0.85rem" },
};
