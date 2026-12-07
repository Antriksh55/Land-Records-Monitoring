/**
 * ReportsPage — analytics reports for officers, DC and admin.
 *
 * Sections (from existing /api/analytics/ endpoints):
 *   1. Parcel status distribution
 *   2. Parcels by land use
 *   3. Mutations over time (30/60/90 days)
 *   4. Disputes by type
 *   5. Area by village (top 10)
 *   6. Parcels by state
 *   7. Audit log summary (admin only)
 * Route: /reports
 */
import React, { useEffect, useState } from "react";
import Navbar from "../components/Dashboard/Navbar";
import {
  getParcelStatusDist, getParcelsByLandUse, getMutationsOverTime,
  getDisputesByType, getAreaByVillage, getParcelsByState, getAuditLogSummary,
} from "../api/analytics";
import { useAuthStore } from "../store/authStore";

const PALETTE = ["#1a365d", "#2563eb", "#0f766e", "#d97706", "#7c3aed",
                 "#dc2626", "#0891b2", "#65a30d", "#be185d", "#475569"];

export default function ReportsPage() {
  const { user } = useAuthStore();
  const isAdmin = user?.role === "admin";

  const [statusDist, setStatusDist]   = useState([]);
  const [landUse, setLandUse]         = useState([]);
  const [mutations, setMutations]     = useState([]);
  const [disputes, setDisputes]       = useState([]);
  const [villages, setVillages]       = useState([]);
  const [states, setStates]           = useState([]);
  const [audit, setAudit]             = useState(null);
  const [days, setDays]               = useState(30);
  const [loading, setLoading]         = useState(true);
  const [error, setError]             = useState("");

  useEffect(() => {
    (async () => {
      setLoading(true); setError("");
      try {
        const reqs = [
          getParcelStatusDist().catch(() => null),
          getParcelsByLandUse().catch(() => null),
          getMutationsOverTime(days).catch(() => null),
          getDisputesByType().catch(() => null),
          getAreaByVillage().catch(() => null),
          getParcelsByState().catch(() => null),
        ];
        if (isAdmin) reqs.push(getAuditLogSummary(7).catch(() => null));
        const [st, lu, mo, dbt, av, ps, aud] = await Promise.all(reqs);
        setStatusDist(st?.data?.data || []);
        setLandUse(lu?.data?.data || []);
        setMutations(mo?.data?.data || []);
        setDisputes(dbt?.data?.data || []);
        setVillages(av?.data?.data || []);
        setStates(ps?.data?.data || []);
        if (isAdmin) setAudit(aud?.data?.data || null);
      } catch (err) {
        setError("Failed to load reports.");
      } finally { setLoading(false); }
    })();
  }, [days, isAdmin]);

  return (
    <div>
      <Navbar />
      <div style={S.page}>
        <div style={S.headerRow}>
          <h1 style={S.heading}>📊 Reports & Analytics</h1>
          <div style={S.filters}>
            <label style={{ fontSize: "0.82rem", color: "#374151" }}>Mutations window:</label>
            <select style={S.select} value={days} onChange={e => setDays(Number(e.target.value))}>
              <option value={30}>Last 30 days</option>
              <option value={60}>Last 60 days</option>
              <option value={90}>Last 90 days</option>
            </select>
          </div>
        </div>

        {loading && <p style={{ color: "#6b7280" }}>Loading reports…</p>}
        {error  && <p style={{ color: "#e53e3e" }}>{error}</p>}

        {!loading && (
          <>
            <div style={S.grid}>
              <BarReport title="Parcel Status Distribution" data={toBars(statusDist, "status", "count")} />
              <BarReport title="Parcels by Land Use" data={toBars(landUse, "land_use", "count")} />
              <BarReport title={`Mutations Over Time (${days} days)`} data={toBars(mutations, "date", "count")} />
              <BarReport title="Disputes by Type" data={toBars(disputes, "dispute_type", "count")} />
              <BarReport title="Area by Village (top 10, ha)"
                data={toBars(villages.slice(0, 10), "village", "total_area_ha", v => Number(v || 0).toFixed(1))} />
              <BarReport title="Parcels by State" data={toBars(states, "state", "count")} />
            </div>

            {isAdmin && audit && (
              <div style={{ ...S.card, marginTop: "1rem" }}>
                <h3 style={S.cardTitle}>Audit Log Summary (last 7 days)</h3>
                <div style={S.statGrid}>
                  {Object.entries(audit).filter(([, v]) => typeof v !== "object")
                    .map(([k, v]) => (
                      <div key={k} style={S.statBox}>
                        <div style={S.statValue}>{v}</div>
                        <div style={S.statLabel}>{k.replace(/_/g, " ")}</div>
                      </div>
                    ))}
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </div>
  );
}

/** Normalise backend response arrays into {label, value} pairs. */
function toBars(rows, labelKey, valueKey, fmt) {
  if (!Array.isArray(rows)) return [];
  return rows.map(r => ({
    label: String(r[labelKey] ?? r._id ?? "—").replace(/_/g, " "),
    value: Number(r[valueKey] ?? 0),
    display: fmt ? fmt(r[valueKey]) : r[valueKey],
  }));
}

function BarReport({ title, data }) {
  const max = Math.max(1, ...data.map(d => d.value));
  return (
    <div style={S.card}>
      <h3 style={S.cardTitle}>{title}</h3>
      {data.length === 0 && <p style={{ color: "#9ca3af", fontSize: "0.85rem" }}>No data.</p>}
      {data.map((d, i) => (
        <div key={i} style={{ marginBottom: "0.55rem" }}>
          <div style={{ display: "flex", justifyContent: "space-between", fontSize: "0.78rem", marginBottom: 2 }}>
            <span style={{ color: "#374151", textTransform: "capitalize" }}>{d.label}</span>
            <strong>{d.display ?? d.value}</strong>
          </div>
          <div style={S.barTrack}>
            <div style={{ ...S.barFill, width: `${(d.value / max) * 100}%`, background: PALETTE[i % PALETTE.length] }} />
          </div>
        </div>
      ))}
    </div>
  );
}

const S = {
  page:      { padding: "1.5rem", maxWidth: 1200, margin: "0 auto" },
  headerRow: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", flexWrap: "wrap", gap: "0.75rem" },
  heading:   { fontSize: "1.4rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  filters:   { display: "flex", gap: "0.5rem", alignItems: "center" },
  select:    { padding: "0.4rem 0.6rem", borderRadius: 6, border: "1px solid #d1d5db", fontSize: "0.85rem" },
  grid:      { display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(340px, 1fr))", gap: "1rem" },
  card:      { background: "#fff", borderRadius: 10, padding: "1.1rem 1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)" },
  cardTitle: { fontWeight: 700, color: "#1a365d", fontSize: "0.95rem", margin: "0 0 0.75rem" },
  barTrack:  { background: "#f1f5f9", borderRadius: 6, height: 10, overflow: "hidden" },
  barFill:   { height: "100%", borderRadius: 6, minWidth: 4, transition: "width 0.3s" },
  statGrid:  { display: "grid", gridTemplateColumns: "repeat(auto-fill, minmax(140px, 1fr))", gap: "0.75rem" },
  statBox:   { background: "#f8fafc", borderRadius: 8, padding: "0.75rem", textAlign: "center", border: "1px solid #e2e8f0" },
  statValue: { fontSize: "1.4rem", fontWeight: 700, color: "#1a365d" },
  statLabel: { fontSize: "0.72rem", color: "#6b7280", textTransform: "capitalize", marginTop: 2 },
};
