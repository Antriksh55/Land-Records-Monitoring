import React, { useEffect, useState } from "react";
import Navbar from "../components/Dashboard/Navbar";
import { listMutations, reviewMutation } from "../api/mutations";
import { useAuthStore } from "../store/authStore";

const STATUS_COLORS = { pending: "#d97706", under_review: "#0369a1", approved: "#2d6a4f", rejected: "#e53e3e", withdrawn: "#9ca3af" };

export default function MutationsPage() {
  const { user } = useAuthStore();
  const [mutations, setMutations] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(false);
  const [reviewingId, setReviewingId] = useState(null);

  const isOfficer = ["revenue_officer", "district_collector", "admin"].includes(user?.role);

  const fetch = async () => {
    setLoading(true);
    try {
      const params = { page, page_size: 20 };
      if (statusFilter) params.status = statusFilter;
      const res = await listMutations(params);
      setMutations(res.data.data.results || []);
      setTotal(res.data.data.total || 0);
    } finally { setLoading(false); }
  };

  useEffect(() => { fetch(); }, [page, statusFilter]);

  const handleReview = async (id, newStatus) => {
    await reviewMutation(id, newStatus, "");
    fetch();
    setReviewingId(null);
  };

  return (
    <div>
      <Navbar />
      <div style={styles.page}>
        <h1 style={styles.heading}>Mutation Requests</h1>
        <div style={styles.filters}>
          <select style={styles.select} value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">All Statuses</option>
            {Object.keys(STATUS_COLORS).map(s => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
        {loading ? <p>Loading…</p> : (
          <div style={styles.tableWrapper}>
            <table style={styles.table}>
              <thead>
                <tr>{["Application ID", "Parcel ID", "Type", "Status", "Submitted", "Actions"].map(h => <th key={h} style={styles.th}>{h}</th>)}</tr>
              </thead>
              <tbody>
                {mutations.map(m => (
                  <tr key={m._id} style={styles.tr}>
                    <td style={styles.td}>{m.application_id}</td>
                    <td style={styles.td}>{String(m.parcel_id)}</td>
                    <td style={styles.td}>{m.mutation_type}</td>
                    <td style={styles.td}>
                      <span style={{ ...styles.badge, background: STATUS_COLORS[m.status] || "#6b7280" }}>{m.status}</span>
                    </td>
                    <td style={styles.td}>{m.submitted_at ? new Date(m.submitted_at).toLocaleDateString() : "—"}</td>
                    <td style={styles.td}>
                      {isOfficer && m.status === "pending" && (
                        reviewingId === m._id ? (
                          <span>
                            <button style={{ ...styles.actionBtn, background: "#2d6a4f" }} onClick={() => handleReview(m._id, "approved")}>Approve</button>
                            <button style={{ ...styles.actionBtn, background: "#e53e3e", marginLeft: 4 }} onClick={() => handleReview(m._id, "rejected")}>Reject</button>
                            <button style={{ ...styles.actionBtn, background: "#9ca3af", marginLeft: 4 }} onClick={() => setReviewingId(null)}>Cancel</button>
                          </span>
                        ) : (
                          <button style={styles.actionBtn} onClick={() => setReviewingId(m._id)}>Review</button>
                        )
                      )}
                    </td>
                  </tr>
                ))}
                {mutations.length === 0 && <tr><td colSpan={6} style={{ ...styles.td, textAlign: "center", color: "#9ca3af" }}>No mutations found</td></tr>}
              </tbody>
            </table>
            <div style={styles.pagination}>
              <button disabled={page === 1} onClick={() => setPage(p => p - 1)} style={styles.pageBtn}>← Prev</button>
              <span style={{ padding: "0 1rem" }}>Page {page} · {total} total</span>
              <button disabled={page * 20 >= total} onClick={() => setPage(p => p + 1)} style={styles.pageBtn}>Next →</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

const styles = {
  page: { padding: "2rem" },
  heading: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", marginBottom: "1.25rem" },
  filters: { display: "flex", gap: "0.75rem", marginBottom: "1rem" },
  select: { padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6 },
  tableWrapper: { background: "#fff", borderRadius: 8, boxShadow: "0 1px 6px rgba(0,0,0,0.08)", overflow: "auto" },
  table: { width: "100%", borderCollapse: "collapse" },
  th: { padding: "0.75rem 1rem", background: "#f9fafb", textAlign: "left", fontSize: "0.8rem", color: "#6b7280", fontWeight: 600, borderBottom: "1px solid #e5e7eb" },
  tr: { borderBottom: "1px solid #f3f4f6" },
  td: { padding: "0.75rem 1rem", fontSize: "0.875rem" },
  badge: { color: "#fff", padding: "2px 8px", borderRadius: 12, fontSize: "0.75rem" },
  actionBtn: { padding: "3px 10px", background: "#1a365d", color: "#fff", border: "none", borderRadius: 4, cursor: "pointer", fontSize: "0.8rem" },
  pagination: { display: "flex", alignItems: "center", justifyContent: "center", padding: "1rem", fontSize: "0.875rem" },
  pageBtn: { padding: "0.3rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 4, cursor: "pointer", background: "#fff" },
};
