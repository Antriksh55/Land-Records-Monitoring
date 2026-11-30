import client from "./client";

export const listMutations = (params) =>
  client.get("/mutations/", { params });

export const getMutation = (id) => client.get(`/mutations/${id}/`);

export const submitMutation = (data) => client.post("/mutations/", data);

export const reviewMutation = (id, status, remarks) =>
  client.patch(`/mutations/${id}/`, { status, remarks });

export const getMutationHistory = (id) =>
  client.get(`/mutations/${id}/history/`);
