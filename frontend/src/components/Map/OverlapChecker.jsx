/**
 * OverlapChecker — lets a surveyor paste a GeoJSON polygon and
 * immediately see overlap analysis results before submitting a survey.
 */
import React, { useState } from "react";
import { checkOverlap, calculateArea } from "../../api/parcels";

export default function OverlapChecker({ villageId }) {
  const [geojsonText, setGeojsonText] = useState("");
  const [result, setResult] = useState(null);
  const [area, setArea] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  const handleCheck = async () => {
    setError("");
    setResult(null);
    setArea(null);

    let geometry;
    try {
      const parsed = JSON.parse(geojsonText);
      geometry = parsed.type === "Feature" ? parsed.geometry : parsed;
    } catch {
      setError("Invalid JSON. Paste a GeoJSON Polygon or Feature.");
      return;
    }

    setLoading(true);
    try {
      const [overlapRes, areaRes] = await Promise.all([
        checkOverlap(geometry, null, villageId),
        calculateArea(geometry),
      ]);
      setResult(overlapRes.data.data);
      setArea(areaRes.data.data);
    } catch (err) {
      setError(err.response?.data?.message || "Check failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={styles.container}>
      <h3 style={styles.heading}>Overlap / Encroachment Check</h3>
      <p style={styles.note}>
        Paste a GeoJSON Polygon to validate geometry and check for overlaps.
        Results are for officer review only — no records are changed.
      </p>
      <textarea
        style={styles.textarea}
        rows={6}
        placeholder='{"type":"Polygon","coordinates":[[[lon,lat],...]]}'
        value={geojsonText}
        onChange={(e) => setGeojsonText(e.target.value)}
      />
      <button style={styles.btn} onClick={handleCheck} disabled={loading}>
        {loading ? "Checking…" : "Check Overlaps"}
      </button>

      {error && <p style={styles.error}>{error}</p>}

      {area && (
        <div style={styles.areaBox}>
          <strong>Calculated Area:</strong> {area.area_sqm.toFixed(2)} m²
          ({area.area_hectares.toFixed(4)} ha)
        </div>
      )}

      {result && (
        <div style={{ marginTop: "1rem" }}>
          <div style={{ ...styles.statusBadge, background: result.has_conflicts ? "#fee2e2" : "#dcfce7" }}>
            {result.has_conflicts
              ? `⚠ ${result.overlaps.length} overlap(s) detected — human review required`
              : "✓ No overlaps detected"}
          </div>
          {result.overlaps.map((ov, i) => (
            <div key={i} style={styles.overlapItem}>
              <strong>Parcel:</strong> {ov.parcel_id || ov.parcel_object_id}
              <br />
              <strong>Survey No:</strong> {ov.survey_number}
              <br />
              <strong>Overlap area:</strong> {ov.overlap_area_sqm.toFixed(2)} m²
              ({ov.overlap_percentage_of_new.toFixed(1)}% of submitted polygon)
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

const styles = {
  container: { background: "#fff", borderRadius: 8, padding: "1.5rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)" },
  heading: { marginBottom: 8, color: "#1a365d" },
  note: { fontSize: "0.85rem", color: "#6b7280", marginBottom: "0.75rem" },
  textarea: { width: "100%", fontFamily: "monospace", fontSize: "0.8rem", padding: 8, borderRadius: 4, border: "1px solid #d1d5db" },
  btn: { marginTop: "0.5rem", padding: "0.5rem 1.25rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer" },
  error: { color: "#dc2626", marginTop: "0.5rem" },
  areaBox: { marginTop: "0.75rem", padding: "0.5rem 1rem", background: "#eff6ff", borderRadius: 6, fontSize: "0.9rem" },
  statusBadge: { padding: "0.5rem 1rem", borderRadius: 6, fontWeight: 600, marginBottom: "0.75rem" },
  overlapItem: { background: "#fff7ed", border: "1px solid #fed7aa", borderRadius: 6, padding: "0.75rem", marginBottom: "0.5rem", fontSize: "0.875rem" },
};
