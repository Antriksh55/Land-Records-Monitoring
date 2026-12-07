/**
 * PublicMapPage — public Leaflet map viewer, no login required.
 *
 * URL: /public/map?parcel=<id_or_ulpin>
 * If the `parcel` query param is present, auto-zooms to that parcel.
 */
import React, { useState, useEffect, useCallback, useRef } from "react";
import { useNavigate, useSearchParams, Link } from "react-router-dom";
import { MapContainer, TileLayer, GeoJSON, Marker, Popup, useMap } from "react-leaflet";
import L from "leaflet";
import { publicParcelGeometry, publicSearch } from "../api/public";

// Fix Leaflet default icons
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
  iconUrl:       "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
  shadowUrl:     "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
});

const STATUS_COLORS = { active: "#2d6a4f", disputed: "#e53e3e", under_mutation: "#d97706", cancelled: "#9ca3af" };

function MapFlyTo({ boundsData }) {
  const map = useMap();
  useEffect(() => {
    if (boundsData?.bounds) {
      map.fitBounds(boundsData.bounds, { padding: [60, 60], maxZoom: 17 });
    }
  }, [boundsData]);
  return null;
}

export default function PublicMapPage() {
  const navigate       = useNavigate();
  const [searchParams] = useSearchParams();
  const initParcel     = searchParams.get("parcel");

  const [parcelGeo,     setParcelGeo]     = useState(null);
  const [locating,      setLocating]      = useState(false);
  const [locateError,   setLocateError]   = useState("");
  const [searchQuery,   setSearchQuery]   = useState("");
  const [searchResults, setSearchResults] = useState([]);
  const [searching,     setSearching]     = useState(false);
  const searchTimer = useRef(null);

  const locateParcel = useCallback(async (identifier) => {
    if (!identifier) return;
    setLocating(true); setLocateError(""); setParcelGeo(null);
    try {
      const r = await publicParcelGeometry(identifier);
      if (!r.data.data.has_geometry) {
        setLocateError(`Boundary not available for this parcel: ${r.data.data.parcel_id}`);
      } else {
        setParcelGeo(r.data.data);
      }
    } catch {
      setLocateError("Parcel not found.");
    } finally { setLocating(false); }
  }, []);

  useEffect(() => {
    if (initParcel) locateParcel(initParcel);
  }, [initParcel]);

  const handleSearchInput = (e) => {
    const q = e.target.value;
    setSearchQuery(q);
    clearTimeout(searchTimer.current);
    if (q.length < 2) { setSearchResults([]); return; }
    searchTimer.current = setTimeout(async () => {
      setSearching(true);
      try {
        const r = await publicSearch({ q, page_size: 8 });
        setSearchResults(r.data.data || []);
      } catch { setSearchResults([]); }
      finally { setSearching(false); }
    }, 350);
  };

  const handleSelect = (p) => {
    setSearchQuery(p.ulpin || p.parcel_id);
    setSearchResults([]);
    locateParcel(p._id);
  };

  const featureStyle = () => ({
    color: "#1a56db", fillColor: "#3b82f6", fillOpacity: 0.4, weight: 3,
  });

  const onEachFeature = (feature, layer) => {
    if (parcelGeo) {
      layer.bindPopup(`
        <div style="font-family:sans-serif;min-width:180px">
          <div style="background:#1a365d;color:#fff;padding:5px 10px;margin:-12px -12px 8px;border-radius:4px 4px 0 0;font-weight:700">
            ${parcelGeo.ulpin || parcelGeo.parcel_id}
          </div>
          <b>Survey No:</b> ${parcelGeo.survey_number || "—"}<br/>
          <b>Status:</b> ${parcelGeo.status || "—"}
        </div>
      `).openPopup();
    }
  };

  return (
    <div style={{ display: "flex", flexDirection: "column", height: "100vh", fontFamily: "sans-serif" }}>
      {/* Top bar */}
      <div style={{ background: "#1a365d", color: "#fff", padding: "0.6rem 1.5rem", display: "flex", alignItems: "center", gap: "1rem", flexShrink: 0, zIndex: 1000 }}>
        <span style={{ fontWeight: 800, fontSize: "1.1rem", cursor: "pointer" }} onClick={() => navigate("/")}>🌾 BHU-SETU</span>
        <span style={{ color: "#93c5fd", fontSize: "0.8rem" }}>Public Land Map</span>

        {/* Search */}
        <div style={{ position: "relative", flex: 1, maxWidth: 500, marginLeft: "auto" }}>
          <div style={{ display: "flex", gap: "0.4rem" }}>
            <input
              style={{ flex: 1, padding: "0.4rem 0.75rem", borderRadius: 6, border: "none", fontSize: "0.875rem" }}
              placeholder="Search ULPIN, Khasra, Village…"
              value={searchQuery}
              onChange={handleSearchInput}
              onKeyDown={e => e.key === "Enter" && searchResults.length > 0 && handleSelect(searchResults[0])}
            />
            {locating && <span style={{ color: "#93c5fd", fontSize: "0.8rem", alignSelf: "center", whiteSpace: "nowrap" }}>Locating…</span>}
          </div>
          {searchResults.length > 0 && (
            <div style={{ position: "absolute", top: "calc(100%+4px)", left: 0, right: 0, background: "#fff", borderRadius: 8, boxShadow: "0 4px 16px rgba(0,0,0,0.15)", zIndex: 2000, overflow: "hidden", marginTop: 4 }}>
              {searchResults.map(r => (
                <div key={r._id} style={{ padding: "8px 12px", cursor: "pointer", borderBottom: "1px solid #f3f4f6" }}
                  onMouseDown={() => handleSelect(r)}>
                  <span style={{ fontWeight: 700, fontSize: "0.85rem", color: "#1a365d" }}>{r.ulpin || r.parcel_id}</span>
                  <span style={{ color: "#6b7280", fontSize: "0.75rem", marginLeft: 8 }}>Survey: {r.survey_number} · {r.village_name}</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <button style={{ padding: "0.4rem 0.9rem", background: "#2563eb", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontSize: "0.8rem", fontWeight: 600 }}
          onClick={() => navigate("/login")}>Login →</button>
        <button style={{ padding: "0.4rem 0.9rem", background: "rgba(255,255,255,0.1)", color: "#fff", border: "1px solid rgba(255,255,255,0.3)", borderRadius: 6, cursor: "pointer", fontSize: "0.8rem" }}
          onClick={() => navigate("/")}>← Home</button>
      </div>

      {/* Error */}
      {locateError && (
        <div style={{ background: "#fef2f2", borderBottom: "1px solid #fca5a5", color: "#dc2626", padding: "8px 1.5rem", fontSize: "0.875rem", display: "flex", justifyContent: "space-between" }}>
          ⚠ {locateError}
          <button style={{ background: "none", border: "none", cursor: "pointer", color: "#dc2626" }} onClick={() => setLocateError("")}>✕</button>
        </div>
      )}

      {/* Map */}
      <div style={{ flex: 1, position: "relative" }}>
        {locating && (
          <div style={{ position: "absolute", top: 12, left: "50%", transform: "translateX(-50%)", zIndex: 1000, background: "#1a365d", color: "#fff", padding: "5px 16px", borderRadius: 20, fontSize: "0.8rem" }}>
            🔍 Locating parcel…
          </div>
        )}
        <MapContainer center={[30.75, 76.35]} zoom={9} style={{ height: "100%", width: "100%" }}>
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
          />

          <MapFlyTo boundsData={parcelGeo} />

          {parcelGeo?.geometry && (
            <GeoJSON
              key={parcelGeo._id}
              data={parcelGeo.geometry}
              style={featureStyle}
              onEachFeature={onEachFeature}
            />
          )}

          {parcelGeo?.centroid && (
            <Marker position={[parcelGeo.centroid[1], parcelGeo.centroid[0]]}>
              <Popup>
                <div style={{ fontFamily: "sans-serif", fontSize: "0.85rem" }}>
                  <b>{parcelGeo.ulpin || parcelGeo.parcel_id}</b><br />
                  Survey: {parcelGeo.survey_number}
                  <br />
                  <Link to="/login" style={{ color: "#1a365d" }}>Login for full details →</Link>
                </div>
              </Popup>
            </Marker>
          )}
        </MapContainer>

        {/* Info panel */}
        {parcelGeo && parcelGeo.has_geometry && (
          <div style={{ position: "absolute", top: 12, right: 12, zIndex: 1000, background: "#fff", borderRadius: 10, padding: "1rem", boxShadow: "0 2px 12px rgba(0,0,0,0.15)", minWidth: 220, maxWidth: 280 }}>
            <div style={{ fontWeight: 800, fontSize: "0.9rem", color: "#1a365d", marginBottom: "0.4rem" }}>{parcelGeo.ulpin}</div>
            <div style={{ fontSize: "0.8rem", color: "#6b7280", marginBottom: "0.5rem" }}>{parcelGeo.parcel_id}</div>
            <table style={{ width: "100%", fontSize: "0.78rem", borderCollapse: "collapse" }}>
              <tbody>
                <tr><td style={{ color: "#9ca3af", paddingRight: 8 }}>Survey No.</td><td>{parcelGeo.survey_number}</td></tr>
                <tr><td style={{ color: "#9ca3af", paddingRight: 8 }}>Status</td><td>{parcelGeo.status}</td></tr>
              </tbody>
            </table>
            <div style={{ background: "#fef3c7", borderRadius: 6, padding: "5px 8px", fontSize: "0.73rem", color: "#92400e", marginTop: "0.5rem" }}>
              Public view only. <Link to="/login" style={{ color: "#92400e", fontWeight: 700 }}>Login</Link> for full details.
            </div>
          </div>
        )}

        {/* Legend */}
        <div style={{ position: "absolute", bottom: 30, left: 10, zIndex: 1000, background: "rgba(255,255,255,0.93)", borderRadius: 8, padding: "8px 12px", fontSize: "0.75rem", boxShadow: "0 1px 6px rgba(0,0,0,0.12)" }}>
          <div style={{ fontWeight: 600, marginBottom: 4 }}>Highlighted Parcel</div>
          <div style={{ display: "flex", alignItems: "center", gap: 6 }}>
            <span style={{ width: 12, height: 12, background: "#3b82f6", borderRadius: 2, display: "inline-block" }} />
            Selected Parcel
          </div>
          <div style={{ marginTop: 6, color: "#9ca3af", fontSize: "0.7rem" }}>Search or click parcel above to locate</div>
        </div>
      </div>
    </div>
  );
}
