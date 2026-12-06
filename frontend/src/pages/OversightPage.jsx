/**
 * OversightPage — independent audit monitoring dashboard (Admin only).
 *
 * Shows cross-role audit activity, security alerts, and sensitive changes.
 * Read-only: displays data only, no modification capability.
 */
import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { getOversightSummary, getSecurityAlerts, getFullAuditLog } from "../api/analytics";
import { useAuthStore } from "../store/authStore";

const RISK_COLORS = { LOW: "#6b7280", MEDIUM: "#d97706", HIGH: "#e53e3e", CRITICAL: "#7c3aed" };

export default function OversightPage() {
  const navigate    = useNavigate();
  const { user }    = useAuthStore();
  const [summary,   setSummary]   = useState(null);
  const [alerts,    setAlerts]    = useState([]);
  const [auditLog,  setAuditLog]  = useState([]);
  const [auditTotal, setAuditTotal] = useState(0);
  const [filters,   setFilters]   = useState({ role: "", risk: "", days: 7, page: 1, username: "", action: "" });
  const [loading,   setLoading]   = useState(false);

  if (user?.role !== "admin") {
    return <div><Navbar /><div style={S.page}><p style={{ color: "#e53e3e" }}>Access denied. Admin only.</p></div></div>;
  }

  const loadAll = async () => {
    setLoading(true);
    try {
      const [ov, al, alog] = await Promise.all([
        getOversightSummary(),
        getSecurityAlerts(false, 1),
        getFullAuditLog({ role: filters.role || undefined, risk: filters.risk || undefined, action: filters.action || undefined, username: filters.username || undefined, days: filters.days, page: filters.page }),
      ]);
      setSummary(ov.data.data);
      setAlerts(al.data.data.results || []);
      setAuditLog(alog.data.data.results || []);
      setAuditTotal(alog.data.data.total || 0);
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  };

  useEffect(() => { loadAll(); }, [filters]);

  return (
    <div>
      <Navbar />
      <div style={S.page}>
        <div style={S.header}>
          <div>
            <h1 style={S.heading}>🔍 Independent Oversight Dashboard</h1>
            <p style={S.subtitle}>
              Read-only audit monitoring. All activities across all roles are recorded here.
              <span style={S.demoBadge}>DEMO — Simulated oversight authority</span>
            </p>
          </div>
          <button style={S.backBtn} onClick={() => navigate("/dashboard")}>← Dashboard</button>
        </div>

        {/* Summary cards */}
        {summary && (
          <div style={S.grid}>
            {[
              ["Total Audit Entries",     summary.total_audit_entries,          "#374151"],
              ["High Risk (7d)",          summary.high_risk_actions_7d,         "#d97706"],
              ["Critical (7d)",           summary.critical_actions_7d,          "#7c3aed"],
              ["Failed Logins (7d)",      summary.failed_logins_7d,             "#e53e3e"],
              ["Brute Force Alerts (7d)", summary.brute_force_alerts_7d,        "#dc2626"],
              ["Unauth Attempts (7d)",    summary.unauthorized_attempts_7d,     "#e53e3e"],
              ["Open Security Alerts",    summary.open_security_alerts,         "#dc2626"],
              ["Privilege Changes (7d)",  summary.privilege_changes_7d,         "#7c3aed"],
              ["Account Deactivations",   summary.account_deactivations_7d,     "#b45309"],
              ["Bulk Approval Anomalies", summary.bulk_approval_anomalies,      "#dc2626"],
              ["Admin Actions (7d)",      summary.admin_actions_7d,             "#1a365d"],
              ["DC Actions (7d)",         summary.dc_actions_7d,                "#0369a1"],
              ["Officer Actions (7d)",    summary.officer_actions_7d,           "#2d6a4f"],
              ["Surveyor Actions (7d)",   summary.surveyor_actions_7d,          "#059669"],
              ["Mutations Approved (30d)",summary.mutations_approved_30d,       "#2d6a4f"],
              ["Mutations Rejected (30d)",summary.mutations_rejected_30d,       "#e53e3e"],
              ["Ownership Changes (30d)", summary.ownership_changes_30d,        "#7c3aed"],
              ["Overdue Mutations",       summary.overdue_mutations,            "#b45309"],
            ].map(([label, value, color]) => (
              <div key={label} style={{ ...S.statCard, borderLeft: `4px solid ${color}` }}>
                <p style={S.statLabel}>{label}</p>
                <p style={{ ...S.statValue, color }}>{value ?? "—"}</p>
              </div>
            ))}
          </div>
        )}

        {/* Security alerts */}
        {alerts.length > 0 && (
          <div style={S.card}>
            <h2 style={S.cardTitle}>🚨 Open Security Alerts</h2>
            <table style={S.table}>
              <thead>
                <tr>{["Type", "Role", "Path", "IP", "Risk", "Time"].map(h => <th key={h} style={S.th}>{h}</th>)}</tr>
              </thead>
              <tbody>
                {alerts.map((a, i) => (
                  <tr key={i} style={S.tr}>
                    <td style={S.td}>{a.alert_type?.replace(/_/g, " ")}</td>
                    <td style={S.td}>{a.actor_role}</td>
                    <td style={S.td}><code style={{ fontSize: "0.75rem" }}>{a.path}</code></td>
                    <td style={S.td}>{a.ip_address}</td>
                    <td style={S.td}><span style={{ color: RISK_COLORS[a.risk_level], fontWeight: 700 }}>{a.risk_level}</span></td>
                    <td style={S.td}>{a.created_at ? new Date(a.created_at).toLocaleString("en-IN") : "—"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}

        {/* Audit log */}
        <div style={S.card}>
          <div style={S.cardHeader}>
            <h2 style={S.cardTitle}>📋 Audit Log ({auditTotal} entries)</h2>
            <div style={S.filterRow}>
              <input style={S.sel} placeholder="Username…" value={filters.username || ""}
                onChange={e => setFilters({...filters, username: e.target.value, page: 1})} />
              <select style={S.sel} value={filters.role} onChange={e => setFilters({...filters, role: e.target.value, page: 1})}>
                <option value="">All Roles</option>
                {["admin","district_collector","revenue_officer","surveyor","citizen"].map(r => <option key={r} value={r}>{r}</option>)}
              </select>
              <select style={S.sel} value={filters.risk} onChange={e => setFilters({...filters, risk: e.target.value, page: 1})}>
                <option value="">All Risk</option>
                {["LOW","MEDIUM","HIGH","CRITICAL"].map(r => <option key={r} value={r}>{r}</option>)}
              </select>
              <input style={S.sel} placeholder="Action (e.g. LOGIN)" value={filters.action || ""}
                onChange={e => setFilters({...filters, action: e.target.value, page: 1})} />
              <select style={S.sel} value={filters.days} onChange={e => setFilters({...filters, days: Number(e.target.value), page: 1})}>
                {[1,7,14,30,90].map(d => <option key={d} value={d}>Last {d}d</option>)}
              </select>
            </div>
          </div>

          {loading ? <p>Loading…</p> : (
            <table style={S.table}>
              <thead>
                <tr>{["User", "Role", "Action", "Path", "Risk", "Status", "Time"].map(h => <th key={h} style={S.th}>{h}</th>)}</tr>
              </thead>
              <tbody>
                {auditLog.map((a, i) => (
                  <tr key={i} style={{ ...S.tr, background: a.risk_level === "CRITICAL" ? "#fef2f2" : a.risk_level === "HIGH" ? "#fff7ed" : "inherit" }}>
                    <td style={S.td}>{a.actor_username || "anon"}</td>
                    <td style={S.td}>{a.actor_role || "—"}</td>
                    <td style={S.td}><strong>{a.action}</strong></td>
                    <td style={S.td}><code style={{ fontSize: "0.72rem", color: "#6b7280" }}>{a.path?.substring(0, 50)}</code></td>
                    <td style={S.td}><span style={{ color: RISK_COLORS[a.risk_level] || "#6b7280", fontWeight: 600, fontSize: "0.78rem" }}>{a.risk_level}</span></td>
                    <td style={S.td}><span style={{ color: a.status_code >= 400 ? "#e53e3e" : "#2d6a4f", fontWeight: 600 }}>{a.status_code}</span></td>
                    <td style={S.td}>{a.timestamp ? new Date(a.timestamp).toLocaleString("en-IN") : "—"}</td>
                  </tr>
                ))}
                {auditLog.length === 0 && <tr><td colSpan={7} style={{ ...S.td, textAlign: "center", color: "#9ca3af" }}>No entries found</td></tr>}
              </tbody>
            </table>
          )}
          <div style={S.pag}>
            <button disabled={filters.page === 1} onClick={() => setFilters(f => ({...f, page: f.page-1}))} style={S.pageBtn}>← Prev</button>
            <span>Page {filters.page} · {auditTotal} total</span>
            <button disabled={filters.page * 50 >= auditTotal} onClick={() => setFilters(f => ({...f, page: f.page+1}))} style={S.pageBtn}>Next →</button>
          </div>
        </div>

        <div style={S.disclaimer}>
          ⚠ This oversight capability is simulated for demonstration purposes. In a real deployment, oversight authority would be held by an independently appointed departmental or vigilance authority outside the control of any person being monitored.
        </div>
      </div>
    </div>
  );
}

const S = {
  page:    { padding: "1.5rem", maxWidth: 1400, margin: "0 auto" },
  header:  { display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "1.25rem" },
  heading: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  subtitle:{ color: "#6b7280", fontSize: "0.875rem", marginTop: 4 },
  demoBadge: { background: "#fef3c7", color: "#92400e", borderRadius: 12, padding: "2px 10px", fontSize: "0.72rem", fontWeight: 600, marginLeft: 10 },
  backBtn: { padding: "0.4rem 1rem", background: "#f1f5f9", color: "#374151", border: "1px solid #e2e8f0", borderRadius: 6, cursor: "pointer" },
  grid:    { display: "flex", flexWrap: "wrap", gap: "0.75rem", marginBottom: "1.25rem" },
  statCard:{ background: "#fff", borderRadius: 8, padding: "0.9rem 1.1rem", boxShadow: "0 1px 4px rgba(0,0,0,0.07)", minWidth: 150 },
  statLabel: { color: "#6b7280", fontSize: "0.75rem", marginBottom: 4 },
  statValue: { fontSize: "1.6rem", fontWeight: 700 },
  card:    { background: "#fff", borderRadius: 10, padding: "1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", marginBottom: "1rem" },
  cardHeader: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem", flexWrap: "wrap", gap: "0.5rem" },
  cardTitle: { fontWeight: 700, color: "#1a365d", fontSize: "1rem" },
  filterRow: { display: "flex", gap: "0.5rem", flexWrap: "wrap" },
  sel:     { padding: "0.35rem 0.6rem", border: "1px solid #d1d5db", borderRadius: 5, fontSize: "0.82rem" },
  table:   { width: "100%", borderCollapse: "collapse", fontSize: "0.82rem" },
  th:      { padding: "0.5rem 0.75rem", background: "#f9fafb", textAlign: "left", fontSize: "0.75rem", color: "#6b7280", fontWeight: 600, borderBottom: "1px solid #e5e7eb" },
  tr:      { borderBottom: "1px solid #f3f4f6" },
  td:      { padding: "0.5rem 0.75rem" },
  pag:     { display: "flex", justifyContent: "center", alignItems: "center", gap: "1rem", padding: "0.75rem", fontSize: "0.875rem" },
  pageBtn: { padding: "0.3rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 4, cursor: "pointer", background: "#fff" },
  disclaimer: { background: "#fef9c3", border: "1px solid #fde68a", borderRadius: 8, padding: "10px 14px", fontSize: "0.78rem", color: "#713f12", marginTop: "1rem" },
};
