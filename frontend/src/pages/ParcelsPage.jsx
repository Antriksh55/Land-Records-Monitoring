import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { listParcels } from "../api/parcels";
import { useMapStore } from "../store/mapStore";

export default function ParcelsPage() {
  const navigate = useNavigate();
  const { setLocateParcel } = useMapStore();

  const [parcels, setParcels] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState({ status: "", survey_number: "" });
  const [loading, setLoading] = useState(false);

  const fetchParcels = async () => {
    setLoading(true);
    try {
      const params = { page, page_size: 20 };
      if (filters.status) params.status = filters.status;
      if (filters.survey_number) params.survey_number = filters.survey_number;
      const res = await listParcels(params);
      setParcels(res.data.data.results || []);
      setTotal(res.data.data.total || 0);
    } catch (err) {
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { fetchParcels(); }, [page, filters]);

  const handleViewOnMap = (parcel) => {
    setLocateParcel(parcel._id);
    navigate("/map");
  };

  const statusColor = {
    active: "#2d6a4f", disputed: "#e53e3e",
    under_mutation: "#d97706", cancelled: "#9ca3af",
  };

  return (
    <div>
      <Navbar />
      <div style={styles.page}>
        <div style={styles.titleRow}>
          <h1 style={styles.heading}>Land Parcels</h1>
          <button style={styles.mapPageBtn} onClick={() => navigate("/map")}>
            🗺 Open Map
          </button>
        </div>

        {/* Filters */}
        <div style={styles.filters}>
          <select
            style={styles.select}
            value={filters.status}
            onChange={(e) => setFilters({ ...filters, status: e.target.value })}
          >
            <option value="">All Statuses</option>
            <option value="active">Active</option>
            <option value="disputed">Disputed</option>
            <option value="under_mutation">Under Mutation</option>
            <option value="cancelled">Cancelled</option>
          </select>
          <input
            style={styles.input}
            placeholder="Survey Number…"
            value={filters.survey_number}
            onChange={(e) => setFilters({ ...filters, survey_number: e.target.value })}
          />
          <button style={styles.btn} onClick={fetchParcels}>Search</button>
        </div>

        {loading ? (
          <p style={{ color: "#6b7280" }}>Loading…</p>
        ) : (
          <div style={styles.tableWrapper}>
            <table style={styles.table}>
              <thead>
                <tr>
                  {["Parcel ID", "Survey No.", "Khata No.", "Status", "Area (ha)", "Actions"].map(h => (
                    <th key={h} style={styles.th}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {parcels.map((p) => (
                  <tr key={p._id} style={styles.tr}>
                    <td style={styles.td}>{p.parcel_id}</td>
                    <td style={styles.td}>{p.survey_number}</td>
                    <td style={styles.td}>{p.khata_number || "—"}</td>
                    <td style={styles.td}>
                      <span style={{ ...styles.badge, background: statusColor[p.status] || "#6b7280" }}>
                        {p.status}
                      </span>
                    </td>
                    <td style={styles.td}>
                      {p.area_sqm ? (p.area_sqm / 10000).toFixed(4) : "—"}
                    </td>
                    <td style={styles.td}>
                      <div style={styles.actionGroup}>
                        {/* View on Map — primary action */}
                        <button
                          style={styles.mapBtn}
                          title="Locate on map"
                          onClick={() => handleViewOnMap(p)}
                        >
                          📍 Map
                        </button>
                        {/* View details */}
                        <button
                          style={styles.viewBtn}
                          onClick={() => navigate(`/parcels/${p._id}`)}
                        >
                          Details
                        </button>
                      </div>
                    </td>
                  </tr>
                ))}
                {parcels.length === 0 && (
                  <tr>
                    <td colSpan={6} style={{ ...styles.td, textAlign: "center", color: "#9ca3af" }}>
                      No parcels found
                    </td>
                  </tr>
                )}
              </tbody>
            </table>

            <div style={styles.pagination}>
              <button disabled={page === 1} onClick={() => setPage(p => p - 1)} style={styles.pageBtn}>
                ← Prev
              </button>
              <span style={{ padding: "0 1rem" }}>Page {page} · {total} total</span>
              <button disabled={page * 20 >= total} onClick={() => setPage(p => p + 1)} style={styles.pageBtn}>
                Next →
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

const styles = {
  page:     { padding: "2rem" },
  titleRow: { display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "1.25rem" },
  heading:  { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  mapPageBtn: { padding: "0.45rem 1rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontWeight: 600 },
  filters:  { display: "flex", gap: "0.75rem", marginBottom: "1rem", flexWrap: "wrap" },
  select:   { padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6 },
  input:    { padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, minWidth: 200 },
  btn:      { padding: "0.4rem 1rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer" },
  tableWrapper: { background: "#fff", borderRadius: 8, boxShadow: "0 1px 6px rgba(0,0,0,0.08)", overflow: "auto" },
  table:    { width: "100%", borderCollapse: "collapse" },
  th:       { padding: "0.75rem 1rem", background: "#f9fafb", textAlign: "left", fontSize: "0.8rem", color: "#6b7280", fontWeight: 600, borderBottom: "1px solid #e5e7eb" },
  tr:       { borderBottom: "1px solid #f3f4f6" },
  td:       { padding: "0.65rem 1rem", fontSize: "0.875rem" },
  badge:    { color: "#fff", padding: "2px 8px", borderRadius: 12, fontSize: "0.75rem" },
  actionGroup: { display: "flex", gap: "0.4rem" },
  mapBtn: {
    padding: "3px 10px", background: "#fef3c7", color: "#92400e",
    border: "1px solid #fcd34d", borderRadius: 4, cursor: "pointer",
    fontSize: "0.8rem", fontWeight: 600,
  },
  viewBtn: {
    padding: "3px 10px", background: "#eff6ff", color: "#1d4ed8",
    border: "1px solid #bfdbfe", borderRadius: 4, cursor: "pointer",
    fontSize: "0.8rem",
  },
  pagination: { display: "flex", alignItems: "center", justifyContent: "center", padding: "1rem", fontSize: "0.875rem" },
  pageBtn:    { padding: "0.3rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 4, cursor: "pointer", background: "#fff" },
};
