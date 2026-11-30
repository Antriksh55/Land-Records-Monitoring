import React, { useState } from "react";
import Navbar from "../components/Dashboard/Navbar";
import ParcelMap from "../components/Map/ParcelMap";
import OverlapChecker from "../components/Map/OverlapChecker";
import { useNavigate } from "react-router-dom";

export default function MapPage() {
  const navigate = useNavigate();
  const [selectedParcel, setSelectedParcel] = useState(null);
  const [showOverlapChecker, setShowOverlapChecker] = useState(false);

  const handleParcelClick = (properties) => {
    setSelectedParcel(properties);
  };

  return (
    <div>
      <Navbar />
      <div style={styles.page}>
        <div style={styles.header}>
          <h1 style={styles.heading}>Land Parcel Map</h1>
          <button
            style={styles.overlapBtn}
            onClick={() => setShowOverlapChecker(!showOverlapChecker)}
          >
            {showOverlapChecker ? "Hide" : "Show"} Overlap Checker
          </button>
        </div>

        <div style={styles.layout}>
          <div style={styles.mapWrapper}>
            <ParcelMap onParcelClick={handleParcelClick} />
          </div>

          <div style={styles.sidebar}>
            {selectedParcel && (
              <div style={styles.selectedCard}>
                <h3 style={styles.cardTitle}>Selected Parcel</h3>
                <table style={styles.table}>
                  <tbody>
                    {Object.entries(selectedParcel).map(([k, v]) => (
                      <tr key={k}>
                        <td style={styles.tdKey}>{k}</td>
                        <td style={styles.tdVal}>{String(v)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
                <button
                  style={styles.viewBtn}
                  onClick={() => navigate(`/parcels/${selectedParcel._id}`)}
                >
                  View Full Details
                </button>
              </div>
            )}

            {showOverlapChecker && (
              <div style={{ marginTop: selectedParcel ? "1rem" : 0 }}>
                <OverlapChecker />
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

const styles = {
  page: { padding: "1.5rem" },
  header: { display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "1rem" },
  heading: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d" },
  overlapBtn: { padding: "0.5rem 1rem", background: "#7c3aed", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer" },
  layout: { display: "flex", gap: "1rem" },
  mapWrapper: { flex: 2 },
  sidebar: { flex: 1, minWidth: 280, maxWidth: 360 },
  selectedCard: { background: "#fff", borderRadius: 8, padding: "1rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)" },
  cardTitle: { fontWeight: 700, color: "#1a365d", marginBottom: "0.75rem" },
  table: { width: "100%", borderCollapse: "collapse", marginBottom: "0.75rem" },
  tdKey: { padding: "3px 8px 3px 0", fontSize: "0.78rem", color: "#6b7280", fontWeight: 500, verticalAlign: "top" },
  tdVal: { padding: "3px 0", fontSize: "0.78rem", wordBreak: "break-all" },
  viewBtn: { width: "100%", padding: "0.5rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer" },
};
