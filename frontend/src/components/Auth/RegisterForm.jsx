import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { register } from "../../api/auth";
import { useAuthStore } from "../../store/authStore";

const ROLE_HOME = {
  admin: "/",
  district_collector: "/",
  revenue_officer: "/",
  surveyor: "/surveys",
  citizen: "/parcels",
  viewer: "/parcels",
};

const ROLES = [
  { value: "citizen", label: "Citizen" },
  { value: "surveyor", label: "Surveyor" },
  { value: "revenue_officer", label: "Revenue Officer" },
  { value: "district_collector", label: "District Collector" },
  { value: "admin", label: "Admin" },
];

export default function RegisterForm({ onSwitchToLogin }) {
  const navigate = useNavigate();
  const { login: storeLogin } = useAuthStore();

  const [form, setForm] = useState({
    full_name: "",
    phone: "",
    email: "",
    username: "",
    role: "citizen",
    password: "",
    confirm_password: "",
  });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const set = (field) => (e) => setForm((prev) => ({ ...prev, [field]: e.target.value }));

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");

    if (form.password !== form.confirm_password) {
      setError("Passwords do not match.");
      return;
    }
    if (form.password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }
    if (!form.email || !form.username) {
      setError("Email and username are required.");
      return;
    }

    setLoading(true);
    try {
      const res = await register({
        email: form.email,
        username: form.username,
        password: form.password,
        role: form.role,
        full_name: form.full_name,
        phone: form.phone,
      });

      const { tokens, user } = res.data.data;

      // Auto-login: store tokens and redirect directly — no need to sign in again
      storeLogin(tokens, user);
      const home = ROLE_HOME[user.role] || "/";
      navigate(home, { replace: true });

    } catch (err) {
      const msg =
        err.response?.data?.message ||
        err.response?.data?.detail ||
        "Registration failed. Please try again.";
      setError(msg);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={styles.card}>
      <h2 style={styles.title}>Create Account</h2>
      <p style={styles.subtitle}>Land Records Management System</p>

      <form onSubmit={handleSubmit} noValidate>
        {/* Row 1: Full name + Phone */}
        <div style={styles.row}>
          <div style={{ ...styles.field, flex: 1 }}>
            <label style={styles.label}>Full Name</label>
            <input
              style={styles.input}
              value={form.full_name}
              onChange={set("full_name")}
              placeholder="Ramesh Kumar"
              autoComplete="name"
            />
          </div>
          <div style={{ ...styles.field, flex: 1 }}>
            <label style={styles.label}>Phone</label>
            <input
              style={styles.input}
              value={form.phone}
              onChange={set("phone")}
              placeholder="9876543210"
              autoComplete="tel"
            />
          </div>
        </div>

        {/* Email */}
        <div style={styles.field}>
          <label style={styles.label}>Email <span style={styles.req}>*</span></label>
          <input
            style={styles.input}
            type="email"
            value={form.email}
            onChange={set("email")}
            placeholder="you@example.com"
            autoComplete="email"
            required
          />
        </div>

        {/* Username */}
        <div style={styles.field}>
          <label style={styles.label}>Username <span style={styles.req}>*</span></label>
          <input
            style={styles.input}
            value={form.username}
            onChange={set("username")}
            placeholder="ramesh_k"
            autoComplete="username"
            required
          />
        </div>

        {/* Role */}
        <div style={styles.field}>
          <label style={styles.label}>Role <span style={styles.req}>*</span></label>
          <select style={styles.input} value={form.role} onChange={set("role")}>
            {ROLES.map((r) => (
              <option key={r.value} value={r.value}>{r.label}</option>
            ))}
          </select>
        </div>

        {/* Password row */}
        <div style={styles.row}>
          <div style={{ ...styles.field, flex: 1 }}>
            <label style={styles.label}>Password <span style={styles.req}>*</span></label>
            <input
              style={styles.input}
              type="password"
              value={form.password}
              onChange={set("password")}
              placeholder="Min 6 characters"
              autoComplete="new-password"
              required
            />
          </div>
          <div style={{ ...styles.field, flex: 1 }}>
            <label style={styles.label}>Confirm Password <span style={styles.req}>*</span></label>
            <input
              style={styles.input}
              type="password"
              value={form.confirm_password}
              onChange={set("confirm_password")}
              placeholder="Repeat password"
              autoComplete="new-password"
              required
            />
          </div>
        </div>

        {error && (
          <div style={styles.errorBanner}>
            <span>⚠ </span>{error}
          </div>
        )}

        <button
          style={{ ...styles.btn, opacity: loading ? 0.75 : 1 }}
          type="submit"
          disabled={loading}
        >
          {loading ? "Creating account…" : "Create Account"}
        </button>
      </form>

      <p style={styles.switchText}>
        Already have an account?{" "}
        <span style={styles.switchLink} onClick={() => onSwitchToLogin()}>
          Sign in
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
    width: 480,
    boxShadow: "0 8px 32px rgba(0,0,0,0.18)",
  },
  title: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", marginBottom: 4 },
  subtitle: { color: "#6b7280", fontSize: "0.875rem", marginBottom: "1.25rem" },
  row: { display: "flex", gap: "0.75rem" },
  field: { marginBottom: "0.9rem" },
  label: { display: "block", fontSize: "0.82rem", fontWeight: 600, marginBottom: 4, color: "#374151" },
  req: { color: "#e53e3e" },
  input: {
    width: "100%",
    padding: "0.5rem 0.8rem",
    border: "1px solid #d1d5db",
    borderRadius: 7,
    fontSize: "0.9rem",
    background: "#fafafa",
    boxSizing: "border-box",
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
    marginTop: "0.25rem",
  },
  switchText: { textAlign: "center", marginTop: "1rem", fontSize: "0.875rem", color: "#6b7280" },
  switchLink: { color: "#1a365d", fontWeight: 600, cursor: "pointer", textDecoration: "underline" },
};
