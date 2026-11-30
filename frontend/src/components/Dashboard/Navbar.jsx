import React from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuthStore } from "../../store/authStore";
import { logout } from "../../api/auth";

export default function Navbar() {
  const navigate = useNavigate();
  const { user, refreshToken, logout: clearAuth } = useAuthStore();

  const handleLogout = async () => {
    try {
      await logout(refreshToken);
    } finally {
      clearAuth();
      navigate("/login");
    }
  };

  return (
    <nav style={styles.nav}>
      <div style={styles.brand}>
        <Link to="/" style={styles.brandLink}>🗺 Land Records</Link>
      </div>
      <div style={styles.links}>
        <Link to="/" style={styles.link}>Dashboard</Link>
        <Link to="/map" style={styles.link}>Map</Link>
        <Link to="/parcels" style={styles.link}>Parcels</Link>
        <Link to="/mutations" style={styles.link}>Mutations</Link>
        <Link to="/disputes" style={styles.link}>Disputes</Link>
        <Link to="/surveys" style={styles.link}>Surveys</Link>
        <Link to="/documents" style={styles.link}>Documents</Link>
      </div>
      <div style={styles.user}>
        <span style={styles.userLabel}>{user?.email || ""}</span>
        <span style={styles.role}>{user?.role || ""}</span>
        <button onClick={handleLogout} style={styles.logoutBtn}>Logout</button>
      </div>
    </nav>
  );
}

const styles = {
  nav: {
    display: "flex",
    alignItems: "center",
    padding: "0.75rem 1.5rem",
    background: "#1a365d",
    color: "#fff",
    gap: "1rem",
  },
  brand: { marginRight: "1.5rem" },
  brandLink: { color: "#fff", textDecoration: "none", fontSize: "1.1rem", fontWeight: 700 },
  links: { display: "flex", gap: "1rem", flex: 1 },
  link: { color: "#cbd5e0", textDecoration: "none", fontSize: "0.9rem" },
  user: { display: "flex", alignItems: "center", gap: "0.5rem" },
  userLabel: { fontSize: "0.85rem", color: "#e2e8f0" },
  role: {
    background: "#2d6a4f",
    color: "#fff",
    borderRadius: 4,
    padding: "2px 8px",
    fontSize: "0.75rem",
  },
  logoutBtn: {
    background: "#e53e3e",
    color: "#fff",
    border: "none",
    borderRadius: 4,
    padding: "4px 10px",
    cursor: "pointer",
    fontSize: "0.85rem",
  },
};
