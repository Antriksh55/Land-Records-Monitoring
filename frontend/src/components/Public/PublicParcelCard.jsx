/**
 * PublicParcelCard — displays limited land record information for public visitors.
 *
 * Shows only the publicly allowlisted fields returned by the public API.
 * Never shows owner identity, phone numbers, internal remarks or documents.
 */
import React, { useState } from "react";

const STATUS_COLORS = {
  active:         { bg: "#dcfce7", text: "#166534" },
  disputed:       { bg: "#fee2e2", text: "#991b1b" },
  under_mutation: { bg: "#fef3c7", text: "#92400e" },
  cancelled:      { bg: "#f3f4f6", text: "#6b7280" },
};

export default function PublicParcelCard({ parcel, onViewMap, onLoginRequired }) {
  const [expanded, setExpanded] = useState(false);
  const st = STATUS_COLORS[parcel.status] || STATUS_COLORS.active;
  const areaHa = parcel.area_sqm ? (parcel.area_sqm / 10000).toFixed(4) : null;

  return (
    <div style={S.card}>
      {/* Header row */}
      <div style={S.header}>
        <div style={S.leftHeader}>
          <div style={S.ulpin}>{parcel.ulpin || parcel.parcel_id}</div>
          <div style={S.parcelId}>{parcel.ulpin ? `Parcel: ${parcel.parcel_id}` : ""}</div>
        </div>
        <span style={{ ...S.statusBadge, background: st.bg, color: st.text }}>
          {parcel.status?.replace(/_/g, " ") || "—"}
        </span>
      </div>

      {/* Key fields */}
      <div style={S.fieldGrid}>
        <Field label="Survey No."  value={parcel.survey_number}  />
        <Field label="Khata No."   value={parcel.khata_number}   />
        <Field label="Village"     value={parcel.village_name}   />
        <Field label="District"    value={parcel.district_name}  />
        <Field label="State"       value={parcel.state_name}     />
        <Field label="Land Use"    value={parcel.land_use_name || parcel.land_use_code} />
        <Field label="Area"        value={areaHa ? `${areaHa} ha (${Math.round(parcel.area_sqm)} m²)` : "—"} />
        <Field label="Boundary"    value={parcel.has_geometry ? "✓ Available" : "Not Available"} />
      </div>

      {/* Actions */}
      <div style={S.actions}>
        {parcel.has_geometry ? (
          <button style={S.mapBtn} onClick={() => onViewMap(parcel)}>
            📍 View on Map
          </button>
        ) : (
          <span style={S.noGeo}>📌 Boundary not available</span>
        )}

        <button style={S.loginBtn} onClick={onLoginRequired}>
          🔒 Raise Dispute / Mutation
        </button>

        <button style={S.detailToggle} onClick={() => setExpanded(!expanded)}>
          {expanded ? "▲ Less" : "▼ More"}
        </button>
      </div>

      {/* Expanded detail */}
      {expanded && (
        <div style={S.expanded}>
          <div style={S.expandedGrid}>
            <Field label="ULPIN"        value={parcel.ulpin}      bold />
            <Field label="Parcel ID"    value={parcel.parcel_id}  />
            <Field label="Block"        value={parcel.block_name} />
            <Field label="Land Use Code"value={parcel.land_use_code} />
          </div>
          <div style={S.disclaimer}>
            ⓘ This is public land record information. Full records, ownership history
            and documents are accessible only to authorised users after login.
          </div>
        </div>
      )}
    </div>
  );
}

function Field({ label, value, bold }) {
  if (!value) return null;
  return (
    <div style={{ marginBottom: "0.2rem" }}>
      <span style={{ color: "#9ca3af", fontSize: "0.75rem" }}>{label}: </span>
      <span style={{ fontSize: "0.82rem", fontWeight: bold ? 700 : 400 }}>{value}</span>
    </div>
  );
}

const S = {
  card: { background: "rgba(255,255,255,0.95)", borderRadius: 10, padding: "1rem 1.25rem", marginBottom: "0.75rem", boxShadow: "0 2px 8px rgba(0,0,0,0.12)", border: "1px solid rgba(255,255,255,0.3)" },
  header: { display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "0.75rem" },
  leftHeader: {},
  ulpin: { fontWeight: 800, fontSize: "1rem", color: "#1a365d", letterSpacing: 1 },
  parcelId: { fontSize: "0.75rem", color: "#9ca3af" },
  statusBadge: { padding: "2px 10px", borderRadius: 12, fontSize: "0.75rem", fontWeight: 600, whiteSpace: "nowrap" },
  fieldGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(180px, 1fr))", gap: "0.1rem 1rem", marginBottom: "0.75rem" },
  actions: { display: "flex", gap: "0.5rem", flexWrap: "wrap", alignItems: "center" },
  mapBtn: { padding: "0.4rem 1rem", background: "#fef3c7", color: "#92400e", border: "1px solid #fcd34d", borderRadius: 6, cursor: "pointer", fontSize: "0.82rem", fontWeight: 700 },
  loginBtn: { padding: "0.4rem 1rem", background: "#eff6ff", color: "#1d4ed8", border: "1px solid #bfdbfe", borderRadius: 6, cursor: "pointer", fontSize: "0.82rem" },
  detailToggle: { padding: "0.4rem 0.75rem", background: "transparent", color: "#6b7280", border: "1px solid #e5e7eb", borderRadius: 6, cursor: "pointer", fontSize: "0.78rem", marginLeft: "auto" },
  noGeo: { color: "#9ca3af", fontSize: "0.8rem" },
  expanded: { marginTop: "0.75rem", paddingTop: "0.75rem", borderTop: "1px solid #f3f4f6" },
  expandedGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(200px, 1fr))", gap: "0.1rem 1rem", marginBottom: "0.5rem" },
  disclaimer: { background: "#f0f9ff", border: "1px solid #bae6fd", borderRadius: 6, padding: "6px 10px", fontSize: "0.75rem", color: "#0369a1" },
};
