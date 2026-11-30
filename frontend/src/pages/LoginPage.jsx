import React, { useState } from "react";
import LoginForm from "../components/Auth/LoginForm";
import RegisterForm from "../components/Auth/RegisterForm";

export default function LoginPage({ initialView = "login" }) {
  const [view, setView] = useState(initialView);
  const [successMsg, setSuccessMsg] = useState("");

  const switchToRegister = () => {
    setSuccessMsg("");
    setView("register");
  };

  const switchToLogin = (msg = "") => {
    setSuccessMsg(msg);
    setView("login");
  };

  const cardWidth = view === "register" ? 480 : 400;

  return (
    <div style={styles.page}>
      {/* Tab switcher sits flush above the card */}
      <div style={{ ...styles.tabs, width: cardWidth }}>
        <button
          style={{ ...styles.tab, ...(view === "login" ? styles.tabActive : {}) }}
          onClick={() => switchToLogin()}
        >
          Sign In
        </button>
        <button
          style={{ ...styles.tab, ...(view === "register" ? styles.tabActive : {}) }}
          onClick={switchToRegister}
        >
          Create Account
        </button>
      </div>

      {/* Form card */}
      {view === "login" ? (
        <LoginForm
          onSwitchToRegister={switchToRegister}
          successMessage={successMsg}
        />
      ) : (
        <RegisterForm onSwitchToLogin={switchToLogin} />
      )}

      <p style={styles.footer}>
        Land Records Management System &nbsp;·&nbsp; Powered by Django + MongoDB
      </p>
    </div>
  );
}

const styles = {
  page: {
    minHeight: "100vh",
    display: "flex",
    flexDirection: "column",
    alignItems: "center",
    justifyContent: "center",
    background: "linear-gradient(135deg, #1a365d 0%, #2d6a4f 100%)",
    padding: "1.5rem",
  },
  tabs: {
    display: "flex",
    borderRadius: "10px 10px 0 0",
    overflow: "hidden",
    maxWidth: "100%",
  },
  tab: {
    flex: 1,
    padding: "0.7rem",
    border: "none",
    cursor: "pointer",
    fontSize: "0.95rem",
    fontWeight: 600,
    background: "rgba(255,255,255,0.18)",
    color: "rgba(255,255,255,0.80)",
    transition: "background 0.2s, color 0.2s",
  },
  tabActive: {
    background: "#fff",
    color: "#1a365d",
  },
  footer: {
    marginTop: "1.5rem",
    color: "rgba(255,255,255,0.45)",
    fontSize: "0.78rem",
  },
};
