import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { login } from "../../api/auth";
import { useAuthStore } from "../../store/authStore";

export default function LoginForm({ onSwitchToRegister, successMessage }) {
  const navigate = useNavigate();
  const { setTokens, setUser } = useAuthStore();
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
      setTokens(tokens.access_token, tokens.refresh_token);
      setUser(user);
      navigate("/");
    } catch (err) {
      setError(err.response?.data?.message || "Invalid email or password.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={styles.card}>
      {/* Logo / Header */}
      <div style={styles.logoRow}>
        <span style={styles.logoIcon}>🗺</span>
        <div>
          <h2 style={styles.title}>Land Records System</h2>
          <p style={styles.subtitle}>Sign in to continue</p>
        </div>
      </div>

      {/* Success message after registration */}
      {successMessage && (
        <div style={styles.success}>{successMessage}</div>
      )}

      <form onSubmit={handleSubmit}>
        <div style={styles.field}>
          <label style={styles.label}>Email</label>
          <input
            style={styles.input}
            type="email"
            value={form.email}
            onChange={(e) => setForm({ ...form, email: e.target.value })}
            placeholder="you@example.com"
            required
            autoFocus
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
            required
          />
        </div>

        {error && <p style={styles.error}>{error}</p>}

        <button style={styles.btn} type="submit" disabled={loading}>
          {loading ? "Signing in…" : "Sign In"}
        </button>
      </form>

      <p style={styles.switch}>
        Don't have an account?{" "}
        <span style={styles.link} onClick={onSwitchToRegister}>
          Create account
        </span>
      </p>
    </div>
  );
}

const styles = {
  card: {
    background: "#fff",
    borderRadius: 10,
    padding: "2rem",
    width: 400,
    boxShadow: "0 4px 24px rgba(0,0,0,0.13)",
  },
  logoRow: { display: "flex", alignItems: "center", gap: "0.75rem", marginBottom: "1.5rem" },
  logoIcon: { fontSize: "2rem" },
  title: { fontSize: "1.4rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  subtitle: { color: "#6b7280", fontSize: "0.875rem", margin: 0 },
  field: { marginBottom: "1rem" },
  label: { display: "block", fontSize: "0.85rem", fontWeight: 600, marginBottom: 4, color: "#374151" },
  input: {
    width: "100%",
    padding: "0.5rem 0.75rem",
    border: "1px solid #d1d5db",
    borderRadius: 6,
    fontSize: "0.95rem",
    background: "#fafafa",
    boxSizing: "border-box",
  },
  error: {
    color: "#dc2626",
    fontSize: "0.85rem",
    marginBottom: "0.75rem",
    background: "#fee2e2",
    padding: "6px 10px",
    borderRadius: 6,
  },
  success: {
    color: "#166534",
    fontSize: "0.85rem",
    marginBottom: "1rem",
    background: "#dcfce7",
    padding: "8px 12px",
    borderRadius: 6,
    border: "1px solid #bbf7d0",
  },
  btn: {
    width: "100%",
    padding: "0.65rem",
    background: "#1a365d",
    color: "#fff",
    border: "none",
    borderRadius: 6,
    fontSize: "1rem",
    cursor: "pointer",
    fontWeight: 600,
    marginTop: "0.25rem",
  },
  switch: { textAlign: "center", marginTop: "1.1rem", fontSize: "0.875rem", color: "#6b7280" },
  link: { color: "#1a365d", fontWeight: 600, cursor: "pointer", textDecoration: "underline" },
};
