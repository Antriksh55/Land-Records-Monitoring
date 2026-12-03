/**
 * TrackRequestPage — public request tracking page.
 * No login required. Requires tracking_id + phone last-4 for verification.
 */
import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import axios from "axios";

const pub = axios.create({ baseURL: "/api/public" });

const STATUS_COLORS = {
  pending:     { bg: "#fef3c7", text: "#92400e", dot: "#d97706" },
  under_review:{ bg: "#dbeafe", text: "#1e40af", dot: "#3b82f6" },
  open:        { bg: "#fef9c3", text: "#854d0e", dot: "#ca8a04" },
  under_investigation: { bg: "#ede9fe", text: "#5b21b6", dot: "#7c3aed" },
  approved:    { bg: "#dcfce7", text: "#166534", dot: "#22c55e" },
  rejected:    { bg: "#fee2e2", text: "#991b1b", dot: "#ef4444" },
  resolved:    { bg: "#ecfdf5", text: "#065f46", dot: "#10b981" },
  closed:      { bg: "#f3f4f6", text: "#374151", dot: "#6b7280" },
  withdrawn:   { bg: "#f3f4f6", text: "#6b7280", dot: "#9ca3af" },
};

function StatusBadge({ status }) {
  const s = STATUS_COLORS[status] || STATUS_COLORS.pending;
  const label = status?.replace(/_/g, " ").replace(/\b\w/g, c => c.toUpperCase()) || "Unknown";
  return (
    <span style={{ background: s.bg, color: s.text, padding: "4px 14px", borderRadius: 20, fontSize: "0.85rem", fontWeight: 700 }}>
      <span style={{ width: 8, height: 8, borderRadius: "50%", background: s.dot, display: "inline-block", marginRight: 6, verticalAlign: "middle" }} />
      {label}
    </span>
  );
}

