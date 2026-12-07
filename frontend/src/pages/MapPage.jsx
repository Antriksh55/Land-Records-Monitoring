/**
 * MapPage — interactive GIS map with parcel locator, search, and info panel.
 *
 * Entry points:
 *  1. Direct URL /map  — shows all parcels
 *  2. From ParcelsPage / ParcelDetailPage with mapStore.locateParcelId set
 *     → auto-zooms and highlights the selected parcel
 */
import React, { useState, useEffect, useRef, useCallback } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import ParcelMap from "../components/Map/ParcelMap";
import OverlapChecker from "../components/Map/OverlapChecker";
import { useMapStore } from "../store/mapStore";
import { getParcelLocation, searchParcelsGIS } from "../api/parcels";

const STATUS_COLORS = {
  active: "#2d6a4f", disputed: "#e53e3e",
  under_mutation: "#d97706", cancelled: "#9ca3af",
};

export default function MapPage() {
  const navigate = useNavigate();

  // ── Map store (cross-page parcel intent) ─────────────────────────────────
  const { locateParcelId, clearLocate } = useMapStore();

  // ── State ─────────────────────────────────────────────────────────────────
  const [highlightId, setHighlightId]       = useState(null);
  const [highlightData, setHighlightData]   = useState(null);
  const [locating, setLocating]             = useState(false);
  const [locateError, setLocateError]       = useState("");

  const [selectedParcel, setSelectedParcel] = useState(null);  // from map click
  const [showOverlap, setShowOverlap]       = useState(false);

  // ── Search ────────────────────────────────────────────────────────────────
  const [searchQuery, setSearchQuery]   = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [searching, setSearching]       = useState(false);
  const [showDropdown, setShowDropdown] = useState(false);
  const searchRef = useRef(null);
  const searchTimer = useRef(null);

  // ── On mount: handle incoming locateParcelId from other pages ────────────
  const [searchParams] = useSearchParams();

  useEffect(() => {
    // Cross-page intent via mapStore (set from Parcels pages)
    if (locateParcelId) {
      locateParcel(locateParcelId);
      clearLocate();
      return;
    }
    // Deep link: /map?parcel=<id> (e.g. from Dispute detail "View on Map")
    const deepLink = searchParams.get("parcel");
    if (deepLink) locateParcel(deepLink);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // ── Close dropdown on outside click ──────────────────────────────────────
  useEffect(() => {
    const handler = (e) => {
      if (searchRef.current && !searchRef.current.contains(e.target)) {
        setShowDropdown(false);
      }
    };
    document.addEventListener("mousedown", handler);
    return () => document.removeEventListener("mousedown", handler);
  }, []);

  // ── Locate a parcel: fetch geometry + metadata, then highlight ────────────
  const locateParcel = useCallback(async (id) => {
    if (!id) return;
    setLocating(true);
    setLocateError("");
    setSelectedParcel(null);
    try {
      const res = await getParcelLocation(id);
      const data = res.data.data;

      if (!data.has_geometry) {
        setLocateError(`Exact parcel boundary not available for ${data.parcel_id || id}.`);
        setHighlightId(null);
        setHighlightData(null);
        return;
      }
      if (!data.geometry_valid) {
        setLocateError(`Parcel ${data.parcel_id} has an invalid geometry. Cannot display on map.`);
        setHighlightId(null);
        setHighlightData(null);
        return;
      }

      setHighlightData(data);
      setHighlightId(data._id);
      setSelectedParcel(data);
    } catch (err) {
      const msg = err.response?.data?.message || "Parcel not found.";
      setLocateError(msg);
      setHighlightId(null);
      setHighlightData(null);
    } finally {
      setLocating(false);
    }
  }, []);

  // ── Debounced search ──────────────────────────────────────────────────────
  const handleSearchInput = (e) => {
    const q = e.target.value;
    setSearchQuery(q);
    clearTimeout(searchTimer.current);
    if (q.length < 2) {
      setSearchResults([]);
      setShowDropdown(false);
      return;
    }
    searchTimer.current = setTimeout(async () => {
      setSearching(true);
      try {
        const res = await searchParcelsGIS(q);
        setSearchResults(res.data.data || []);
        setShowDropdown(true);
      } catch {
        setSearchResults([]);
      } finally {
        setSearching(false);
      }
    }, 350);
  };

  const handleSearchSelect = (result) => {
    setSearchQuery(result.parcel_id || result.survey_number);
    setShowDropdown(false);
    setSearchResults([]);
    locateParcel(result._id);
  };

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    if (searchResults.length > 0) {
      handleSearchSelect(searchResults[0]);
    } else if (searchQuery.trim()) {
      locateParcel(searchQuery.trim());
    }
  };

  // ── Map polygon click ─────────────────────────────────────────────────────
  const handleParcelClick = (properties) => {
    setSelectedParcel(properties);
    setHighlightId(properties._id || properties.parcel_id);
    // Fetch enriched data for the info panel
    const id = properties._id || properties.parcel_id;
    if (id) {
      getParcelLocation(id)
        .then((r) => setHighlightData(r.data.data))
        .catch(() => setHighlightData(properties));
    }
  };

  const displayParcel = highlightData || selectedParcel;

  return (
    <div>
      <Navbar />
      <div style={styles.page}>

        {/* ── Header row ──────────────────────────────────────────────────── */}
        <div style={styles.header}>
          <h1 style={styles.heading}>🗺 Land Parcel Map</h1>
          <div style={styles.headerActions}>
            <button
              style={styles.overlapBtn}
              onClick={() => setShowOverlap(!showOverlap)}
            >
              {showOverlap ? "Hide" : "Show"} Overlap Checker
            </button>
          </div>
        </div>

        {/* ── Search bar ──────────────────────────────────────────────────── */}
        <div ref={searchRef} style={styles.searchRow}>
          <form onSubmit={handleSearchSubmit} style={styles.searchForm}>
            <input
              style={styles.searchInput}
              placeholder="Search by Parcel ID, Survey Number, or Village…"
              value={searchQuery}
              onChange={handleSearchInput}
              autoComplete="off"
            />
            <button type="submit" style={styles.searchBtn} disabled={locating}>
              {locating ? "Locating…" : "📍 Locate"}
            </button>
          </form>

          {/* Dropdown results */}
          {showDropdown && searchResults.length > 0 && (
            <div style={styles.dropdown}>
              {searchResults.map((r) => (
                <div
                  key={r._id}
                  style={styles.dropdownItem}
                  onMouseDown={() => handleSearchSelect(r)}
                >
                  <div style={styles.dropdownMain}>
                    <span style={styles.dropdownParcelId}>{r.parcel_id}</span>
                    <span style={{ ...styles.dropdownBadge, background: STATUS_COLORS[r.status] || "#6b7280" }}>
                      {r.status}
                    </span>
                  </div>
                  <div style={styles.dropdownSub}>
                    Survey: {r.survey_number} · {r.village_name} · {r.land_use_code}
                    {!r.has_geometry && <span style={styles.noGeo}> · No geometry</span>}
                  </div>
                </div>
              ))}
            </div>
          )}
          {showDropdown && searchResults.length === 0 && !searching && searchQuery.length >= 2 && (
            <div style={styles.dropdown}>
              <div style={{ padding: "10px 14px", color: "#9ca3af", fontSize: "0.85rem" }}>
                No parcels found for "{searchQuery}"
              </div>
            </div>
          )}
        </div>

        {/* ── Error / status bar ──────────────────────────────────────────── */}
        {locateError && (
          <div style={styles.errorBar}>
            ⚠ {locateError}
            <button style={styles.dismissBtn} onClick={() => setLocateError("")}>✕</button>
          </div>
        )}
        {locating && (
          <div style={styles.infoBar}>
            🔍 Locating parcel on map…
          </div>
        )}

        {/* ── Map + sidebar ────────────────────────────────────────────────── */}
        <div style={styles.layout}>
          <div style={styles.mapWrapper}>
            <ParcelMap
              onParcelClick={handleParcelClick}
              highlightParcelId={highlightId}
              highlightData={highlightData}
            />
          </div>

          <div style={styles.sidebar}>
            {/* Selected parcel info panel */}
            {displayParcel && (
              <div style={styles.infoCard}>
                <div style={styles.infoHeader}>
                  <span style={styles.infoParcelId}>
                    {displayParcel.parcel_id || displayParcel._id}
                  </span>
                  <span style={{
                    ...styles.statusBadge,
                    background: STATUS_COLORS[displayParcel.status] || "#6b7280",
                  }}>
                    {displayParcel.status}
                  </span>
                </div>

                <dl style={styles.dl}>
                  {[
                    ["Survey No.", displayParcel.survey_number],
                    ["Village",    displayParcel.village_name   || displayParcel.village_id],
                    ["District",   displayParcel.district_name],
                    ["Land Use",   displayParcel.land_use_name  || displayParcel.land_use_code],
                    ["Area",       displayParcel.area_sqm
                      ? `${Number(displayParcel.area_sqm).toFixed(0)} m² (${(displayParcel.area_sqm / 10000).toFixed(4)} ha)`
                      : "—"],
                    ["Owner",      displayParcel.owner_name],
                  ].filter(([, v]) => v).map(([label, value]) => (
                    <div key={label} style={styles.dlRow}>
                      <dt style={styles.dt}>{label}</dt>
                      <dd style={styles.dd}>{value}</dd>
                    </div>
                  ))}
                </dl>

                {!displayParcel.has_geometry && displayParcel.has_geometry !== undefined && (
                  <div style={styles.noGeoBanner}>
                    📌 Exact parcel boundary not available
                  </div>
                )}

                <div style={styles.infoActions}>
                  <button
                    style={styles.detailBtn}
                    onClick={() => navigate(`/parcels/${displayParcel._id}`)}
                  >
                    View Full Details →
                  </button>
                  <button
                    style={styles.backBtn}
                    onClick={() => navigate("/parcels")}
                  >
                    ← Land Records
                  </button>
                </div>
              </div>
            )}

            {!displayParcel && !locating && !locateError && (
              <div style={styles.hintCard}>
                <div style={styles.hintIcon}>📍</div>
                <p style={styles.hintText}>
                  Click any parcel polygon on the map, or search by Parcel ID,
                  Survey Number or Village to locate a parcel.
                </p>
              </div>
            )}

            {/* Overlap checker */}
            {showOverlap && (
              <div style={{ marginTop: displayParcel ? "1rem" : 0 }}>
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
  page:    { padding: "1.25rem" },
  header:  { display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "0.75rem" },
  heading: { fontSize: "1.4rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  headerActions: { display: "flex", gap: "0.5rem" },
  overlapBtn: { padding: "0.4rem 1rem", background: "#7c3aed", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontSize: "0.875rem" },

  // Search
  searchRow:  { position: "relative", marginBottom: "0.75rem" },
  searchForm: { display: "flex", gap: "0.5rem" },
  searchInput: {
    flex: 1, padding: "0.55rem 1rem",
    border: "2px solid #e2e8f0", borderRadius: 8,
    fontSize: "0.95rem", outline: "none",
    boxSizing: "border-box",
  },
  searchBtn: {
    padding: "0.55rem 1.25rem", background: "#1a365d", color: "#fff",
    border: "none", borderRadius: 8, cursor: "pointer", fontWeight: 600,
    fontSize: "0.9rem", whiteSpace: "nowrap",
  },
  dropdown: {
    position: "absolute", top: "calc(100% + 4px)", left: 0, right: 0,
    background: "#fff", border: "1px solid #e2e8f0", borderRadius: 8,
    boxShadow: "0 8px 24px rgba(0,0,0,0.12)", zIndex: 2000, overflow: "hidden",
  },
  dropdownItem: {
    padding: "10px 14px", cursor: "pointer", borderBottom: "1px solid #f3f4f6",
    transition: "background 0.1s",
  },
  dropdownMain:    { display: "flex", alignItems: "center", gap: "0.5rem", marginBottom: 2 },
  dropdownParcelId:{ fontWeight: 700, fontSize: "0.9rem", color: "#1a365d" },
  dropdownBadge:   { color: "#fff", padding: "1px 7px", borderRadius: 10, fontSize: "0.72rem" },
  dropdownSub:     { fontSize: "0.78rem", color: "#6b7280" },
  noGeo:           { color: "#e53e3e", fontStyle: "italic" },

  // Status bars
  errorBar: {
    display: "flex", alignItems: "center", justifyContent: "space-between",
    background: "#fef2f2", border: "1px solid #fca5a5", color: "#dc2626",
    borderRadius: 6, padding: "8px 14px", marginBottom: "0.75rem", fontSize: "0.875rem",
  },
  dismissBtn: { background: "none", border: "none", cursor: "pointer", color: "#dc2626", fontSize: "1rem" },
  infoBar: {
    background: "#eff6ff", border: "1px solid #bfdbfe", color: "#1d4ed8",
    borderRadius: 6, padding: "8px 14px", marginBottom: "0.75rem", fontSize: "0.875rem",
  },

  // Layout
  layout:     { display: "flex", gap: "1rem", alignItems: "flex-start" },
  mapWrapper: { flex: 2, minWidth: 0 },
  sidebar:    { width: 300, flexShrink: 0 },

  // Info card
  infoCard: {
    background: "#fff", borderRadius: 10, padding: "1rem",
    boxShadow: "0 2px 12px rgba(0,0,0,0.1)", marginBottom: "0.75rem",
  },
  infoHeader: { display: "flex", alignItems: "center", justifyContent: "space-between", marginBottom: "0.75rem" },
  infoParcelId: { fontWeight: 700, color: "#1a365d", fontSize: "0.9rem", wordBreak: "break-all", flex: 1, marginRight: 8 },
  statusBadge: { color: "#fff", padding: "2px 9px", borderRadius: 12, fontSize: "0.75rem", whiteSpace: "nowrap" },
  dl:  {},
  dlRow: { display: "flex", justifyContent: "space-between", padding: "0.3rem 0", borderBottom: "1px solid #f9fafb" },
  dt:  { color: "#6b7280", fontSize: "0.8rem", fontWeight: 500 },
  dd:  { fontSize: "0.8rem", textAlign: "right", maxWidth: "60%", wordBreak: "break-word" },
  noGeoBanner: {
    background: "#fff7ed", border: "1px solid #fed7aa", color: "#c2410c",
    borderRadius: 6, padding: "6px 10px", fontSize: "0.8rem", margin: "0.5rem 0",
  },
  infoActions: { display: "flex", gap: "0.5rem", marginTop: "0.75rem" },
  detailBtn: {
    flex: 1, padding: "0.5rem", background: "#1a365d", color: "#fff",
    border: "none", borderRadius: 6, cursor: "pointer", fontSize: "0.8rem", fontWeight: 600,
  },
  backBtn: {
    padding: "0.5rem 0.75rem", background: "#f1f5f9", color: "#374151",
    border: "1px solid #e2e8f0", borderRadius: 6, cursor: "pointer", fontSize: "0.8rem",
  },

  // Hint card
  hintCard: {
    background: "#f8faff", border: "2px dashed #bfdbfe", borderRadius: 10,
    padding: "1.5rem 1rem", textAlign: "center",
  },
  hintIcon: { fontSize: "2rem", marginBottom: "0.5rem" },
  hintText: { color: "#64748b", fontSize: "0.875rem", lineHeight: 1.5 },
};
