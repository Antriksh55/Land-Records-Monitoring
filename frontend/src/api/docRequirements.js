import client from "./client";

export const getDocRequirements = (service, subtype, state = "") =>
  client.get("/core/doc-requirements/", { params: { service, subtype, state } });
