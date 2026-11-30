import React, { useEffect, useState } from "react";
import Navbar from "../components/Dashboard/Navbar";
import { listSurveyRecords, approveSurvey } from "../api/surveys";
import { useAuthStore } from "../store/authStore";

export default function SurveysPage() {
  const { user } = useAuthStore();
  const [records, setRecords] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const isOfficer = ["revenue_officer", "district_collector", "admin"].includes(user?.role);

  const fetch = async () => {
    setLoading(true);
    try {
      const res = await listSurveyRecords({ page, page_size: 20 });
      setRecords(res.data.data.results || []);
      setTotal(res.data.data.total || 0);
    } finally { setLoading(false); }
  };

  useEffect(() => { fetch(); }, [page]);

  const handleApprove = async (id) => {
    await approveSurvey(id);
    fetch();
  };

  return (
    <div>
      <Navbar />
      <div style={styles.page}>
        <h1 style={styles.heading}>Survey Records</h1>
        {loading ? <p>Loading…</p> : (
          <div style={styles.tableWrapper}>
            <table style={styles.table}>
              <thead>
                <tr>{["Survey ID", "Parcel", "Area (m²)", "Conflicts", "Status", "Date", "Actions"].map(h => <th key={h} style={styles.th}>{h}</th>)}</tr>
              </thead>
              <tbody>
                {records.map(r => (
                  <tr key={r._id} style={styles.tr}>
                    <td style={styles.td}>{r.survey_id}</td>
                    <td style={styles.td}>{String(r.parcel_id)}</td>
                    <td style={styles.td}>{r.proposed_area_sqm?.toFixed(2) || "—"}</td>
                    <td style={styles.td}>
                      {r.has_conflicts
                        ? <span style={{ color: "#e53e3e", fontWeight: 600 }}>⚠ {r.overlap_flags?.length} overlap(s)</span>
                        : <span style={{ color: "#2d6a4f" }}>✓ None</span>}
                    </td>
                    <td style={styles.td}>{r.review_status}</td>
                    <td style={styles.td}>{r.surveyed_at ? new Date(r.surveyed_at).toLocaleDateString() : "—"}</td>
                    <td style={styles.td}>
                      {isOfficer && r.review_status === "pending_review" && (
                        <button style={styles.actionBtn} onClick={() => handleApprove(r._id)}>
                          Approve
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
                {records.length === 0 && <tr><td colSpan={7} style={{ ...styles.td, textAlign: "center", color: "#9ca3af" }}>No survey records found</td></tr>}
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
  tableWrapper: { background: "#fff", borderRadius: 8, boxShadow: "0 1px 6px rgba(0,0,0,0.08)", overflow: "auto" },
  table: { width: "100%", borderCollapse: "collapse" },
  th: { padding: "0.75rem 1rem", background: "#f9fafb", textAlign: "left", fontSize: "0.8rem", color: "#6b7280", fontWeight: 600, borderBottom: "1px solid #e5e7eb" },
  tr: { borderBottom: "1px solid #f3f4f6" },
  td: { padding: "0.75rem 1rem", fontSize: "0.875rem" },
  actionBtn: { padding: "3px 10px", background: "#2d6a4f", color: "#fff", border: "none", borderRadius: 4, cursor: "pointer", fontSize: "0.8rem" },
  pagination: { display: "flex", alignItems: "center", justifyContent: "center", padding: "1rem", fontSize: "0.875rem" },
  pageBtn: { padding: "0.3rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 4, cursor: "pointer", background: "#fff" },
};
