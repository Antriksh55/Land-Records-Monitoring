/**
 * DCDashboardPage — District Collector overview dashboard.
 *
 * Shows:
 *  1. District-wide stats (escalations, mutations, disputes, surveys)
 *  2. Quick links to Escalated Cases / All Mutations / All Disputes / Surveys
 *  3. Recent unread notifications
 *
 * Route: /dc  (accessible only to district_collector and admin)
 */
import React, { useEffect, useState, useCallback } from "react";
import { useNavigate, Link } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { getCollectorSummary } from "../api/collector";
import { getNotifications } from "../api/analytics";
import { useAuthStore } from "../store/authStore";

const ESC_STATUS_COLORS = {
  AWAITING_COLLECTOR_REVIEW:        "#dc2626",
  UNDER_COLLECTOR_REVIEW:           "#d97706",
  CLARIFICATION_REQUIRED:           "#7c3aed",
  RETURNED_FOR_FURTHER_INVESTIGATION:"#0369a1",
  AWAITING_REVENUE_OFFICER_RESPONSE:"#0369a1",
  FURTHER_SURVEY_REQUIRED:          "#0891b2",
  AWAITING_ADDITIONAL_EVIDENCE:     "#b45309",
  AWAITING_COLLECTOR_DECISION:      "#dc2626",
  DECISION_RECORDED:                "#2d6a4f",
  INSTRUCTED_FOR_COMPLIANCE:        "#0f766e",
  COMPLETED:                        "#2d6a4f",
  REFERRED_TO_COMPETENT_AUTHORITY:  "#6b7280",
};

function StatCard({ title, value, color = "#1a365d", to, urgent }) {
  const navigate = useNavigate();
  return (
    <div
      style={{
        background: "#fff", borderRadius: 10, padding: "1rem 1.25rem",
        boxShadow: "0 1px 6px rgba(0,0,0,0.08)",
        borderLeft: `4px solid ${urgent ? "#dc2626" : color}`,
        cursor: to ? "pointer" : "default",
        transition: "box-shadow 0.15s",
      }}
      onClick={to ? () => navigate(to) : undefined}
    >
      <div style={{ fontSize: "1.75rem", fontWeight: 700, color: urgent ? "#dc2626" : color }}>
        {value ?? "—"}
      </div>
      <div style={{ fontSize: "0.78rem", color: "#6b7280", marginTop: 2, fontWeight: 500 }}>
        {title}
      </div>
      {to && <div style={{ fontSize: "0.7rem", color: "#9ca3af", marginTop: 4 }}>Click to view →</div>}
    </div>
  );
}

