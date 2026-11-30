/**
 * ParcelMap — displays land parcel GeoJSON polygons on a Leaflet map.
 *
 * Data flow:
 *   React → Axios → Django REST → GIS Service → PyMongo → MongoDB
 *   → GeoJSON FeatureCollection → React Leaflet → rendered polygons
 */
import React, { useEffect, useState, useCallback } from "react";
import {
  MapContainer,
  TileLayer,
  GeoJSON,
  useMapEvents,
  Popup,
} from "react-leaflet";
import { getFeatureCollection, checkOverlap } from "../../api/parcels";

const STATUS_COLORS = {
  active: "#2d6a4f",
  disputed: "#e53e3e",
  under_mutation: "#d97706",
  cancelled: "#9ca3af",
};

function getStyle(feature) {
  const status = feature.properties?.status || "active";
  return {
    color: STATUS_COLORS[status] || "#1a365d",
    fillColor: STATUS_COLORS[status] || "#1a365d",
    fillOpacity: 0.3,
    weight: 2,
  };
}

function BoundsWatcher({ onBoundsChange }) {
  useMapEvents({
    moveend: (e) => {
      const b = e.target.getBounds();
      onBoundsChange([
        b.getWest(),
        b.getSouth(),
        b.getEast(),
        b.getNorth(),
      ]);
    },
  });
  return null;
}

export default function ParcelMap({ villageId, onParcelClick }) {
  const [featureCollection, setFeatureCollection] = useState(null);
  const [loading, setLoading] = useState(false);
  const [bbox, setBbox] = useState(null);

  const fetchParcels = useCallback(async () => {
    setLoading(true);
    try {
      const params = {};
      if (villageId) params.village_id = villageId;
      if (bbox) params.bbox = bbox.join(",");
      const res = await getFeatureCollection(params);
      setFeatureCollection(res.data.data);
    } catch (err) {
      console.error("Failed to fetch parcels:", err);
    } finally {
      setLoading(false);
    }
  }, [villageId, bbox]);

  useEffect(() => {
    fetchParcels();
  }, [fetchParcels]);

  const onEachFeature = (feature, layer) => {
    const p = feature.properties;
    layer.bindPopup(`
      <strong>Parcel ID:</strong> ${p.parcel_id || "N/A"}<br/>
      <strong>Survey No:</strong> ${p.survey_number || "N/A"}<br/>
      <strong>Status:</strong> ${p.status || "N/A"}<br/>
      <strong>Area:</strong> ${p.area_sqm ? (p.area_sqm / 10000).toFixed(4) + " ha" : "N/A"}
    `);
    layer.on("click", () => {
      if (onParcelClick) onParcelClick(feature.properties);
    });
    layer.on("mouseover", () => {
      layer.setStyle({ fillOpacity: 0.6 });
    });
    layer.on("mouseout", () => {
      layer.setStyle({ fillOpacity: 0.3 });
    });
  };

  return (
    <div style={{ position: "relative" }}>
      {loading && (
        <div style={styles.loadingBadge}>Loading parcels…</div>
      )}
      <MapContainer
        center={[20.5937, 78.9629]}
        zoom={6}
        style={{ height: "75vh", width: "100%", borderRadius: 8 }}
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <BoundsWatcher onBoundsChange={setBbox} />
        {featureCollection && (
          <GeoJSON
            key={JSON.stringify(featureCollection)}
            data={featureCollection}
            style={getStyle}
            onEachFeature={onEachFeature}
          />
        )}
      </MapContainer>
      <div style={styles.legend}>
        {Object.entries(STATUS_COLORS).map(([status, color]) => (
          <div key={status} style={styles.legendItem}>
            <span style={{ ...styles.legendDot, background: color }} />
            {status.replace("_", " ")}
          </div>
        ))}
      </div>
    </div>
  );
}

const styles = {
  loadingBadge: {
    position: "absolute",
    top: 12,
    left: "50%",
    transform: "translateX(-50%)",
    zIndex: 1000,
    background: "#1a365d",
    color: "#fff",
    padding: "4px 14px",
    borderRadius: 20,
    fontSize: "0.8rem",
  },
  legend: {
    position: "absolute",
    bottom: 30,
    right: 10,
    zIndex: 1000,
    background: "rgba(255,255,255,0.9)",
    padding: "8px 12px",
    borderRadius: 6,
    boxShadow: "0 1px 6px rgba(0,0,0,0.15)",
  },
  legendItem: {
    display: "flex",
    alignItems: "center",
    gap: 6,
    fontSize: "0.8rem",
    marginBottom: 4,
    textTransform: "capitalize",
  },
  legendDot: { width: 12, height: 12, borderRadius: 2, display: "inline-block" },
};
