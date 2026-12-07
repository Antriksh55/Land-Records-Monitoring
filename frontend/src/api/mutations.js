import client from "./client";

export const listMutations = (params) =>
  client.get("/mutations/", { params });

export const getMutation = (id) => client.get(`/mutations/${id}/`);

export const submitMutation = (data) => client.post("/mutations/", data);

export const reviewMutation = (id, status, remarks) =>
  client.patch(`/mutations/${id}/`, { status, remarks });

export const getMutationHistory = (id) =>
  client.get(`/mutations/${id}/history/`);

export const getMutationTypes = () => client.get("/mutations/types/");

export const requestDocument = (id, data) =>
  client.post(`/mutations/${id}/request-document/`, data);

export const respondDocument = (id, requestIndex, formData) => {
  if (formData && !formData.get?.("request_index")) formData.append("request_index", requestIndex);
  return client.post(`/mutations/${id}/respond-document/`, formData, {
    headers: { "Content-Type": "multipart/form-data" },
  });
};
