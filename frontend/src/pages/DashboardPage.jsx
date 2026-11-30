import React, { useEffect, useState } from "react";
import Navbar from "../components/Dashboard/Navbar";
import StatCard from "../components/Dashboard/StatCard";
import { getDashboardSummary, getNotifications } from "../api/analytics";

export default function DashboardPage() {
  const [summary, setSummary] = useState(null);
  const [notifications, setNotifications] = useState([]);

  useEffect(() => {
    getDashboardSummary()
      .then((r) => setSummary(r.data.data))
      .catch(() => {});
    getNotifications(true)
      .then((r) => setNotifications(r.data.data || []))
      .catch(() => {});
  }, []);

  return (
    <div>
      <Navbar />
      <div style={styles.page}>
        <h1 style={styles.heading}>Dashboard</h1>

        {summary ? (
          <div style={styles.grid}>
            <StatCard title="Total Parcels" value={summary.total_parcels} color="#1a365d" />
            <StatCard title="Active Parcels" value={summary.active_parcels} color="#2d6a4f" />
            <StatCard title="Disputed" value={summary.disputed_parcels} color="#e53e3e" />
            <StatCard title="Under Mutation" value={summary.under_mutation} color="#d97706" />
            <StatCard title="Pending Mutations" value={summary.total_mutations_pending} color="#7c3aed" />
            <StatCard title="Open Disputes" value={summary.total_disputes_open} color="#dc2626" />
            <StatCard title="Surveys to Review" value={summary.total_surveys_pending_review} color="#0369a1" />
            <StatCard title="Total Users" value={summary.total_users} color="#374151" />
          </div>
        ) : (
          <p style={styles.loading}>Loading summary…</p>
        )}

        {notifications.length > 0 && (
          <div style={styles.notifSection}>
            <h2 style={styles.sectionTitle}>Unread Notifications</h2>
            {notifications.map((n) => (
              <div key={n._id} style={styles.notifItem}>
                <strong>{n.title}</strong>
                <p style={styles.notifMsg}>{n.message}</p>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

const styles = {
  page: { padding: "2rem" },
  heading: { fontSize: "1.75rem", fontWeight: 700, color: "#1a365d", marginBottom: "1.5rem" },
  grid: { display: "flex", gap: "1rem", flexWrap: "wrap", marginBottom: "2rem" },
  loading: { color: "#6b7280" },
  notifSection: { marginTop: "1rem" },
  sectionTitle: { fontSize: "1.1rem", fontWeight: 600, marginBottom: "0.75rem", color: "#374151" },
  notifItem: { background: "#fffbeb", border: "1px solid #fde68a", borderRadius: 6, padding: "0.75rem 1rem", marginBottom: "0.5rem" },
  notifMsg: { color: "#6b7280", fontSize: "0.875rem", marginTop: 4 },
};
