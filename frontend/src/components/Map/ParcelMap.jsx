/**
 * ParcelMap — displays all parcel polygons and supports programmatic
 * "locate & highlight" for the interactive parcel locator feature.
 *
 * Props:
 *   onParcelClick(properties)   – called when user clicks a polygon
 *   highlightParcelId           – _id or parcel_id to highlight
 *   highlightData               – full location data from getParcelLocation()
 *   villageId                   – optional filter
 */
import React, {
  useEffect, useState, useCallback, useRef,
} from "react";
import { useNavigate } from "react-router-dom";
import {
  MapContainer, TileLayer, GeoJSON, useMap, Marker, Popup,
} from "react-leaflet";
import L from "leaflet";
import { getFeatureCollection } from "../../api/parcels";

// Fix default Leaflet marker icon (webpack asset issue)
delete L.Icon.Default.prototype._getIconUrl;
L.Icon.Default.mergeOptions({
  iconRetinaUrl: "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon-2x.png",
  iconUrl:       "https://unpkg.com/leaflet@1.9.4/dist/images/marker-icon.png",
  shadowUrl:     "https://unpkg.com/leaflet@1.9.4/dist/images/marker-shadow.png",
});

const STATUS_COLORS = {
  active:         "#2d6a4f",
  disputed:       "#e53e3e",
  under_mutation: "#d97706",
  cancelled:      "#9ca3af",
};

const HIGHLIGHT_STYLE = {
  color:       "#1a56db",
  fillColor:   "#3b82f6",
  fillOpacity: 0.45,
  weight:      4,
};

function defaultStyle(feature) {
  const status = feature.properties?.status || "active";
  return {
    color:       STATUS_COLORS[status] || "#1a365d",
    fillColor:   STATUS_COLORS[status] || "#1a365d",
    fillOpacity: 0.25,
    weight:      2,
  };
}

// ── Inner component that has access to the Leaflet map instance ────────────────
function MapController({ highlightData, onMapReady }) {
  const map = useMap();

  useEffect(() => {
    if (onMapReady) onMapReady(map);
  }, [map]);

  useEffect(() => {
    if (!highlightData || !highlightData.bounds) return;
    // bounds is [[lat,lon],[lat,lon]] — already in Leaflet order
    map.fitBounds(highlightData.bounds, { padding: [60, 60], maxZoom: 17 });
  }, [highlightData]);

  return null;
}

