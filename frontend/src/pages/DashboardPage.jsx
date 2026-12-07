/**
 * DashboardPage — role-specific dashboard.
 *
 * Admin              → full platform stats + oversight + security alerts
 * District Collector → district-scoped stats
 * Revenue Officer    → assigned cases + document queue
 * Surveyor           → own assignments
 * Citizen            → own parcels, mutations, documents
 */
import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import StatCard from "../components/Dashboard/StatCard";
import {
  getDashboardSummary,
  getNotifications,
  getParcelStatusDist,
  getParcelsByLandUse,
} from "../api/analytics";
import { useAuthStore } from "../store/authStore";

export default function DashboardPage() {
  const navigate    = useNavigate();
  const { user }    = useAuthStore();
  const role        = user?.role || "citizen";

  const [summary, setSummary] = useState(null);
  const [oversight, setOversight] = useState(null);
  const [statusDist, setStatusDist] = useState([]);
  const [landUseDist, setLandUseDist] = useState([]);
  const [notifs, setNotifs] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchAll = async () => {
      setLoading(true);
      try {
        const [sumRes, notifRes] = await Promise.all([
          getDashboardSummary(),
          getNotifications(true),
        ]);
        setSummary(sumRes.data.data);
        setNotifs(notifRes.data.data || []);

        if (["admin", "district_collector", "revenue_officer"].includes(role)) {
          const [sd, lu] = await Promise.all([
            getParcelStatusDist(),
            getParcelsByLandUse(),
          ]);
          setStatusDist(sd.data.data || []);
          setLandUseDist(lu.data.data || []);
        }

        if (role === "admin") {
          const { getOversightSummary } = await import("../api/analytics");
          const ov = await getOversightSummary();
          setOversight(ov.data.data);
        }
      } catch (e) {
        console.error("Dashboard load error:", e);
      } finally {
        setLoading(false);
      }
    };
    fetchAll();
  }, [role]);

  if (loading) return <div><Navbar /><div style={S.page}><p style={{ color: "#6b7280" }}>Loading dashboard…</p></div></div>;

  return (
    <div>
      <Navbar />
      <div style={S.page}>

        {/* ── Unread notifications banner ───────────────────────────── */}
        {notifs.length > 0 && (
          <div style={S.notifBanner}>
            <span>🔔 You have {notifs.length} unread notification{notifs.length !== 1 ? "s" : ""}</span>
            <button style={S.notifBtn} onClick={() => navigate("/notifications")}>View All →</button>
          </div>
        )}

        {/* ── Admin / District Collector / Revenue Officer ──────────── */}
        {["admin", "district_collector", "revenue_officer"].includes(role) && summary && (
          <>
            <div style={S.sectionHead}>
              <h1 style={S.heading}>
                {role === "admin" ? "🛡 System Dashboard" :
                 role === "district_collector" ? "🏛 District Dashboard" :
                 "📋 Officer Dashboard"}
              </h1>
            </div>

            <div style={S.grid}>
              <StatCard title="Total Parcels"      value={summary.total_parcels}               color="#1a365d" />
              <StatCard title="Active Parcels"     value={summary.active_parcels}              color="#2d6a4f" />
              <StatCard title="Disputed"           value={summary.disputed_parcels}            color="#e53e3e" />
              <StatCard title="Under Mutation"     value={summary.under_mutation}              color="#d97706" />
              <StatCard title="Pending Mutations"  value={summary.total_mutations_pending}     color="#7c3aed" />
              <StatCard title="Open Disputes"      value={summary.total_disputes_open}         color="#dc2626" />
              <StatCard title="Surveys to Review"  value={summary.total_surveys_pending_review}color="#0369a1" />
              <StatCard title="Docs Pending"       value={summary.total_documents_pending}     color="#b45309" />
              {role === "admin" && <StatCard title="Total Users" value={summary.total_users} color="#374151" />}
              {summary.security_alerts_open > 0 && (
                <StatCard title="🚨 Security Alerts" value={summary.security_alerts_open} color="#dc2626" />
              )}
            </div>

            {/* Distribution charts (text-based for now) */}
            <div style={S.twoCol}>
              {statusDist.length > 0 && (
                <div style={S.card}>
                  <h3 style={S.cardTitle}>Parcel Status Distribution</h3>
                  {statusDist.map(s => (
                    <div key={s._id} style={S.barRow}>
                      <span style={S.barLabel}>{s._id || "unknown"}</span>
                      <div style={S.barTrack}>
                        <div style={{ ...S.barFill, width: `${Math.min(100, (s.count / (summary.total_parcels || 1)) * 100)}%` }} />
                      </div>
                      <span style={S.barCount}>{s.count}</span>
                    </div>
                  ))}
                </div>
              )}
              {landUseDist.length > 0 && (
                <div style={S.card}>
                  <h3 style={S.cardTitle}>Land Use Distribution</h3>
                  {landUseDist.slice(0, 8).map(s => (
                    <div key={s._id} style={S.barRow}>
                      <span style={S.barLabel}>{s._id || "other"}</span>
                      <div style={S.barTrack}>
                        <div style={{ ...S.barFill, background: "#2563eb", width: `${Math.min(100, (s.count / (summary.total_parcels || 1)) * 100)}%` }} />
                      </div>
                      <span style={S.barCount}>{s.count}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </>
        )}

        {/* ── Oversight panel (Admin only) ─────────────────────────── */}
        {role === "admin" && oversight && (
          <div style={S.card}>
            <div style={S.cardHeader}>
              <h3 style={S.cardTitle}>🔍 Independent Oversight Monitor</h3>
              <button style={S.overBtn} onClick={() => navigate("/oversight")}>Full Report →</button>
            </div>
            <div style={S.grid}>
              <StatCard title="Audit Entries"        value={oversight.total_audit_entries}      color="#374151" />
              <StatCard title="High Risk (7d)"       value={oversight.high_risk_actions_7d}     color="#d97706" />
              <StatCard title="Critical (7d)"        value={oversight.critical_actions_7d}      color="#dc2626" />
              <StatCard title="Unauth Attempts (7d)" value={oversight.unauthorized_attempts_7d} color="#7c3aed" />
              <StatCard title="Open Alerts"          value={oversight.open_security_alerts}     color="#e53e3e" />
              <StatCard title="Overdue Mutations"    value={oversight.overdue_mutations}        color="#b45309" />
            </div>
          </div>
        )}

        {/* ── Quick actions ─────────────────────────────────────────── */}
        {["admin", "district_collector", "revenue_officer"].includes(role) && (
          <div style={S.card}>
            <h3 style={S.cardTitle}>Quick Actions</h3>
            <div style={S.actionRow}>
              {role === "district_collector" && (
                <ActionBtn label="🚨 Escalated Cases" onClick={() => navigate("/dc/escalations")} color="#dc2626" />
              )}
              {role === "district_collector" && (
                <ActionBtn label="🏛 DC Dashboard" onClick={() => navigate("/dc")} color="#0369a1" />
              )}
              <ActionBtn label="📋 Review Mutations" onClick={() => navigate(role === "district_collector" ? "/dc/mutations" : "/mutations")} />
              <ActionBtn label="⚖ Manage Disputes"  onClick={() => navigate(role === "district_collector" ? "/dc/disputes" : "/disputes")} />
              <ActionBtn label="📐 Survey Records"   onClick={() => navigate("/surveys")} />
              <ActionBtn label="📄 Document Queue"   onClick={() => navigate("/documents")} />
              {role === "admin" && <ActionBtn label="👥 Users"       onClick={() => navigate("/users")} color="#7c3aed" />}
              {role === "admin" && <ActionBtn label="🔍 Oversight"   onClick={() => navigate("/oversight")} color="#dc2626" />}
            </div>
          </div>
        )}

        {/* ── Surveyor dashboard ───────────────────────────────────── */}
        {role === "surveyor" && summary && (
          <>
            <h1 style={S.heading}>📐 Surveyor Dashboard</h1>
            <div style={S.grid}>
              <StatCard title="Assigned Surveys"  value={summary.assigned_surveys}  color="#1a365d" />
              <StatCard title="Submitted Reports" value={summary.submitted_surveys} color="#2d6a4f" />
              <StatCard title="Pending Review"    value={summary.pending_review}    color="#d97706" />
              <StatCard title="Approved"          value={summary.approved_surveys}  color="#0369a1" />
            </div>
            <div style={S.card}>
              <h3 style={S.cardTitle}>Quick Actions</h3>
              <div style={S.actionRow}>
                <ActionBtn label="📋 My Assignments" onClick={() => navigate("/surveys")} />
                <ActionBtn label="🗺 Submit Survey"  onClick={() => navigate("/surveys")} />
              </div>
            </div>
          </>
        )}

        {/* ── Citizen dashboard ────────────────────────────────────── */}
        {role === "citizen" && summary && (
          <>
            <h1 style={S.heading}>👤 My Land Records</h1>
            <div style={S.grid}>
              <StatCard title="My Parcels"        value={summary.my_parcels}           color="#1a365d" />
              <StatCard title="My Mutations"       value={summary.my_mutations}          color="#7c3aed" />
              <StatCard title="Pending Mutations"  value={summary.my_pending_mutations}  color="#d97706" />
              <StatCard title="My Disputes"        value={summary.my_disputes}           color="#e53e3e" />
              <StatCard title="My Documents"       value={summary.my_documents}          color="#0369a1" />
              <StatCard title="Unread Notifs"      value={summary.unread_notifications}  color="#b45309" />
            </div>
            <div style={S.card}>
              <h3 style={S.cardTitle}>Quick Actions</h3>
              <div style={S.actionRow}>
                <ActionBtn label="🗺 View My Parcels"     onClick={() => navigate("/parcels")} />
                <ActionBtn label="📝 Submit Mutation"      onClick={() => navigate("/mutations")} />
                <ActionBtn label="⚖ File Dispute"         onClick={() => navigate("/disputes")} />
                <ActionBtn label="📄 Upload Document"      onClick={() => navigate("/documents")} />
                <ActionBtn label="📋 Track Request"        onClick={() => navigate("/track")} color="#2d6a4f" />
              </div>
            </div>
          </>
        )}

      </div>
    </div>
  );
}

function ActionBtn({ label, onClick, color = "#1a365d" }) {
  return (
    <button onClick={onClick} style={{ ...S.actionBtn, background: color }}>
      {label}
    </button>
  );
}

const S = {
  page:    { padding: "1.5rem", maxWidth: 1300, margin: "0 auto" },
  heading: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", marginBottom: "1rem" },
  sectionHead: { display: "flex", alignItems: "center", justifyContent: "space-between" },
  grid:    { display: "flex", flexWrap: "wrap", gap: "1rem", marginBottom: "1.25rem" },
  twoCol:  { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "1rem", marginBottom: "1.25rem" },
  card:    { background: "#fff", borderRadius: 10, padding: "1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", marginBottom: "1rem" },
  cardHeader: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" },
  cardTitle: { fontWeight: 700, color: "#1a365d", fontSize: "1rem", margin: 0 },
  overBtn: { padding: "0.3rem 0.9rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 5, cursor: "pointer", fontSize: "0.8rem" },
  notifBanner: { background: "#fef3c7", border: "1px solid #fcd34d", color: "#92400e", borderRadius: 8, padding: "10px 16px", marginBottom: "1rem", display: "flex", justifyContent: "space-between", alignItems: "center" },
  notifBtn: { padding: "0.3rem 0.75rem", background: "#d97706", color: "#fff", border: "none", borderRadius: 5, cursor: "pointer", fontSize: "0.8rem" },
  barRow:  { display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: "0.4rem" },
  barLabel:{ width: 120, fontSize: "0.78rem", color: "#6b7280", textTransform: "capitalize" },
  barTrack:{ flex: 1, background: "#f3f4f6", borderRadius: 4, height: 10 },
  barFill: { height: 10, background: "#1a365d", borderRadius: 4, transition: "width 0.4s" },
  barCount:{ width: 40, textAlign: "right", fontSize: "0.78rem", fontWeight: 600 },
  actionRow: { display: "flex", flexWrap: "wrap", gap: "0.6rem" },
  actionBtn: { padding: "0.5rem 1rem", color: "#fff", border: "none", borderRadius: 7, cursor: "pointer", fontSize: "0.875rem", fontWeight: 600 },
};
