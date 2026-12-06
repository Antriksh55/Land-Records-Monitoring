import client from "./client";

export const getDashboardSummary    = ()         => client.get("/analytics/dashboard/");
export const getParcelStatusDist    = ()         => client.get("/analytics/parcel-status/");
export const getParcelsByLandUse    = ()         => client.get("/analytics/parcels-by-land-use/");
export const getMutationsOverTime   = (days=30)  => client.get("/analytics/mutations-over-time/", { params: { days } });
export const getDisputesByType      = ()         => client.get("/analytics/disputes-by-type/");
export const getAreaByVillage       = ()         => client.get("/analytics/area-by-village/");
export const getParcelsByState      = ()         => client.get("/analytics/parcels-by-state/");
export const getAuditLogSummary     = (days=7)   => client.get("/analytics/audit-log-summary/", { params: { days } });

// Oversight (admin only)
export const getOversightSummary    = ()         => client.get("/analytics/oversight/");
export const getSecurityAlerts      = (resolved=false, page=1) =>
  client.get("/analytics/security-alerts/", { params: { resolved, page } });
export const getFullAuditLog        = (params)   => client.get("/analytics/oversight/audit-log/", { params });

// Notifications
export const getNotifications       = (unreadOnly=false) =>
  client.get("/analytics/notifications/", { params: { unread_only: unreadOnly } });
export const markNotificationRead   = (id)       => client.post(`/analytics/notifications/${id}/read/`);
