import client from "./client";

// ── List / upload ─────────────────────────────────────────────────────────────
export const listDocuments = (params) =>
  client.get("/documents/", { params });

export const uploadDocument = (formData) =>
  client.post("/documents/", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });

// ── Detail ────────────────────────────────────────────────────────────────────
export const getDocument = (id) =>
  client.get(`/documents/${id}/`);

export const deleteDocument = (id) =>
  client.delete(`/documents/${id}/`);

// ── Download — returns the file blob ─────────────────────────────────────────
export const downloadDocument = (id) =>
  client.get(`/documents/${id}/download/`, { responseType: "blob" });

// ── Verification workflow ─────────────────────────────────────────────────────
export const approveDocument = (id) =>
  client.post(`/documents/${id}/approve/`);

export const rejectDocument = (id, rejection_reason) =>
  client.post(`/documents/${id}/reject/`, { rejection_reason });

// legacy
export const verifyDocument = (id) =>
  client.post(`/documents/${id}/verify/`);

// ── Stats ─────────────────────────────────────────────────────────────────────
export const getDocumentStats = () =>
  client.get("/documents/stats/");

// ── Citizen: parcels they own ─────────────────────────────────────────────────
export const getMyParcels = () =>
  client.get("/documents/my-parcels/");
