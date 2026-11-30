import client from "./client";

export const listDocuments = (params) => client.get("/documents/", { params });

export const uploadDocument = (formData) =>
  client.post("/documents/", formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });

export const getDocument = (id) => client.get(`/documents/${id}/`);
export const verifyDocument = (id) => client.post(`/documents/${id}/verify/`);
export const deleteDocument = (id) => client.delete(`/documents/${id}/`);
