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
