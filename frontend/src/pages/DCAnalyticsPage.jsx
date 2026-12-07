/**
 * DCAnalyticsPage — District-level analytics and reports (Phase 11).
 *
 * All data from GET /api/cases/collector/analytics/
 * Covers mutations, disputes, surveys, escalations, and geographic summaries.
 * All figures from actual backend data — no hardcoded values.
 *
 * Route: /dc/analytics
 */
import React, { useEffect, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { getCollectorAnalytics } from "../api/collector";

const PALETTE = ["#1a365d","#2563eb","#0f766e","#d97706","#7c3aed","#dc2626","#0891b2","#65a30d","#be185d","#475569"];

function BarChart({ title, data, labelKey = "type", valueKey = "count" }) {
  if (!data || data.length === 0) return (
    <div style={C.chartCard}>
      <h4 style={C.chartTitle}>{title}</h4>
      <p style={{ color: "#9ca3af", fontSize: "0.85rem" }}>No data available.</p>
    </div>
  );
  const max = Math.max(1, ...data.map(d => d[valueKey] || 0));
  return (
    <div style={C.chartCard}>
      <h4 style={C.chartTitle}>{title}</h4>
      {data.slice(0, 12).map((d, i) => (
        <div key={i} style={{ marginBottom: "0.5rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.78rem", marginBottom: 2 }}>
            <span style={{ color: "#374151", textTransform: "capitalize" }}>
              {String(d[labelKey] || "—").replace(/_/g, " ")}
            </span>
            <strong>{d[valueKey] ?? 0}</strong>
          </div>
          <div style={{ background: "#f1f5f9", borderRadius: 6, height: 9, overflow: "hidden" }}>
            <div style={{ height: "100%", borderRadius: 6, background: PALETTE[i % PALETTE.length], width: `${((d[valueKey] || 0) / max) * 100}%`, transition: "width 0.3s" }} />
          </div>
        </div>
      ))}
    </div>
  );
}

function StatRow({ items }) {
  return (
    <div style={C.statGrid}>
      {items.map(([label, value, color]) => (
        <div key={label} style={{ ...C.statBox, borderLeft: `3px solid ${color || "#1a365d"}` }}>
          <div style={{ fontSize: "1.5rem", fontWeight: 700, color: color || "#1a365d" }}>{value ?? "—"}</div>
          <div style={{ fontSize: "0.75rem", color: "#6b7280", marginTop: 2 }}>{label}</div>
        </div>
      ))}
    </div>
  );
}

export default function DCAnalyticsPage() {
  const navigate = useNavigate();
  const [data,    setData]    = useState(null);
  const [loading, setLoading] = useState(true);
  const [error,   setError]   = useState("");
  const [days,    setDays]    = useState(90);
  const [tab,     setTab]     = useState("mutations");

  const load = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const r = await getCollectorAnalytics({ days });
      setData(r.data.data);
    } catch (e) {
      setError(e.response?.data?.message || "Failed to load analytics.");
    }
    finally { setLoading(false); }
  }, [days]);

  useEffect(() => { load(); }, [load]);

  const m  = data?.mutations   || {};
  const d  = data?.disputes    || {};
  const sv = data?.surveys     || {};
  const esc= data?.escalations || {};
  const geo= data?.geographic  || [];

  const TABS = [
    { key: "mutations",   label: "📋 Mutations" },
    { key: "disputes",    label: "⚖ Disputes" },
    { key: "surveys",     label: "📐 Surveys" },
    { key: "escalations", label: "🚨 Escalations" },
    { key: "geographic",  label: "🗺 Geographic" },
  ];

  return (
    <div>
      <Navbar />
      <div style={C.page}>
        <div style={C.headerRow}>
          <div>
            <button style={C.backBtn} onClick={() => navigate("/dc")}>← Dashboard</button>
            <h1 style={C.heading}>📊 District Analytics & Reports</h1>
            <p style={C.sub}>All figures calculated from actual district records. Period: last {days} days.</p>
          </div>
          <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
            <select style={C.sel} value={days} onChange={e => setDays(Number(e.target.value))}>
              <option value={30}>Last 30 days</option>
              <option value={60}>Last 60 days</option>
              <option value={90}>Last 90 days</option>
              <option value={180}>Last 6 months</option>
              <option value={365}>Last year</option>
            </select>
            <button style={C.refreshBtn} onClick={load}>↺ Refresh</button>
          </div>
        </div>

        {error && <p style={{ color: "#e53e3e" }}>{error}</p>}
        {loading && <p style={{ color: "#6b7280" }}>Loading analytics…</p>}

        {!loading && data && (
          <>
            {/* Tab bar */}
            <div style={C.tabRow}>
              {TABS.map(t => (
                <button key={t.key}
                  style={{ ...C.tab, ...(tab === t.key ? C.tabActive : {}) }}
                  onClick={() => setTab(t.key)}>
                  {t.label}
                </button>
              ))}
            </div>

            {/* ── Mutations ───────────────────────────────────────────────── */}
            {tab === "mutations" && (
              <div>
                <StatRow items={[
                  ["Total",     m.total,       "#1a365d"],
                  ["Pending",   m.pending,     "#7c3aed"],
                  ["Approved",  m.approved,    "#2d6a4f"],
                  ["Rejected",  m.rejected,    "#e53e3e"],
                  ["Overdue",   m.overdue,     "#dc2626"],
                  ["Escalated", m.escalated,   "#d97706"],
                  ["Avg. Processing", m.avg_processing_days != null ? `${m.avg_processing_days}d` : "—", "#0369a1"],
                ]} />
                <div style={C.chartRow}>
                  <BarChart title="By Mutation Type" data={m.by_type} labelKey="type" valueKey="count" />
                </div>
              </div>
            )}

            {/* ── Disputes ────────────────────────────────────────────────── */}
            {tab === "disputes" && (
              <div>
                <StatRow items={[
                  ["Total",     d.total,     "#1a365d"],
                  ["Open",      d.pending,   "#e53e3e"],
                  ["Resolved",  d.resolved,  "#2d6a4f"],
                  ["Closed",    d.closed,    "#9ca3af"],
                  ["Overdue",   d.overdue,   "#dc2626"],
                  ["Escalated", d.escalated, "#d97706"],
                ]} />
                <div style={C.chartRow}>
                  <BarChart title="By Dispute Type" data={d.by_type} labelKey="type" valueKey="count" />
                </div>
              </div>
            )}

            {/* ── Surveys ─────────────────────────────────────────────────── */}
            {tab === "surveys" && (
              <div>
                <StatRow items={[
                  ["Total",            sv.total,           "#1a365d"],
                  ["Pending",          sv.pending,         "#d97706"],
                  ["Submitted",        sv.submitted,       "#0369a1"],
                  ["Completed",        sv.completed,       "#2d6a4f"],
                  ["Overdue",          sv.overdue,         "#dc2626"],
                  ["Escalated Delays", sv.escalated,       "#7c3aed"],
                  ["Completion Rate",  sv.completion_rate != null ? `${sv.completion_rate}%` : "—", "#0f766e"],
                ]} />
                <div style={{ ...C.noteBox, marginTop: "1rem" }}>
                  ℹ Survey measurements and field reports can only be modified by the assigned Surveyor.
                  The Collector's role is administrative monitoring only.
                </div>
              </div>
            )}

            {/* ── Escalations ─────────────────────────────────────────────── */}
            {tab === "escalations" && (
              <div>
                <StatRow items={[
                  ["Total",          esc.total,          "#1a365d"],
                  ["Mutations",      esc.mutations,      "#7c3aed"],
                  ["Disputes",       esc.disputes,       "#0369a1"],
                  ["Open",           esc.open,           "#d97706"],
                  ["Pending Action", esc.pending_action, "#dc2626"],
                  ["Returned",       esc.returned,       "#0891b2"],
                  ["Completed",      esc.completed,      "#2d6a4f"],
                  ["Overdue",        esc.overdue,        "#e53e3e"],
                ]} />
                <div style={C.chartRow}>
                  <BarChart title="By Escalation Category" data={esc.by_category} labelKey="category" valueKey="count" />
                  <BarChart title="By Revenue Officer" data={esc.by_officer} labelKey="officer" valueKey="count" />
                </div>
              </div>
            )}

            {/* ── Geographic ──────────────────────────────────────────────── */}
            {tab === "geographic" && (
              <div>
                {geo.length === 0 ? (
                  <p style={{ color: "#9ca3af" }}>No geographic data available for this district.</p>
                ) : (
                  <>
                    <p style={{ fontSize: "0.82rem", color: "#6b7280", marginBottom: "0.75rem" }}>
                      Village-level mutation count based on parcel location data. Top {geo.length} villages shown.
                    </p>
                    <div style={C.geoGrid}>
                      {geo.map((item, i) => (
                        <div key={i} style={C.geoCard}>
                          <div style={{ fontWeight: 700, color: "#1a365d", fontSize: "0.875rem" }}>{item.village}</div>
                          <div style={{ fontSize: "1.25rem", fontWeight: 700, color: "#0369a1", marginTop: 4 }}>
                            {item.mutations}
                          </div>
                          <div style={{ fontSize: "0.72rem", color: "#9ca3af" }}>mutations</div>
                        </div>
                      ))}
                    </div>
                    <div style={{ ...C.noteBox, marginTop: "1rem" }}>
                      ⚠ Geographic data is based on parcel–village associations in the existing database.
                      These are administrative summaries, not GIS coordinates.
                    </div>
                  </>
                )}
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

const C = {
  page:       { padding: "1.5rem", maxWidth: 1200, margin: "0 auto" },
  headerRow:  { display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "1rem", flexWrap: "wrap", gap: "0.75rem" },
  backBtn:    { background: "none", border: "none", color: "#1a365d", cursor: "pointer", fontSize: "0.875rem", display: "block", marginBottom: 2 },
  heading:    { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  sub:        { fontSize: "0.82rem", color: "#6b7280", marginTop: 2 },
  sel:        { padding: "0.4rem 0.6rem", borderRadius: 6, border: "1px solid #d1d5db", fontSize: "0.85rem" },
  refreshBtn: { padding: "0.4rem 1rem", background: "#f1f5f9", border: "1px solid #e2e8f0", borderRadius: 6, cursor: "pointer", fontSize: "0.85rem" },
  tabRow:     { display: "flex", borderBottom: "2px solid #e5e7eb", marginBottom: "1.25rem", flexWrap: "wrap" },
  tab:        { padding: "0.5rem 1.1rem", border: "none", background: "none", cursor: "pointer", fontSize: "0.875rem", color: "#6b7280", borderBottom: "2px solid transparent", marginBottom: "-2px" },
  tabActive:  { color: "#1a365d", fontWeight: 700, borderBottomColor: "#1a365d" },
  statGrid:   { display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(150px, 1fr))", gap: "0.75rem", marginBottom: "1.25rem" },
  statBox:    { background: "#fff", borderRadius: 8, padding: "0.9rem 1rem", boxShadow: "0 1px 4px rgba(0,0,0,0.07)" },
  chartRow:   { display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(340px, 1fr))", gap: "1rem" },
  chartCard:  { background: "#fff", borderRadius: 10, padding: "1rem 1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)" },
  chartTitle: { fontWeight: 700, color: "#1a365d", fontSize: "0.9rem", margin: "0 0 0.75rem" },
  noteBox:    { background: "#eff6ff", border: "1px solid #bfdbfe", borderRadius: 7, padding: "0.75rem 1rem", fontSize: "0.82rem", color: "#1e40af" },
  geoGrid:    { display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(130px, 1fr))", gap: "0.6rem" },
  geoCard:    { background: "#fff", borderRadius: 8, padding: "0.75rem", boxShadow: "0 1px 4px rgba(0,0,0,0.07)", textAlign: "center", border: "1px solid #e5e7eb" },
};
