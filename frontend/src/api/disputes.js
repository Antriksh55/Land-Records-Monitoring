import client from "./client";

export const listDisputes = (params) => client.get("/disputes/", { params });
export const getDispute = (id) => client.get(`/disputes/${id}/`);
export const fileDispute = (data) => client.post("/disputes/", data);
export const updateDispute = (id, data) => client.patch(`/disputes/${id}/`, data);
export const getDisputeHistory = (id) => client.get(`/disputes/${id}/history/`);
export const getDisputeTypes = () => client.get("/disputes/types/");

export const requestDocumentDispute = (id, data) =>
  client.post(`/disputes/${id}/request-document/`, data);

export const respondDocumentDispute = (id, requestIndex, formData) => {
  if (formData && !formData.get?.("request_index")) formData.append("request_index", requestIndex);
  return client.post(`/disputes/${id}/respond-document/`, formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
};