export default function TrackRequestPage() {
  const navigate = useNavigate();
  const [trackingId, setTrackingId] = useState("");
  const [verifyCode, setVerifyCode] = useState("");
  const [loading,    setLoading]    = useState(false);
  const [result,     setResult]     = useState(null);
  const [error,      setError]      = useState("");
  const [copied,     setCopied]     = useState(false);

  const handleTrack = async (e) => {
    e.preventDefault();
    setError(""); setResult(null);
    if (!trackingId.trim()) { setError("Enter your Tracking ID."); return; }
    if (!verifyCode.trim()) { setError("Enter your verification code (last 4 digits of registered phone)."); return; }
    setLoading(true);
    try {
      const r = await pub.get("/track/", {
        params: { id: trackingId.trim(), verify: verifyCode.trim() }
      });
      setResult(r.data.data);
    } catch (err) {
      setError(err.response?.data?.message || "Request not found. Check your Tracking ID and verification code.");
    } finally {
      setLoading(false);
    }
  };

  const handleCopy = () => {
    if (result?.tracking_id) {
      navigator.clipboard.writeText(result.tracking_id);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    }
  };

  return (
    <div style={S.root}>
      {/* Nav */}
      <nav style={S.nav}>
        <span style={S.brand} onClick={() => navigate("/")}>🌾 BHU-SETU</span>
        <div style={{ display: "flex", gap: "0.75rem" }}>
          <button style={S.navBtn} onClick={() => navigate("/")}>← Home</button>
          <button style={S.navBtnPrimary} onClick={() => navigate("/login")}>Login</button>
        </div>
      </nav>

      <div style={S.page}>
        <div style={S.container}>
          {/* Header */}
          <div style={S.header}>
            <div style={S.icon}>📋</div>
            <h1 style={S.title}>Track Your Request</h1>
            <p style={S.subtitle}>
              Enter your Tracking ID and verification code to check the status of your
              land governance request.
            </p>
          </div>

          {/* Search form */}
          <div style={S.card}>
            <form onSubmit={handleTrack}>
              <div style={S.fieldGroup}>
                <label style={S.label}>Tracking ID</label>
                <input
                  style={S.input}
                  value={trackingId}
                  onChange={e => setTrackingId(e.target.value.toUpperCase())}
                  placeholder="e.g. BHU-DSP-2026-00001"
                  autoFocus
                  spellCheck={false}
                />
                <p style={S.hint}>Format: BHU-DSP-YYYY-NNNNN (provided at submission)</p>
              </div>

              <div style={S.fieldGroup}>
                <label style={S.label}>Verification Code</label>
                <input
                  style={S.input}
                  value={verifyCode}
                  onChange={e => setVerifyCode(e.target.value)}
                  placeholder="Last 4 digits of your registered phone"
                  maxLength={4}
                  inputMode="numeric"
                />
                <p style={S.hint}>This prevents others from viewing your request details.</p>
              </div>

              {error && <div style={S.errorBox}>⚠ {error}</div>}

              <button type="submit" style={S.trackBtn} disabled={loading}>
                {loading ? "Searching…" : "🔍 Track Request"}
              </button>
            </form>
          </div>

          {/* Result */}
          {result && (
            <div style={S.resultCard}>
              {/* Top bar */}
              <div style={S.resultHeader}>
                <div>
                  <div style={S.resultTrackingId}>{result.tracking_id}</div>
                  <div style={S.resultType}>{result.request_type}</div>
                </div>
                <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
                  <StatusBadge status={result.current_status_raw} />
                  <button style={S.copyBtn} onClick={handleCopy}>
                    {copied ? "✓ Copied" : "📋 Copy ID"}
                  </button>
                </div>
              </div>

              {/* Key info */}
              <div style={S.infoGrid}>
                <InfoRow label="Request Type"  value={result.request_type} />
                <InfoRow label="Submitted On"  value={result.submitted_at ? new Date(result.submitted_at).toLocaleDateString("en-IN", { day: "2-digit", month: "long", year: "numeric" }) : "—"} />
                <InfoRow label="Current Status" value={result.current_status} bold />
                {result.parcel?.parcel_id && <InfoRow label="Parcel ID"    value={result.parcel.parcel_id} />}
                {result.parcel?.ulpin      && <InfoRow label="ULPIN"        value={result.parcel.ulpin} />}
                {result.parcel?.survey_number && <InfoRow label="Survey No." value={result.parcel.survey_number} />}
                {result.parcel?.village    && <InfoRow label="Village"      value={result.parcel.village} />}
              </div>

              {result.action_required && (
                <div style={S.actionBanner}>
                  ℹ Additional information may be required. Please log in to your account to respond.
                  <button style={S.loginCta} onClick={() => navigate("/login")}>Login to Respond →</button>
                </div>
              )}

              {result.public_remarks && (
                <div style={S.remarksBox}>
                  <strong>Public Remarks:</strong> {result.public_remarks}
                </div>
              )}

              {/* Timeline */}
              {result.timeline?.length > 0 && (
                <div style={S.timelineSection}>
                  <h3 style={S.timelineTitle}>Request Timeline</h3>
                  <div style={S.timeline}>
                    {result.timeline.map((t, i) => (
                      <div key={i} style={S.timelineItem}>
                        <div style={S.timelineDot} />
                        {i < result.timeline.length - 1 && <div style={S.timelineLine} />}
                        <div style={S.timelineContent}>
                          <div style={S.timelineStatus}>{t.status}</div>
                          <div style={S.timelineDate}>
                            {t.timestamp ? new Date(t.timestamp).toLocaleString("en-IN") : ""}
                          </div>
                          {t.public_remark && (
                            <div style={S.timelineRemark}>{t.public_remark}</div>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              <div style={S.disclaimer}>
                ⓘ Showing public information only. Sensitive details are protected.
                <button style={{ ...S.loginCta, marginLeft: "0.75rem" }} onClick={() => navigate("/login")}>
                  Login for full details →
                </button>
              </div>
            </div>
          )}

          {/* Help */}
          <div style={S.helpCard}>
            <h3 style={S.helpTitle}>Need Help?</h3>
            <div style={S.helpGrid}>
              {[
                ["📝", "New request?",    "Login or Register to submit disputes, mutations or other land requests."],
                ["🔑", "Forgot your ID?", "Your Tracking ID was shown on screen and saved in your account after submission."],
                ["📞", "Verification?",   "Use the last 4 digits of the phone number registered with BHU-SETU."],
              ].map(([icon, q, a]) => (
                <div key={q} style={S.helpItem}>
                  <span style={{ fontSize: "1.5rem" }}>{icon}</span>
                  <div>
                    <div style={{ fontWeight: 700, marginBottom: 2 }}>{q}</div>
                    <div style={{ color: "#6b7280", fontSize: "0.875rem" }}>{a}</div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

function InfoRow({ label, value, bold }) {
  return (
    <div style={{ padding: "0.4rem 0", borderBottom: "1px solid #f3f4f6", display: "flex", justifyContent: "space-between" }}>
      <span style={{ color: "#6b7280", fontSize: "0.875rem" }}>{label}</span>
      <span style={{ fontSize: "0.875rem", fontWeight: bold ? 700 : 400 }}>{value}</span>
    </div>
  );
}

const S = {
  root: { minHeight: "100vh", background: "#f8fafc", fontFamily: "-apple-system, sans-serif" },
  nav: { background: "#1a365d", padding: "0.75rem 2rem", display: "flex", justifyContent: "space-between", alignItems: "center" },
  brand: { color: "#fff", fontWeight: 800, fontSize: "1.2rem", cursor: "pointer" },
  navBtn: { padding: "0.4rem 0.9rem", background: "rgba(255,255,255,0.1)", color: "#fff", border: "1px solid rgba(255,255,255,0.3)", borderRadius: 6, cursor: "pointer", fontSize: "0.85rem" },
  navBtnPrimary: { padding: "0.4rem 0.9rem", background: "#2563eb", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontSize: "0.85rem", fontWeight: 600 },

  page: { padding: "2rem 1rem" },
  container: { maxWidth: 680, margin: "0 auto" },
  header: { textAlign: "center", marginBottom: "1.5rem" },
  icon: { fontSize: "3rem", marginBottom: "0.5rem" },
  title: { fontSize: "1.75rem", fontWeight: 800, color: "#1a365d", margin: "0 0 0.5rem" },
  subtitle: { color: "#6b7280", lineHeight: 1.5 },

  card: { background: "#fff", borderRadius: 12, padding: "1.75rem", boxShadow: "0 2px 12px rgba(0,0,0,0.08)", marginBottom: "1.25rem" },
  fieldGroup: { marginBottom: "1.25rem" },
  label: { display: "block", fontWeight: 600, fontSize: "0.875rem", color: "#374151", marginBottom: 6 },
  input: { width: "100%", padding: "0.65rem 1rem", border: "2px solid #e2e8f0", borderRadius: 8, fontSize: "1rem", boxSizing: "border-box", outline: "none", letterSpacing: 1 },
  hint: { color: "#9ca3af", fontSize: "0.75rem", marginTop: 4 },
  errorBox: { background: "#fef2f2", border: "1px solid #fca5a5", color: "#dc2626", borderRadius: 8, padding: "10px 14px", fontSize: "0.875rem", marginBottom: "1rem" },
  trackBtn: { width: "100%", padding: "0.75rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 8, fontSize: "1rem", fontWeight: 700, cursor: "pointer" },

  resultCard: { background: "#fff", borderRadius: 12, padding: "1.5rem", boxShadow: "0 2px 12px rgba(0,0,0,0.1)", marginBottom: "1.25rem", border: "2px solid #dbeafe" },
  resultHeader: { display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "1rem", flexWrap: "wrap", gap: "0.5rem" },
  resultTrackingId: { fontWeight: 800, fontSize: "1.2rem", color: "#1a365d", letterSpacing: 1 },
  resultType: { color: "#6b7280", fontSize: "0.85rem" },
  infoGrid: { marginBottom: "1rem" },
  copyBtn: { padding: "0.4rem 0.9rem", background: "#f1f5f9", color: "#374151", border: "1px solid #e2e8f0", borderRadius: 6, cursor: "pointer", fontSize: "0.8rem" },
  actionBanner: { background: "#eff6ff", border: "1px solid #bfdbfe", borderRadius: 8, padding: "10px 14px", fontSize: "0.875rem", color: "#1e40af", marginBottom: "1rem", display: "flex", alignItems: "center", justifyContent: "space-between", flexWrap: "wrap", gap: "0.5rem" },
  loginCta: { padding: "0.3rem 0.75rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 5, cursor: "pointer", fontSize: "0.8rem" },
  remarksBox: { background: "#f8fafc", borderRadius: 6, padding: "0.75rem 1rem", fontSize: "0.875rem", color: "#374151", marginBottom: "1rem" },
  disclaimer: { background: "#f8fafc", borderRadius: 6, padding: "0.6rem 1rem", fontSize: "0.78rem", color: "#9ca3af", display: "flex", alignItems: "center", flexWrap: "wrap" },

  timelineSection: { marginTop: "1rem", marginBottom: "1rem" },
  timelineTitle: { fontWeight: 700, color: "#1a365d", marginBottom: "0.75rem", fontSize: "0.95rem" },
  timeline: { position: "relative", paddingLeft: "1.5rem" },
  timelineItem: { position: "relative", marginBottom: "1rem" },
  timelineDot: { position: "absolute", left: "-1.5rem", top: 4, width: 10, height: 10, borderRadius: "50%", background: "#1a365d", border: "2px solid #93c5fd" },
  timelineLine: { position: "absolute", left: "-1.46rem", top: 14, width: 2, height: "calc(100% + 0.5rem)", background: "#dbeafe" },
  timelineContent: {},
  timelineStatus: { fontWeight: 700, fontSize: "0.875rem", color: "#1a365d" },
  timelineDate: { fontSize: "0.75rem", color: "#9ca3af" },
  timelineRemark: { fontSize: "0.8rem", color: "#6b7280", marginTop: 2 },

  helpCard: { background: "#fff", borderRadius: 12, padding: "1.5rem", boxShadow: "0 1px 6px rgba(0,0,0,0.06)" },
  helpTitle: { fontWeight: 700, color: "#1a365d", marginBottom: "1rem" },
  helpGrid: { display: "flex", flexDirection: "column", gap: "0.75rem" },
  helpItem: { display: "flex", alignItems: "flex-start", gap: "0.75rem" },
};
