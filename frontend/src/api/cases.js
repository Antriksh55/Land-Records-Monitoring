import client from "./client";

// RO Dashboard Stats
export const getROStats = () =>
  client.get("/cases/ro-stats/");

// Mutation enriched detail for officer
export const getMutationOfficerDetail = (id) =>
  client.get(`/cases/mutation/${id}/detail/`);

// Dispute enriched detail for officer
export const getDisputeOfficerDetail = (id) =>
  client.get(`/cases/dispute/${id}/detail/`);

// Case messaging
export const getCaseMessages = (appType, appId) =>
  client.get(`/cases/${appType}/${appId}/messages/`);

export const sendCaseMessage = (appType, appId, data) =>
  client.post(`/cases/${appType}/${appId}/messages/`, data);

// Officer remarks
export const getCaseRemarks = (appType, appId) =>
  client.get(`/cases/${appType}/${appId}/remarks/`);

export const addCaseRemark = (appType, appId, data) =>
  client.post(`/cases/${appType}/${appId}/remarks/`, data);

// Escalate to DC
export const escalateToCollector = (appType, appId, data) =>
  client.post(`/cases/${appType}/${appId}/escalate/`, data);

// Survey record enriched detail
export const getSurveyDetail = (id) =>
  client.get(`/cases/survey/${id}/detail/`);

// DC escalated cases
export const getDCEscalatedCases = () =>
  client.get("/cases/escalated/");

// Govt land record search (demo)
export const searchGovtLandRecord = (params) =>
  client.get("/cases/govt-land-record/", { params });
