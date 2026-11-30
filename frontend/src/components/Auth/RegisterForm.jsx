import React, { useState } from "react";
import { useNavigate } from "react-router-dom";
import { register } from "../../api/auth";

export default function RegisterForm({ onSwitchToLogin }) {
  const navigate = useNavigate();
  const [form, setForm] = useState({
    email: "",
    username: "",
    password: "",
    confirm_password: "",
    full_name: "",
    phone: "",
    role: "citizen",
  });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const set = (field) => (e) => setForm({ ...form, [field]: e.target.value });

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

    setLoading(true);
    try {
      await register({
        email: form.email,
        username: form.username,
        password: form.password,
        role: form.role,
        full_name: form.full_name,
        phone: form.phone,
      });
      // After successful signup, go to login
      onSwitchToLogin("Account created! Please sign in.");
    } catch (err) {
      setError(err.response?.data?.message || "Registration failed.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={styles.card}>
      <h2 style={styles.title}>Create Account</h2>
      <p style={styles.subtitle}>Land Records Management System</p>

      <form onSubmit={handleSubmit}>
        <div style={styles.row}>
          <div style={{ ...styles.field, flex: 1 }}>
            <label style={styles.label}>Full Name</label>
            <input style={styles.input} value={form.full_name} onChange={set("full_name")} placeholder="Ramesh Kumar" />
          </div>
          <div style={{ ...styles.field, flex: 1 }}>
            <label style={styles.label}>Phone</label>
            <input style={styles.input} value={form.phone} onChange={set("phone")} placeholder="9876543210" />
          </div>
        </div>

        <div style={styles.field}>
          <label style={styles.label}>Email <span style={styles.req}>*</span></label>
          <input style={styles.input} type="email" value={form.email} onChange={set("email")} placeholder="you@example.com" required />
        </div>

        <div style={styles.field}>
          <label style={styles.label}>Username <span style={styles.req}>*</span></label>
          <input style={styles.input} value={form.username} onChange={set("username")} placeholder="ramesh_k" required />
        </div>

        <div style={styles.field}>
          <label style={styles.label}>Role <span style={styles.req}>*</span></label>
          <select style={styles.input} value={form.role} onChange={set("role")}>
            <option value="citizen">Citizen</option>
            <option value="surveyor">Surveyor</option>
            <option value="revenue_officer">Revenue Officer</option>
            <option value="district_collector">District Collector</option>
            <option value="admin">Admin</option>
          </select>
        </div>

        <div style={styles.row}>
          <div style={{ ...styles.field, flex: 1 }}>
            <label style={styles.label}>Password <span style={styles.req}>*</span></label>
            <input style={styles.input} type="password" value={form.password} onChange={set("password")} placeholder="Min 6 chars" required />
          </div>
          <div style={{ ...styles.field, flex: 1 }}>
            <label style={styles.label}>Confirm Password <span style={styles.req}>*</span></label>
            <input style={styles.input} type="password" value={form.confirm_password} onChange={set("confirm_password")} placeholder="Repeat password" required />
          </div>
        </div>

        {error && <p style={styles.error}>{error}</p>}

        <button style={styles.btn} type="submit" disabled={loading}>
          {loading ? "Creating account…" : "Create Account"}
        </button>
      </form>

      <p style={styles.switch}>
        Already have an account?{" "}
        <span style={styles.link} onClick={() => onSwitchToLogin()}>
          Sign in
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
    width: 480,
    boxShadow: "0 4px 24px rgba(0,0,0,0.13)",
  },
  title: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", marginBottom: 4 },
  subtitle: { color: "#6b7280", marginBottom: "1.25rem", fontSize: "0.9rem" },
  row: { display: "flex", gap: "0.75rem" },
  field: { marginBottom: "0.9rem" },
  label: { display: "block", fontSize: "0.82rem", fontWeight: 600, marginBottom: 4, color: "#374151" },
  req: { color: "#e53e3e" },
  input: {
    width: "100%",
    padding: "0.45rem 0.75rem",
    border: "1px solid #d1d5db",
    borderRadius: 6,
    fontSize: "0.9rem",
    background: "#fafafa",
    boxSizing: "border-box",
  },
  error: { color: "#dc2626", fontSize: "0.85rem", marginBottom: "0.75rem", background: "#fee2e2", padding: "6px 10px", borderRadius: 6 },
  btn: {
    width: "100%",
    padding: "0.65rem",
    background: "#1a365d",
    color: "#fff",
    border: "none",
    borderRadius: 6,
    fontSize: "1rem",
    cursor: "pointer",
    marginTop: "0.25rem",
    fontWeight: 600,
  },
  switch: { textAlign: "center", marginTop: "1rem", fontSize: "0.875rem", color: "#6b7280" },
  link: { color: "#1a365d", fontWeight: 600, cursor: "pointer", textDecoration: "underline" },
};
