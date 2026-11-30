import React, { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { getParcel } from "../api/parcels";
import client from "../api/client";

export default function ParcelDetailPage() {
  const { parcelId } = useParams();
  const navigate = useNavigate();
  const [parcel, setParcel] = useState(null);
  const [ownerHistory, setOwnerHistory] = useState([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      getParcel(parcelId),
      client.get(`/ownership/${parcelId}/history/`),
    ])
      .then(([parcelRes, ownerRes]) => {
        setParcel(parcelRes.data.data);
        setOwnerHistory(ownerRes.data.data || []);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [parcelId]);

  if (loading) return <div><Navbar /><div style={styles.page}>Loading…</div></div>;
  if (!parcel) return <div><Navbar /><div style={styles.page}>Parcel not found.</div></div>;

  return (
    <div>
      <Navbar />
      <div style={styles.page}>
        <button style={styles.back} onClick={() => navigate(-1)}>← Back</button>
        <h1 style={styles.heading}>{parcel.parcel_id}</h1>

        <div style={styles.grid}>
          <div style={styles.card}>
            <h2 style={styles.cardTitle}>Parcel Details</h2>
            <dl style={styles.dl}>
              {[
                ["Survey Number", parcel.survey_number],
                ["Khata Number", parcel.khata_number || "—"],
                ["Status", parcel.status],
                ["Area", parcel.area_sqm ? `${parcel.area_sqm.toFixed(2)} m² (${(parcel.area_sqm / 10000).toFixed(4)} ha)` : "—"],
                ["Land Use Code", parcel.land_use_code || "—"],
                ["Created At", parcel.created_at ? new Date(parcel.created_at).toLocaleDateString() : "—"],
              ].map(([label, value]) => (
                <div key={label} style={styles.row}>
                  <dt style={styles.dt}>{label}</dt>
                  <dd style={styles.dd}>{value}</dd>
                </div>
              ))}
            </dl>
          </div>

          <div style={styles.card}>
            <h2 style={styles.cardTitle}>Ownership History</h2>
            {ownerHistory.length === 0 ? (
              <p style={{ color: "#9ca3af" }}>No ownership records found.</p>
            ) : (
              <table style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr>
                    {["Transfer Type", "Deed Ref", "Acquired Date", "Current"].map(h => (
                      <th key={h} style={styles.th}>{h}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {ownerHistory.map((r, i) => (
                    <tr key={i} style={{ borderBottom: "1px solid #f3f4f6" }}>
                      <td style={styles.td}>{r.transfer_type}</td>
                      <td style={styles.td}>{r.deed_reference}</td>
                      <td style={styles.td}>{r.acquired_date ? new Date(r.acquired_date).toLocaleDateString() : "—"}</td>
                      <td style={styles.td}>{r.is_current ? "✓ Yes" : "No"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>

        {parcel.geometry && (
          <div style={styles.card}>
            <h2 style={styles.cardTitle}>Geometry (GeoJSON)</h2>
            <pre style={styles.pre}>{JSON.stringify(parcel.geometry, null, 2)}</pre>
          </div>
        )}
      </div>
    </div>
  );
}

const styles = {
  page: { padding: "2rem" },
  back: { background: "none", border: "none", color: "#1a365d", cursor: "pointer", marginBottom: "0.75rem", fontSize: "0.9rem" },
  heading: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", marginBottom: "1.5rem" },
  grid: { display: "flex", gap: "1rem", flexWrap: "wrap", marginBottom: "1rem" },
  card: { background: "#fff", borderRadius: 8, padding: "1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", flex: "1 1 320px" },
  cardTitle: { fontWeight: 600, color: "#374151", marginBottom: "0.75rem", borderBottom: "1px solid #f3f4f6", paddingBottom: 8 },
  dl: {},
  row: { display: "flex", justifyContent: "space-between", padding: "0.4rem 0", borderBottom: "1px solid #f9fafb" },
  dt: { color: "#6b7280", fontSize: "0.875rem", fontWeight: 500 },
  dd: { fontSize: "0.875rem", fontWeight: 400 },
  th: { padding: "0.5rem 0.75rem", background: "#f9fafb", textAlign: "left", fontSize: "0.75rem", color: "#6b7280", fontWeight: 600, borderBottom: "1px solid #e5e7eb" },
  td: { padding: "0.5rem 0.75rem", fontSize: "0.85rem" },
  pre: { background: "#f9fafb", padding: "0.75rem", borderRadius: 6, fontSize: "0.75rem", overflowX: "auto", maxHeight: 300 },
};