export default function DCDashboardPage() {
  const navigate = useNavigate();
  const { user } = useAuthStore();

  const [summary, setSummary] = useState(null);
  const [notifs,  setNotifs]  = useState([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [sumRes, notifRes] = await Promise.all([
        getCollectorSummary(),
        getNotifications(true),
      ]);
      setSummary(sumRes.data.data);
      setNotifs(notifRes.data.data || []);
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { load(); }, [load]);

  const s = summary || {};

  return (
    <div>
      <Navbar />
      <div style={S.page}>
        {/* ── Header ───────────────────────────────────────────────────── */}
        <div style={S.headerRow}>
          <div>
            <h1 style={S.heading}>🏛 District Collector Dashboard</h1>
            <p style={S.sub}>
              {user?.full_name || user?.email} · District-wide supervisory overview
            </p>
          </div>
          <button style={S.refreshBtn} onClick={load}>↺ Refresh</button>
        </div>

        {/* ── Unread notification banner ────────────────────────────────── */}
        {notifs.length > 0 && (
          <div style={S.notifBanner}>
            🔔 You have {notifs.length} unread notification{notifs.length !== 1 ? "s" : ""}
            <button style={S.notifBtn} onClick={() => navigate("/notifications")}>View All →</button>
          </div>
        )}

        {loading && <p style={{ color: "#6b7280" }}>Loading…</p>}

        {!loading && summary && (
          <>
            {/* ── Escalation queue ─────────────────────────────────────── */}
            <h2 style={S.sectionTitle}>⚠ Escalated Cases Queue</h2>
            <div style={S.grid4}>
              <StatCard title="Awaiting Your Review"   value={s.escalations_awaiting_review}
                color="#dc2626" urgent={s.escalations_awaiting_review > 0} to="/dc/escalations?status=AWAITING_COLLECTOR_REVIEW" />
              <StatCard title="Under Review"           value={s.escalations_under_review}
                color="#d97706" to="/dc/escalations?status=UNDER_COLLECTOR_REVIEW" />
              <StatCard title="Returned to Officer"    value={s.escalations_returned}
                color="#0369a1" to="/dc/escalations?status=RETURNED_FOR_FURTHER_INVESTIGATION" />
              <StatCard title="Survey Required"        value={s.escalations_survey_required}
                color="#0891b2" to="/dc/escalations?status=FURTHER_SURVEY_REQUIRED" />
              <StatCard title="Awaiting Decision"      value={s.escalations_awaiting_decision}
                color="#dc2626" urgent={s.escalations_awaiting_decision > 0} to="/dc/pending" />
              <StatCard title="Decisions Recorded"     value={s.escalations_decided}
                color="#2d6a4f" to="/dc/escalations" />
              <StatCard title="Overdue Escalations"    value={s.escalations_overdue}
                color="#e53e3e" urgent={s.escalations_overdue > 0} to="/dc/pending?overdue=true" />
              <StatCard title="Total Escalations"      value={s.escalations_total}
                color="#374151" to="/dc/escalations" />
            </div>

            {/* ── Mutations monitoring ──────────────────────────────────── */}
            <h2 style={S.sectionTitle}>📋 Mutations — District Monitoring</h2>
            <div style={S.grid4}>
              <StatCard title="Total Mutations"        value={s.mutations_total}        color="#1a365d" to="/dc/mutations" />
              <StatCard title="Pending / Under Review" value={s.mutations_pending}       color="#7c3aed" to="/dc/mutations" />
              <StatCard title="Approved"               value={s.mutations_approved}      color="#2d6a4f" to="/dc/mutations" />
              <StatCard title="Overdue Mutations"      value={s.mutations_overdue}
                color="#e53e3e" urgent={s.mutations_overdue > 0} to="/dc/mutations?escalated=false" />
            </div>

            {/* ── Disputes monitoring ───────────────────────────────────── */}
            <h2 style={S.sectionTitle}>⚖ Disputes — District Monitoring</h2>
            <div style={S.grid4}>
              <StatCard title="Total Disputes"         value={s.disputes_total}          color="#1a365d" to="/dc/disputes" />
              <StatCard title="Open / Investigating"   value={s.disputes_open}           color="#e53e3e" to="/dc/disputes" />
              <StatCard title="Resolved"               value={s.disputes_resolved}       color="#2d6a4f" to="/dc/disputes" />
              <StatCard title="Overdue Disputes"       value={s.disputes_overdue}
                color="#e53e3e" urgent={s.disputes_overdue > 0} to="/dc/disputes" />
            </div>

            {/* ── Surveys monitoring ───────────────────────────────────── */}
            <h2 style={S.sectionTitle}>📐 Surveys — District Monitoring</h2>
            <div style={S.grid4}>
              <StatCard title="Total Assignments"      value={s.surveys_total}           color="#1a365d" to="/surveys" />
              <StatCard title="Pending Field Visits"   value={s.surveys_pending}         color="#d97706" to="/surveys" />
              <StatCard title="Completed"              value={s.surveys_completed}       color="#2d6a4f" to="/surveys" />
              <StatCard title="Overdue Surveys"        value={s.surveys_overdue}
                color="#e53e3e" urgent={s.surveys_overdue > 0} to="/surveys" />
            </div>

            {/* ── Quick actions ─────────────────────────────────────────── */}
            <div style={S.card}>
              <h3 style={S.cardTitle}>Quick Actions</h3>
              <div style={S.actionRow}>
                <QBtn label="🚨 Escalated Cases" to="/dc/escalations" color="#dc2626" />
                <QBtn label="⏳ Pending Actions" to="/dc/pending"    color="#b45309" />
                <QBtn label="📋 All Mutations"   to="/dc/mutations"   color="#7c3aed" />
                <QBtn label="⚖ All Disputes"    to="/dc/disputes"    color="#0369a1" />
                <QBtn label="📐 All Surveys"     to="/surveys"        color="#0f766e" />
                <QBtn label="👥 Officers"        to="/dc/officers"    color="#374151" />
                <QBtn label="📊 Analytics"       to="/dc/analytics"   color="#2563eb" />
                <QBtn label="🔔 Notifications"  to="/notifications"  color="#9ca3af" />
              </div>
            </div>
          </>
        )}
      </div>
    </div>
  );
}

function QBtn({ label, to, color = "#1a365d" }) {
  return (
    <Link to={to} style={{ ...S.qBtn, background: color }}>
      {label}
    </Link>
  );
}

const S = {
  page:       { padding: "1.5rem", maxWidth: 1300, margin: "0 auto" },
  headerRow:  { display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "1rem", flexWrap: "wrap", gap: "0.75rem" },
  heading:    { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  sub:        { fontSize: "0.85rem", color: "#6b7280", marginTop: 2 },
  refreshBtn: { padding: "0.4rem 1rem", background: "#f1f5f9", border: "1px solid #e2e8f0", borderRadius: 6, cursor: "pointer", fontSize: "0.85rem" },
  notifBanner:{ background: "#fef3c7", border: "1px solid #fcd34d", color: "#92400e", borderRadius: 7, padding: "8px 14px", marginBottom: "1rem", display: "flex", alignItems: "center", gap: "0.5rem" },
  notifBtn:   { marginLeft: "auto", padding: "3px 10px", background: "#d97706", color: "#fff", border: "none", borderRadius: 4, cursor: "pointer", fontSize: "0.78rem" },
  sectionTitle:{ fontSize: "1rem", fontWeight: 700, color: "#374151", margin: "1.25rem 0 0.6rem" },
  grid4:      { display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(220px, 1fr))", gap: "0.75rem", marginBottom: "0.5rem" },
  card:       { background: "#fff", borderRadius: 10, padding: "1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", marginTop: "1rem" },
  cardTitle:  { fontWeight: 700, color: "#1a365d", fontSize: "0.95rem", margin: "0 0 0.75rem" },
  actionRow:  { display: "flex", gap: "0.6rem", flexWrap: "wrap" },
  qBtn:       { padding: "0.55rem 1.1rem", color: "#fff", borderRadius: 7, cursor: "pointer", fontWeight: 600, fontSize: "0.875rem", textDecoration: "none", display: "inline-block" },
};
