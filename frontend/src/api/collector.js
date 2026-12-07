import client from "./client";

// ── DC escalation queue ──────────────────────────────────────────────────────
export const getCollectorEscalations = (params) =>
  client.get("/cases/collector/escalations/", { params });

export const getCollectorEscalation = (escId) =>
  client.get(`/cases/collector/escalations/${escId}/`);

export const collectorAction = (escId, data) =>
  client.post(`/cases/collector/escalations/${escId}/action/`, data);

// ── DC overview summary ──────────────────────────────────────────────────────
export const getCollectorSummary = () =>
  client.get("/cases/collector/summary/");

// ── Officer monitoring ───────────────────────────────────────────────────────
export const getCollectorOfficers = () =>
  client.get("/cases/collector/officers/");

// ── District analytics ───────────────────────────────────────────────────────
export const getCollectorAnalytics = (params) =>
  client.get("/cases/collector/analytics/", { params });

// ── Escalation categories (static list) ─────────────────────────────────────
export const ESCALATION_CATEGORIES = [
  "conflicting_ownership_records",
  "multiple_ownership_claims",
  "complex_inheritance_succession",
  "conflicting_registered_transactions",
  "suspected_fraudulent_documentation",
  "serious_land_record_discrepancies",
  "boundary_dispute_higher_intervention",
  "inconclusive_field_survey",
  "government_land_competent_authority",
  "repeated_objections",
  "exceeds_officer_delegated_authority",
  "unresolved_investigation",
  "other",
];
