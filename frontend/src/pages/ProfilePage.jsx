import React, { useEffect, useState } from "react";
import Navbar from "../components/Dashboard/Navbar";
import { getMe, updateProfile, changePassword } from "../api/auth";
import { useAuthStore } from "../store/authStore";

export default function ProfilePage() {
  const { setUser } = useAuthStore();
  const [profile, setProfile] = useState({});
  const [pwForm, setPwForm] = useState({ old_password: "", new_password: "" });
  const [msg, setMsg] = useState("");
  const [pwMsg, setPwMsg] = useState("");

  useEffect(() => {
    getMe().then(r => setProfile(r.data.data)).catch(() => {});
  }, []);

  const handleProfileSave = async (e) => {
    e.preventDefault();
    try {
      await updateProfile({ full_name: profile.full_name, phone: profile.phone });
      setUser(profile);
      setMsg("Profile updated.");
    } catch { setMsg("Update failed."); }
  };

  const handlePwChange = async (e) => {
    e.preventDefault();
    try {
      await changePassword(pwForm.old_password, pwForm.new_password);
      setPwMsg("Password changed successfully.");
      setPwForm({ old_password: "", new_password: "" });
    } catch (err) { setPwMsg(err.response?.data?.message || "Failed."); }
  };

  return (
    <div>
      <Navbar />
      <div style={styles.page}>
        <h1 style={styles.heading}>My Profile</h1>
        <div style={styles.grid}>
          <div style={styles.card}>
            <h2 style={styles.subheading}>Account Details</h2>
            <form onSubmit={handleProfileSave}>
              <div style={styles.field}>
                <label style={styles.label}>Email</label>
                <input style={styles.input} value={profile.email || ""} disabled />
              </div>
              <div style={styles.field}>
                <label style={styles.label}>Role</label>
                <input style={styles.input} value={profile.role || ""} disabled />
              </div>
              <div style={styles.field}>
                <label style={styles.label}>Full Name</label>
                <input style={styles.input} value={profile.full_name || ""} onChange={e => setProfile({ ...profile, full_name: e.target.value })} />
              </div>
              <div style={styles.field}>
                <label style={styles.label}>Phone</label>
                <input style={styles.input} value={profile.phone || ""} onChange={e => setProfile({ ...profile, phone: e.target.value })} />
              </div>
              {msg && <p style={{ color: "#2d6a4f" }}>{msg}</p>}
              <button type="submit" style={styles.btn}>Save Changes</button>
            </form>
          </div>

          <div style={styles.card}>
            <h2 style={styles.subheading}>Change Password</h2>
            <form onSubmit={handlePwChange}>
              <div style={styles.field}>
                <label style={styles.label}>Current Password</label>
                <input style={styles.input} type="password" value={pwForm.old_password} onChange={e => setPwForm({ ...pwForm, old_password: e.target.value })} required />
              </div>
              <div style={styles.field}>
                <label style={styles.label}>New Password</label>
                <input style={styles.input} type="password" value={pwForm.new_password} onChange={e => setPwForm({ ...pwForm, new_password: e.target.value })} required />
              </div>
              {pwMsg && <p style={{ color: pwMsg.includes("success") ? "#2d6a4f" : "#dc2626" }}>{pwMsg}</p>}
              <button type="submit" style={styles.btn}>Change Password</button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}

const styles = {
  page: { padding: "2rem" },
  heading: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", marginBottom: "1.5rem" },
  grid: { display: "flex", gap: "1.5rem", flexWrap: "wrap" },
  card: { background: "#fff", borderRadius: 8, padding: "1.5rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", flex: "1 1 300px", maxWidth: 450 },
  subheading: { fontSize: "1rem", fontWeight: 600, marginBottom: "1rem", color: "#374151" },
  field: { marginBottom: "1rem" },
  label: { display: "block", fontSize: "0.875rem", fontWeight: 500, marginBottom: 4, color: "#374151" },
  input: { width: "100%", padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6 },
  btn: { padding: "0.5rem 1.25rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", marginTop: "0.5rem" },
};
