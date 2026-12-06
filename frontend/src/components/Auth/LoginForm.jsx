import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { login } from "../../api/auth";
import { useAuthStore } from "../../store/authStore";

const ROLE_HOME = {
  admin: "/",
  district_collector: "/",
  revenue_officer: "/",
  surveyor: "/surveys",
  citizen: "/parcels",
  viewer: "/parcels",
};

export default function LoginForm({ onSwitchToRegister, successMessage }) {
  const navigate = useNavigate();
  const { login: storeLogin } = useAuthStore();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setLoading(true);
    try {
      const res = await login(form.email, form.password);
      const { tokens, user } = res.data.data;
      storeLogin(tokens, user);
      const home = ROLE_HOME[user.role] || "/";
      navigate(home, { replace: true });
    } catch (err) {
      const msg =
        err.response?.data?.message ||
        err.response?.data?.detail ||
        "Login failed. Please check your email and password.";
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={styles.card}>
      <div style={styles.logoRow}>
        <span style={styles.logoIcon}>🗺</span>
        <div>
          <h2 style={styles.title}>Land Records System</h2>
          <p style={styles.subtitle}>Sign in to your account</p>
        </div>
      </div>
      {successMessage && <div style={styles.successBanner}>{successMessage}</div>}
      <form onSubmit={handleSubmit} noValidate>
        <div style={styles.field}>
          <label style={styles.label}>Email address</label>
          <input
            style={styles.input}
            type="email"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            placeholder="you@example.com"
            autoFocus
            autoComplete="email"
            required
          />
        </div>
        <div style={styles.field}>
          <label style={styles.label}>Password</label>
          <input
            style={styles.input}
            type="password"
            value={form.password}
            onChange={(e) => setForm({ ...form, password: e.target.value })}
            placeholder="••••••••"
            autoComplete="current-password"
            required
          />
        </div>
        {error && (
          <div style={styles.errorBanner}>
            <span>⚠ </span>{error}
          </div>
        )}
        <button style={{ ...styles.btn, opacity: loading ? 0.75 : 1 }} type="submit" disabled={loading}>
          {loading ? "Signing in…" : "Sign In"}
        </button>
      </form>
      <p style={styles.switchText}>
        Don't have an account?{" "}
        <span style={styles.switchLink} onClick={onSwitchToRegister}>
          Create account
        </span>
      </p>
    </div>
  );
}

const styles = {
  card: {
    background: "#fff",
    borderRadius: "0 0 10px 10px",
    padding: "2rem",
    width: 400,
    boxShadow: "0 8px 32px rgba(0,0,0,0.18)",
  },
  logoRow: { display: "flex", alignItems: "center", gap: "0.75rem", marginBottom: "1.5rem" },
  logoIcon: { fontSize: "2.2rem" },
  title: { fontSize: "1.4rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  subtitle: { color: "#6b7280", fontSize: "0.875rem", margin: 0 },
  successBanner: {
    background: "#dcfce7",
    border: "1px solid #86efac",
    color: "#166534",
    borderRadius: 7,
    padding: "10px 14px",
    fontSize: "0.875rem",
    marginBottom: "1rem",
    fontWeight: 500,
  },
  errorBanner: {
    background: "#fef2f2",
    border: "1px solid #fca5a5",
    color: "#dc2626",
    borderRadius: 7,
    padding: "10px 14px",
    fontSize: "0.875rem",
    marginBottom: "0.75rem",
  },
  field: { marginBottom: "1rem" },
  label: { display: "block", fontSize: "0.85rem", fontWeight: 600, marginBottom: 5, color: "#374151" },
  input: {
    width: "100%",
    padding: "0.55rem 0.85rem",
    border: "1px solid #d1d5db",
    borderRadius: 7,
    fontSize: "0.95rem",
    background: "#fafafa",
    boxSizing: "border-box",
    outline: "none",
    transition: "border-color 0.15s",
  },
  btn: {
    width: "100%",
    padding: "0.7rem",
    background: "#1a365d",
    color: "#fff",
    border: "none",
    borderRadius: 7,
    fontSize: "1rem",
    fontWeight: 600,
    cursor: "pointer",
    marginTop: "0.5rem",
    transition: "background 0.2s",
  },
  switchText: { textAlign: "center", marginTop: "1.1rem", fontSize: "0.875rem", color: "#6b7280" },
  switchLink: { color: "#1a365d", fontWeight: 600, cursor: "pointer", textDecoration: "underline" },
};
