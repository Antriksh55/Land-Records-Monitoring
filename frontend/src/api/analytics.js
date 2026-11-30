import client from "./client";

export const getDashboardSummary = () => client.get("/analytics/dashboard/");
export const getParcelStatusDist = () => client.get("/analytics/parcel-status/");
export const getParcelsByLandUse = () => client.get("/analytics/parcels-by-land-use/");
export const getMutationsOverTime = (days = 30) =>
  client.get("/analytics/mutations-over-time/", { params: { days } });
export const getNotifications = (unreadOnly = false) =>
  client.get("/analytics/notifications/", { params: { unread_only: unreadOnly } });
export const markNotificationRead = (id) =>
  client.post(`/analytics/notifications/${id}/read/`);