// ── Main component ────────────────────────────────────────────────────────────
export default function ParcelMap({
  villageId,
  onParcelClick,
  highlightParcelId,
  highlightData,
}) {
  const [featureCollection, setFeatureCollection] = useState(null);
  const [loading, setLoading] = useState(false);
  const [bbox, setBbox] = useState(null);
  const layerRefs = useRef({});         // parcel _id → Leaflet layer
  const prevHighlight = useRef(null);   // previously highlighted layer

  // ── Load feature collection ──────────────────────────────────────────────
  const fetchParcels = useCallback(async () => {
    setLoading(true);
    try {
      const params = {};
      if (villageId) params.village_id = villageId;
      // Only pass bbox when we're not showing a specific highlighted parcel
      // (avoid filtering it out when we zoom to it)
      if (bbox && !highlightParcelId) params.bbox = bbox.join(",");
      const res = await getFeatureCollection(params);
      setFeatureCollection(res.data.data);
    } catch (err) {
      console.error("Failed to fetch parcels:", err);
    } finally {
      setLoading(false);
    }
  }, [villageId, bbox, highlightParcelId]);

  useEffect(() => { fetchParcels(); }, [fetchParcels]);

  // ── Highlight management ──────────────────────────────────────────────────
  useEffect(() => {
    // Reset previously highlighted layer
    if (prevHighlight.current) {
      const prev = prevHighlight.current;
      const feature = prev.feature;
      if (feature) {
        const status = feature.properties?.status || "active";
        prev.setStyle({
          color:       STATUS_COLORS[status] || "#1a365d",
          fillColor:   STATUS_COLORS[status] || "#1a365d",
          fillOpacity: 0.25,
          weight:      2,
        });
      }
      prevHighlight.current = null;
    }

    if (!highlightParcelId) return;

    // Find and highlight the new layer
    const layer = layerRefs.current[highlightParcelId];
    if (layer) {
      layer.setStyle(HIGHLIGHT_STYLE);
      layer.bringToFront();
      layer.openPopup();
      prevHighlight.current = layer;
    }
  }, [highlightParcelId, featureCollection]);

  // ── onEachFeature ─────────────────────────────────────────────────────────
  const onEachFeature = useCallback((feature, layer) => {
    const p = feature.properties;
    const pid = p._id || p.parcel_id;

    // Store layer reference for programmatic highlight
    if (p._id) layerRefs.current[p._id] = layer;
    if (p.parcel_id) layerRefs.current[p.parcel_id] = layer;

    const areaHa = p.area_sqm ? (p.area_sqm / 10000).toFixed(4) : "N/A";
    layer.bindPopup(`
      <div style="min-width:200px;font-family:sans-serif">
        <div style="background:#1a365d;color:#fff;padding:6px 10px;margin:-12px -12px 10px;border-radius:4px 4px 0 0;font-weight:700">
          ${p.parcel_id || "Parcel"}
        </div>
        <table style="width:100%;border-collapse:collapse;font-size:0.82rem">
          <tr><td style="color:#6b7280;padding:2px 0;padding-right:8px">Survey No</td><td><b>${p.survey_number || "—"}</b></td></tr>
          <tr><td style="color:#6b7280;padding:2px 0;padding-right:8px">Status</td><td><span style="background:${STATUS_COLORS[p.status]||"#6b7280"};color:#fff;padding:1px 7px;border-radius:10px;font-size:0.75rem">${p.status || "—"}</span></td></tr>
          <tr><td style="color:#6b7280;padding:2px 0;padding-right:8px">Area</td><td>${areaHa} ha</td></tr>
          <tr><td style="color:#6b7280;padding:2px 0;padding-right:8px">Land Use</td><td>${p.land_use_code || "—"}</td></tr>
        </table>
        <a data-spa-nav href="/parcels/${p._id}" style="display:inline-block;margin-top:8px;background:#1a365d;color:#fff;padding:4px 10px;border-radius:4px;text-decoration:none;font-size:0.8rem;cursor:pointer">
          View Full Details →
        </a>
      </div>
    `, { maxWidth: 280 });

    layer.on("click", () => {
      if (onParcelClick) onParcelClick({ ...feature.properties });
    });
    layer.on("mouseover", (e) => {
      if (highlightParcelId && (p._id === highlightParcelId || p.parcel_id === highlightParcelId)) return;
      layer.setStyle({ fillOpacity: 0.55, weight: 3 });
    });
    layer.on("mouseout", () => {
      if (highlightParcelId && (p._id === highlightParcelId || p.parcel_id === highlightParcelId)) return;
      const status = p.status || "active";
      layer.setStyle({
        color: STATUS_COLORS[status] || "#1a365d",
        fillColor: STATUS_COLORS[status] || "#1a365d",
        fillOpacity: 0.25,
        weight: 2,
      });
    });
  }, [onParcelClick, highlightParcelId]);

  const navigate = useNavigate();

  // ── SPA navigation for anchors inside Leaflet popups (raw HTML) ─────────
  // Leaflet renders popup HTML outside React's declarative tree, so we
  // intercept clicks on [data-spa-nav] links via event delegation.
  const handlePopupNav = useCallback((e) => {
    const anchor = e.target.closest && e.target.closest("a[data-spa-nav]");
    if (anchor) {
      e.preventDefault();
      navigate(anchor.getAttribute("href"));
    }
  }, [navigate]);

  return (
    <div style={{ position: "relative" }} onClick={handlePopupNav}>
      {loading && <div style={styles.loadingBadge}>Loading parcels…</div>}

      <MapContainer
        center={[30.75, 76.35]}
        zoom={10}
        style={{ height: "75vh", width: "100%", borderRadius: 8 }}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />

        <MapController highlightData={highlightData} />

        {featureCollection && (
          <GeoJSON
            key={JSON.stringify(featureCollection)}
            data={featureCollection}
            style={defaultStyle}
            onEachFeature={onEachFeature}
          />
        )}

        {/* Centroid marker for highlighted parcel */}
        {highlightData?.centroid && highlightData?.has_geometry && (
          <Marker position={[highlightData.centroid[1], highlightData.centroid[0]]}>
            <Popup>
              <div style={{ fontFamily: "sans-serif", fontSize: "0.85rem" }}>
                <b>{highlightData.parcel_id}</b><br />
                Survey: {highlightData.survey_number}<br />
                Village: {highlightData.village_name}<br />
                District: {highlightData.district_name}
              </div>
            </Popup>
          </Marker>
        )}
      </MapContainer>

      {/* Legend */}
      <div style={styles.legend}>
        {Object.entries(STATUS_COLORS).map(([status, color]) => (
          <div key={status} style={styles.legendItem}>
            <span style={{ ...styles.dot, background: color }} />
            {status.replace(/_/g, " ")}
          </div>
        ))}
        <div style={styles.legendItem}>
          <span style={{ ...styles.dot, background: "#1a56db" }} />
          selected
        </div>
      </div>
    </div>
  );
}

const styles = {
  loadingBadge: {
    position: "absolute", top: 12, left: "50%", transform: "translateX(-50%)",
    zIndex: 1000, background: "#1a365d", color: "#fff",
    padding: "4px 14px", borderRadius: 20, fontSize: "0.8rem",
  },
  legend: {
    position: "absolute", bottom: 30, right: 10, zIndex: 1000,
    background: "rgba(255,255,255,0.93)", padding: "8px 12px",
    borderRadius: 6, boxShadow: "0 1px 6px rgba(0,0,0,0.15)",
  },
  legendItem: {
    display: "flex", alignItems: "center", gap: 6,
    fontSize: "0.78rem", marginBottom: 4, textTransform: "capitalize",
  },
  dot: { width: 12, height: 12, borderRadius: 2, flexShrink: 0 },
};
