import client from "./client";

export const listAssignments = (params) =>
  client.get("/surveys/assignments/", { params });

export const createAssignment = (data) =>
  client.post("/surveys/assignments/", data);

export const listSurveyRecords = (params) =>
  client.get("/surveys/records/", { params });

export const getSurveyRecord = (id) => client.get(`/surveys/records/${id}/`);

export const submitSurvey = (data) => client.post("/surveys/records/", data);

export const approveSurvey = (id) =>
  client.post(`/surveys/records/${id}/approve/`);
