import client from "./client";

export const listDisputes = (params) => client.get("/disputes/", { params });
export const getDispute = (id) => client.get(`/disputes/${id}/`);
export const fileDispute = (data) => client.post("/disputes/", data);
export const updateDispute = (id, data) => client.patch(`/disputes/${id}/`, data);
export const getDisputeHistory = (id) => client.get(`/disputes/${id}/history/`);
export const getDisputeTypes = () => client.get("/disputes/types/");
