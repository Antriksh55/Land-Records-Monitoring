import React from "react";
import { Link, useNavigate, useLocation } from "react-router-dom";
import { useAuthStore } from "../../store/authStore";
import { logout as apiLogout } from "../../api/auth";

const ROLE_LABELS = {
  admin: "Admin",
  district_collector: "District Collector",
  revenue_officer: "Revenue Officer",
  surveyor: "Surveyor",
  citizen: "Citizen",
  viewer: "Viewer",
};

const ROLE_COLORS = {
  admin: "#7c3aed",
  district_collector: "#0369a1",
  revenue_officer: "#0f766e",
  surveyor: "#b45309",
  citizen: "#2d6a4f",
  viewer: "#6b7280",
};

export default function Navbar() {
  const navigate = useNavigate();
  const location = useLocation();
  const { user, refreshToken, logout: storeLogout } = useAuthStore();

  const handleLogout = async () => {
    try {
      await apiLogout(refreshToken);
    } catch {
      // Ignore — always clear local state
    } finally {
      storeLogout();
      navigate("/login", { replace: true });
    }
  };

  // Prefix match so detail pages (e.g. /mutations/123) highlight their section
  const isActive = (path) =>
    path === "/dashboard" ? location.pathname === path : location.pathname.startsWith(path);

  const navLink = (to, label) => (
    <Link
      key={to}
      to={to}
      style={{
        ...styles.link,
        ...(isActive(to) ? styles.linkActive : {}),
      }}
    >
      {label}
    </Link>
  );

  const role = user?.role || "citizen";
  const isOfficerRole = ["admin", "district_collector", "revenue_officer"].includes(role);

  return (
    <nav style={styles.nav}>
      {/* Brand */}
      <Link to="/" style={styles.brand}>🗺 Land Records</Link>

      {/* Navigation links — role-scoped, all in-app (no new tabs) */}
      <div style={styles.links}>
        {navLink("/dashboard", "Dashboard")}
        {(role === "district_collector" || role === "admin") && navLink("/dc", "🏛 DC Desk")}
        {role === "district_collector" && navLink("/dc/escalations", "🚨 Escalated")}
        {role === "district_collector" && navLink("/dc/pending", "⏳ Pending Actions")}
        {navLink("/map", "Map")}
        {navLink("/parcels", "Parcels")}
        {navLink("/mutations", "Mutations")}
        {navLink("/disputes", "Disputes")}
        {navLink("/surveys", "Surveys")}
        {navLink("/documents", "Documents")}
        {isOfficerRole && navLink("/reports", "📊 Reports")}
        {navLink("/notifications", "🔔 Notifications")}
        {role === "admin" && navLink("/oversight", "🔍 Oversight")}
        {role === "admin" && navLink("/users", "👥 Users")}
      </div>

      {/* User info */}
      <div style={styles.userArea}>
        <Link to="/profile" style={styles.userInfo}>
          <span style={styles.userName}>
            {user?.full_name || user?.username || user?.email || ""}
          </span>
          <span
            style={{
              ...styles.roleBadge,
              background: ROLE_COLORS[role] || "#6b7280",
            }}
          >
            {ROLE_LABELS[role] || role}
          </span>
        </Link>
        <button onClick={handleLogout} style={styles.logoutBtn}>
          Logout
        </button>
      </div>
    </nav>
  );
}

const styles = {
  nav: {
    display: "flex",
    alignItems: "center",
    padding: "0 1.5rem",
    height: 54,
    background: "#1a365d",
    gap: "1rem",
    position: "sticky",
    top: 0,
    zIndex: 100,
    boxShadow: "0 2px 8px rgba(0,0,0,0.25)",
  },
  brand: {
    color: "#fff",
    textDecoration: "none",
    fontSize: "1.05rem",
    fontWeight: 700,
    whiteSpace: "nowrap",
    marginRight: "0.5rem",
  },
  links: {
    display: "flex",
    gap: "0.25rem",
    flex: 1,
    overflowX: "auto",
  },
  link: {
    color: "#cbd5e0",
    textDecoration: "none",
    fontSize: "0.875rem",
    padding: "0.35rem 0.65rem",
    borderRadius: 5,
    whiteSpace: "nowrap",
    transition: "background 0.15s, color 0.15s",
  },
  linkActive: {
    background: "rgba(255,255,255,0.15)",
    color: "#fff",
    fontWeight: 600,
  },
  userArea: {
    display: "flex",
    alignItems: "center",
    gap: "0.75rem",
    flexShrink: 0,
  },
  userInfo: {
    display: "flex",
    alignItems: "center",
    gap: "0.5rem",
    textDecoration: "none",
    cursor: "pointer",
  },
  userName: {
    color: "#e2e8f0",
    fontSize: "0.85rem",
    maxWidth: 140,
    overflow: "hidden",
    textOverflow: "ellipsis",
    whiteSpace: "nowrap",
  },
  roleBadge: {
    color: "#fff",
    borderRadius: 4,
    padding: "2px 8px",
    fontSize: "0.72rem",
    fontWeight: 600,
    whiteSpace: "nowrap",
  },
  logoutBtn: {
    background: "#e53e3e",
    color: "#fff",
    border: "none",
    borderRadius: 5,
    padding: "5px 12px",
    cursor: "pointer",
    fontSize: "0.82rem",
    fontWeight: 600,
  },
};
