import client from "./client";

export const listParcels = (params) =>
  client.get("/land-records/parcels/", { params });

export const getParcel = (parcelId) =>
  client.get(`/land-records/parcels/${parcelId}/`);

export const createParcel = (data) =>
  client.post("/land-records/parcels/", data);

export const updateParcel = (parcelId, data) =>
  client.patch(`/land-records/parcels/${parcelId}/`, data);

export const listStates = () => client.get("/land-records/states/");

export const listDistricts = (stateId) =>
  client.get("/land-records/districts/", { params: { state_id: stateId } });

export const listBlocks = (districtId) =>
  client.get("/land-records/blocks/", { params: { district_id: districtId } });

export const listVillages = (blockId) =>
  client.get("/land-records/villages/", { params: { block_id: blockId } });

export const getFeatureCollection = (params) =>
  client.get("/gis/feature-collection/", { params });

export const checkOverlap = (geometry, excludeParcelId, villageId) =>
  client.post("/gis/overlap-check/", {
    geometry,
    exclude_parcel_id: excludeParcelId,
    village_id: villageId,
  });

export const calculateArea = (geometry) =>
  client.post("/gis/calculate-area/", { geometry });

export const getParcelsNear = (lon, lat, maxDistance) =>
  client.get("/gis/parcels-near/", { params: { lon, lat, max_distance: maxDistance } });

// ── Interactive parcel location ───────────────────────────────────────────────

/**
 * Fetch full geometry + enriched metadata for a single parcel.
 * Returns centroid [lon,lat], Leaflet bounds [[lat,lon],[lat,lon]],
 * village name, district name, owner name, geometry validity.
 */
export const getParcelLocation = (parcelId) =>
  client.get(`/gis/parcel-location/${parcelId}/`);

/**
 * Search parcels by parcel_id, survey_number, or village name.
 * Returns lightweight list for the map search box.
 */
export const searchParcelsGIS = (q) =>
  client.get("/gis/parcel-search/", { params: { q } });
