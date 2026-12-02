import React, { useEffect, useState } from "react";
import { useParams, useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { getParcel, getParcelLocation } from "../api/parcels";
import { useMapStore } from "../store/mapStore";
import client from "../api/client";

export default function ParcelDetailPage() {
  const { parcelId } = useParams();
  const navigate = useNavigate();
  const { setLocateParcel } = useMapStore();

  const [parcel, setParcel] = useState(null);
  const [ownerHistory, setOwnerHistory] = useState([]);
  const [locationInfo, setLocationInfo] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    Promise.all([
      getParcel(parcelId),
      client.get(`/ownership/${parcelId}/history/`),
      getParcelLocation(parcelId).catch(() => null),
    ])
      .then(([parcelRes, ownerRes, locRes]) => {
        setParcel(parcelRes.data.data);
        setOwnerHistory(ownerRes.data.data || []);
        if (locRes) setLocationInfo(locRes.data.data);
      })
      .catch(console.error)
      .finally(() => setLoading(false));
  }, [parcelId]);

  const handleViewOnMap = () => {
    setLocateParcel(parcel._id || parcelId);
    navigate("/map");
  };

  if (loading) return <div><Navbar /><div style={styles.page}><p>Loading…</p></div></div>;
  if (!parcel)  return <div><Navbar /><div style={styles.page}><p style={{ color: "#9ca3af" }}>Parcel not found.</p></div></div>;

  const hasGeometry = locationInfo?.has_geometry ?? !!parcel.geometry;

  return (
    <div>
      <Navbar />
      <div style={styles.page}>
        {/* ── Title row ──────────────────────────────────────────────────── */}
        <div style={styles.titleRow}>
          <div>
            <button style={styles.back} onClick={() => navigate(-1)}>← Back</button>
            <h1 style={styles.heading}>{parcel.parcel_id}</h1>
          </div>
          <div style={styles.titleActions}>
            <button
              style={hasGeometry ? styles.mapBtn : styles.mapBtnDisabled}
              onClick={hasGeometry ? handleViewOnMap : undefined}
              title={hasGeometry ? "View exact location on map" : "No geometry available for this parcel"}
            >
              📍 View on Map
            </button>
          </div>
        </div>

        {/* No geometry warning */}
        {!hasGeometry && (
          <div style={styles.noGeoBanner}>
            📌 Exact parcel boundary not available. This parcel has no verified GeoJSON geometry recorded yet.
          </div>
        )}

        {/* ── Grid cards ──────────────────────────────────────────────────── */}
        <div style={styles.grid}>

          {/* Parcel Details */}
          <div style={styles.card}>
            <h2 style={styles.cardTitle}>Parcel Details</h2>
            <dl style={styles.dl}>
              {[
                ["Survey Number",  parcel.survey_number],
                ["Khata Number",   parcel.khata_number || "—"],
                ["Status",         parcel.status],
                ["Land Use",       locationInfo?.land_use_name || parcel.land_use_code || "—"],
                ["Area",           parcel.area_sqm
                  ? `${Number(parcel.area_sqm).toFixed(2)} m² (${(parcel.area_sqm / 10000).toFixed(4)} ha)`
                  : "—"],
                ["Village",        locationInfo?.village_name  || "—"],
                ["District",       locationInfo?.district_name || "—"],
                ["Current Owner",  locationInfo?.owner_name    || "—"],
                ["Created",        parcel.created_at ? new Date(parcel.created_at).toLocaleDateString() : "—"],
              ].map(([label, value]) => (
                <div key={label} style={styles.row}>
                  <dt style={styles.dt}>{label}</dt>
                  <dd style={styles.dd}>{value}</dd>
                </div>
              ))}
            </dl>
          </div>

          {/* Ownership History */}
          <div style={styles.card}>
            <h2 style={styles.cardTitle}>Ownership History</h2>
            {ownerHistory.length === 0 ? (
              <p style={{ color: "#9ca3af", fontSize: "0.875rem" }}>No ownership records found.</p>
            ) : (
              <table style={{ width: "100%", borderCollapse: "collapse" }}>
                <thead>
                  <tr>
                    {["Transfer Type", "Deed Ref", "Acquired", "Current"].map(h => (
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
                      <td style={styles.td}>
                        {r.is_current
                          ? <span style={{ color: "#2d6a4f", fontWeight: 600 }}>✓ Yes</span>
                          : <span style={{ color: "#9ca3af" }}>No</span>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </div>
        </div>

        {/* GeoJSON block */}
        {parcel.geometry && (
          <div style={styles.card}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.5rem" }}>
              <h2 style={{ ...styles.cardTitle, margin: 0 }}>Geometry (GeoJSON)</h2>
              {hasGeometry && (
                <button style={styles.mapBtnSmall} onClick={handleViewOnMap}>
                  📍 View on Map
                </button>
              )}
            </div>
            <pre style={styles.pre}>{JSON.stringify(parcel.geometry, null, 2)}</pre>
          </div>
        )}
      </div>
    </div>
  );
}

const styles = {
  page:         { padding: "2rem" },
  titleRow:     { display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "1.25rem" },
  titleActions: { flexShrink: 0, paddingTop: "1.5rem" },
  back:         { background: "none", border: "none", color: "#1a365d", cursor: "pointer", fontSize: "0.9rem", display: "block", marginBottom: "0.4rem" },
  heading:      { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d" },
  mapBtn: {
    padding: "0.5rem 1.1rem", background: "#fef3c7", color: "#92400e",
    border: "1.5px solid #fcd34d", borderRadius: 7, cursor: "pointer",
    fontWeight: 700, fontSize: "0.9rem",
  },
  mapBtnDisabled: {
    padding: "0.5rem 1.1rem", background: "#f3f4f6", color: "#9ca3af",
    border: "1.5px solid #e5e7eb", borderRadius: 7, cursor: "not-allowed",
    fontWeight: 600, fontSize: "0.9rem",
  },
  mapBtnSmall: {
    padding: "3px 10px", background: "#fef3c7", color: "#92400e",
    border: "1px solid #fcd34d", borderRadius: 5, cursor: "pointer",
    fontSize: "0.8rem", fontWeight: 600,
  },
  noGeoBanner: {
    background: "#fff7ed", border: "1px solid #fed7aa", color: "#c2410c",
    borderRadius: 7, padding: "10px 14px", fontSize: "0.875rem", marginBottom: "1rem",
  },
  grid:      { display: "flex", gap: "1rem", flexWrap: "wrap", marginBottom: "1rem" },
  card:      { background: "#fff", borderRadius: 8, padding: "1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", flex: "1 1 320px" },
  cardTitle: { fontWeight: 600, color: "#374151", marginBottom: "0.75rem", borderBottom: "1px solid #f3f4f6", paddingBottom: 8 },
  dl:        {},
  row:       { display: "flex", justifyContent: "space-between", padding: "0.4rem 0", borderBottom: "1px solid #f9fafb" },
  dt:        { color: "#6b7280", fontSize: "0.875rem", fontWeight: 500 },
  dd:        { fontSize: "0.875rem" },
  th:        { padding: "0.5rem 0.75rem", background: "#f9fafb", textAlign: "left", fontSize: "0.75rem", color: "#6b7280", fontWeight: 600, borderBottom: "1px solid #e5e7eb" },
  td:        { padding: "0.5rem 0.75rem", fontSize: "0.85rem" },
  pre:       { background: "#f9fafb", padding: "0.75rem", borderRadius: 6, fontSize: "0.75rem", overflowX: "auto", maxHeight: 300 },
};
