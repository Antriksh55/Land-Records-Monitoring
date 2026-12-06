/**
 * Public API client — no authentication required.
 * Uses plain axios (not the authenticated client).
 */
import axios from "axios";

const pub = axios.create({ baseURL: "/api/public" });

export const publicSearch = (params) =>
  pub.get("/parcels/search/", { params });

export const publicParcelDetail = (identifier) =>
  pub.get(`/parcels/${encodeURIComponent(identifier)}/`);

export const publicParcelGeometry = (identifier) =>
  pub.get(`/parcels/${encodeURIComponent(identifier)}/geometry/`);

export const publicStats = () =>
  pub.get("/stats/");
