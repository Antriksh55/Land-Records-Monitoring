/**
 * UsersPage — admin-only user management.
 *
 * Features:
 *  1. Create officer accounts (surveyor / revenue_officer / district_collector) — admin only
 *  2. List all users with role filter + pagination
 *  3. Activate / deactivate accounts
 *  4. Change roles (CRITICAL audited action)
 *
 * Citizens register themselves via /register.
 * This form cannot create citizen or admin accounts.
 *
 * Route: /users
 */
import React, { useEffect, useState, useCallback } from "react";
import Navbar from "../components/Dashboard/Navbar";
import { listUsers, updateUser, createOfficerUser } from "../api/auth";
import { useAuthStore } from "../store/authStore";

const ALL_ROLES    = ["admin", "district_collector", "revenue_officer", "surveyor", "citizen"];
const OFFICER_ROLES = [
  { value: "district_collector", label: "District Collector" },
  { value: "revenue_officer",    label: "Revenue Officer" },
  { value: "surveyor",           label: "Surveyor" },
];
const ROLE_COLORS = {
  admin: "#7c3aed", district_collector: "#0369a1", revenue_officer: "#0f766e",
  surveyor: "#b45309", citizen: "#2d6a4f",
};

const BLANK_FORM = {
  full_name: "", email: "", username: "", password: "", confirmPassword: "",
  role: "revenue_officer", phone: "", designation: "", department: "", employee_id: "",
};

const PAGE_SIZE = 20;

export default function UsersPage() {
  const { user } = useAuthStore();

  // List state
  const [users,   setUsers]   = useState([]);
  const [total,   setTotal]   = useState(0);
  const [page,    setPage]    = useState(1);
  const [roleF,   setRoleF]   = useState("");
  const [loading, setLoading] = useState(true);
  const [msg,     setMsg]     = useState({ text: "", error: false });
  const [busyId,  setBusyId]  = useState(null);

  // Create-officer panel state
  const [showCreate, setShowCreate] = useState(false);
  const [form,       setForm]       = useState(BLANK_FORM);
  const [creating,   setCreating]   = useState(false);
  const [formErr,    setFormErr]    = useState("");

  const load = useCallback(async (p = page, r = roleF) => {
    setLoading(true);
    try {
      const params = { page: p, page_size: PAGE_SIZE };
      if (r) params.role = r;
      const res = await listUsers(params);
      setUsers(res.data.data.results || []);
      setTotal(res.data.data.total || 0);
    } catch (err) {
      setMsg({ text: err.response?.data?.message || "Failed to load users.", error: true });
    } finally { setLoading(false); }
  }, [page, roleF]);

  useEffect(() => { load(page, roleF); }, [page, roleF]);

  const banner = (text, isError = false) => setMsg({ text, error: isError });

  // ── Create officer handler ─────────────────────────────────────────────────
  const handleCreate = async (e) => {
    e.preventDefault();
    setFormErr("");

    if (!form.full_name.trim())  return setFormErr("Full name is required.");
    if (!form.email.trim())      return setFormErr("Email is required.");
    if (!form.username.trim())   return setFormErr("Username is required.");
    if (form.password.length < 8) return setFormErr("Password must be at least 8 characters.");
    if (form.password !== form.confirmPassword) return setFormErr("Passwords do not match.");
    if (!form.role)              return setFormErr("Select a role.");

    setCreating(true);
    try {
      const payload = {
        full_name:   form.full_name.trim(),
        email:       form.email.trim().toLowerCase(),
        username:    form.username.trim(),
        password:    form.password,
        role:        form.role,
        phone:       form.phone.trim(),
        designation: form.designation.trim(),
        department:  form.department.trim(),
        employee_id: form.employee_id.trim(),
      };
      const res = await createOfficerUser(payload);
      banner(`✓ ${res.data.message}`);
      setForm(BLANK_FORM);
      setShowCreate(false);
      load(1, roleF);
    } catch (err) {
      setFormErr(err.response?.data?.message || "Account creation failed.");
    } finally { setCreating(false); }
  };

  const toggleActive = async (u) => {
    setBusyId(u._id);
    try {
      await updateUser(u._id, { is_active: !u.is_active });
      banner(`${u.email} ${u.is_active ? "deactivated" : "activated"}.`);
      load();
    } catch (err) { banner(err.response?.data?.message || "Update failed.", true); }
    finally { setBusyId(null); }
  };

  const changeRole = async (u, newRole) => {
    if (newRole === u.role) return;
    if (!window.confirm(
      `Change role of ${u.email} from "${u.role}" to "${newRole}"?\n\nThis is a CRITICAL audited action.`
    )) return;
    setBusyId(u._id);
    try {
      await updateUser(u._id, { role: newRole });
      banner(`Role of ${u.email} changed to ${newRole}.`);
      load();
    } catch (err) { banner(err.response?.data?.message || "Role change failed.", true); }
    finally { setBusyId(null); }
  };

  const setF = (key) => (e) => setForm(f => ({ ...f, [key]: e.target.value }));

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div>
      <Navbar />
      <div style={S.page}>

        {/* ── Header ─────────────────────────────────────────────────── */}
        <div style={S.headerRow}>
          <h1 style={S.heading}>👥 User Management</h1>
          <div style={{ display: "flex", gap: "0.6rem", alignItems: "center" }}>
            <select style={S.select} value={roleF}
              onChange={e => { setRoleF(e.target.value); setPage(1); }}>
              <option value="">All roles ({total})</option>
              {ALL_ROLES.map(r => <option key={r} value={r}>{r.replace(/_/g, " ")}</option>)}
            </select>
            <button style={S.createBtn} onClick={() => { setShowCreate(v => !v); setFormErr(""); }}>
              {showCreate ? "✕ Cancel" : "+ Create Officer Account"}
            </button>
          </div>
        </div>

        {/* ── Notification banner ─────────────────────────────────────── */}
        {msg.text && (
          <div style={{ ...S.banner, background: msg.error ? "#fee2e2" : "#dcfce7", color: msg.error ? "#991b1b" : "#166534", border: `1px solid ${msg.error ? "#fca5a5" : "#86efac"}` }}>
            {msg.text}
            <button style={{ background: "none", border: "none", cursor: "pointer", marginLeft: "auto" }}
              onClick={() => setMsg({ text: "", error: false })}>✕</button>
          </div>
        )}

        {/* ── Create Officer Panel ────────────────────────────────────── */}
        {showCreate && (
          <div style={S.createPanel}>
            <h3 style={S.createTitle}>
              🔒 Create Officer Account
              <span style={S.createSubtitle}>Admin-only · Officers cannot self-register</span>
            </h3>

            <div style={S.infoBox}>
              You can create accounts for <strong>District Collectors</strong>, <strong>Revenue Officers</strong>, and <strong>Surveyors</strong>.
              Citizens register themselves. This action is audited.
            </div>

            {formErr && <div style={S.formErr}>{formErr}</div>}

            <form onSubmit={handleCreate} autoComplete="off">
              {/* Row 1: Role */}
              <div style={S.formSection}>
                <label style={S.sectionLabel}>Account Role <span style={S.req}>*</span></label>
                <div style={S.roleGrid}>
                  {OFFICER_ROLES.map(r => (
                    <label key={r.value} style={S.roleOption(form.role === r.value)}>
                      <input type="radio" name="role" value={r.value}
                        checked={form.role === r.value} onChange={setF("role")} />
                      <span style={{ marginLeft: 6, fontWeight: form.role === r.value ? 700 : 400 }}>
                        {r.label}
                      </span>
                    </label>
                  ))}
                </div>
              </div>

              {/* Row 2: Personal info */}
              <div style={S.grid2}>
                <div style={S.fieldGroup}>
                  <label style={S.label}>Full Name <span style={S.req}>*</span></label>
                  <input style={S.input} value={form.full_name} onChange={setF("full_name")}
                    placeholder="e.g. Balwinder Singh Sodhi" required />
                </div>
                <div style={S.fieldGroup}>
                  <label style={S.label}>Phone Number</label>
                  <input style={S.input} value={form.phone} onChange={setF("phone")}
                    placeholder="e.g. 9814001001" type="tel" />
                </div>
              </div>

              {/* Row 3: Login credentials */}
              <div style={S.grid2}>
                <div style={S.fieldGroup}>
                  <label style={S.label}>Email Address <span style={S.req}>*</span></label>
                  <input style={S.input} value={form.email} onChange={setF("email")}
                    placeholder="officer@example.in" type="email" required autoComplete="new-email" />
                </div>
                <div style={S.fieldGroup}>
                  <label style={S.label}>Username <span style={S.req}>*</span></label>
                  <input style={S.input} value={form.username} onChange={setF("username")}
                    placeholder="e.g. balwinder_sodhi" required autoComplete="new-username" />
                </div>
              </div>

              {/* Row 4: Password */}
              <div style={S.grid2}>
                <div style={S.fieldGroup}>
                  <label style={S.label}>Password <span style={S.req}>*</span></label>
                  <input style={S.input} value={form.password} onChange={setF("password")}
                    placeholder="Minimum 8 characters" type="password" required autoComplete="new-password" />
                </div>
                <div style={S.fieldGroup}>
                  <label style={S.label}>Confirm Password <span style={S.req}>*</span></label>
                  <input style={S.input} value={form.confirmPassword} onChange={setF("confirmPassword")}
                    placeholder="Re-enter password" type="password" required autoComplete="new-password" />
                </div>
              </div>

              {/* Row 5: Officer details (optional) */}
              <div style={S.grid3}>
                <div style={S.fieldGroup}>
                  <label style={S.label}>Designation</label>
                  <input style={S.input} value={form.designation} onChange={setF("designation")}
                    placeholder="e.g. Revenue Officer" />
                </div>
                <div style={S.fieldGroup}>
                  <label style={S.label}>Department</label>
                  <input style={S.input} value={form.department} onChange={setF("department")}
                    placeholder="e.g. Revenue Department" />
                </div>
                <div style={S.fieldGroup}>
                  <label style={S.label}>Employee ID</label>
                  <input style={S.input} value={form.employee_id} onChange={setF("employee_id")}
                    placeholder="e.g. RO-PB-006" />
                </div>
              </div>

              <div style={{ display: "flex", gap: "0.75rem", marginTop: "0.5rem" }}>
                <button type="submit" style={S.submitBtn} disabled={creating}>
                  {creating ? "Creating Account…" : "✓ Create Account"}
                </button>
                <button type="button" style={S.cancelBtn}
                  onClick={() => { setShowCreate(false); setForm(BLANK_FORM); setFormErr(""); }}>
                  Cancel
                </button>
              </div>
            </form>
          </div>
        )}

        {/* ── Users table ─────────────────────────────────────────────── */}
        <div style={S.card}>
          <table style={S.table}>
            <thead>
              <tr>
                <th style={S.th}>User</th>
                <th style={S.th}>Role</th>
                <th style={S.th}>Status</th>
                <th style={S.th}>Registered</th>
                <th style={S.th}>Actions</th>
              </tr>
            </thead>
            <tbody>
              {loading && <tr><td colSpan={5} style={S.td}>Loading users…</td></tr>}
              {!loading && users.length === 0 && <tr><td colSpan={5} style={S.td}>No users found.</td></tr>}
              {users.map(u => (
                <tr key={u._id} style={S.tr(u._id === user?._id)}>
                  <td style={S.td}>
                    <div style={{ fontWeight: 600 }}>{u.full_name || u.username || "—"}</div>
                    <div style={{ fontSize: "0.75rem", color: "#6b7280" }}>{u.email}</div>
                  </td>
                  <td style={S.td}>
                    <select style={S.roleSelect} value={u.role}
                      disabled={busyId === u._id || u._id === user?._id}
                      onChange={e => changeRole(u, e.target.value)}>
                      {ALL_ROLES.map(r => <option key={r} value={r}>{r.replace(/_/g, " ")}</option>)}
                    </select>
                  </td>
                  <td style={S.td}>
                    <span style={{ ...S.badge, background: ROLE_COLORS[u.role] || "#6b7280", marginBottom: 4, display: "inline-block" }}>
                      {u.role?.replace(/_/g, " ")}
                    </span>
                    <br />
                    <span style={{ ...S.badge, background: u.is_active ? "#2d6a4f" : "#9ca3af", fontSize: "0.68rem" }}>
                      {u.is_active ? "Active" : "Inactive"}
                    </span>
                  </td>
                  <td style={S.td}>{u.created_at ? new Date(u.created_at).toLocaleDateString("en-IN") : "—"}</td>
                  <td style={S.td}>
                    <button style={u.is_active ? S.deactivateBtn : S.activateBtn}
                      disabled={busyId === u._id || u._id === user?._id}
                      onClick={() => toggleActive(u)}>
                      {u.is_active ? "Deactivate" : "Activate"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        {/* ── Pagination ──────────────────────────────────────────────── */}
        <div style={S.pager}>
          <button style={S.pageBtn} disabled={page <= 1} onClick={() => setPage(p => p - 1)}>← Prev</button>
          <span style={S.pageInfo}>Page {page} of {totalPages} · {total} users</span>
          <button style={S.pageBtn} disabled={page >= totalPages} onClick={() => setPage(p => p + 1)}>Next →</button>
        </div>
      </div>
    </div>
  );
}

const S = {
  page:       { padding: "1.5rem", maxWidth: 1200, margin: "0 auto" },
  headerRow:  { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", flexWrap: "wrap", gap: "0.75rem" },
  heading:    { fontSize: "1.4rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  select:     { padding: "0.4rem 0.6rem", borderRadius: 6, border: "1px solid #d1d5db", fontSize: "0.85rem" },
  createBtn:  { padding: "0.5rem 1.1rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 7, cursor: "pointer", fontWeight: 600, fontSize: "0.875rem" },
  banner:     { borderRadius: 7, padding: "8px 14px", marginBottom: "0.75rem", display: "flex", alignItems: "center" },

  // Create-officer panel
  createPanel:  { background: "#fff", borderRadius: 10, padding: "1.5rem", boxShadow: "0 2px 12px rgba(0,0,0,0.1)", marginBottom: "1.25rem", border: "2px solid #1a365d" },
  createTitle:  { fontWeight: 700, color: "#1a365d", fontSize: "1.05rem", margin: "0 0 0.75rem", display: "flex", alignItems: "center", gap: "0.75rem" },
  createSubtitle:{ fontSize: "0.78rem", fontWeight: 400, color: "#6b7280" },
  infoBox:    { background: "#eff6ff", border: "1px solid #bfdbfe", borderRadius: 7, padding: "8px 12px", fontSize: "0.82rem", color: "#1e40af", marginBottom: "1rem" },
  formErr:    { background: "#fee2e2", border: "1px solid #fca5a5", borderRadius: 7, padding: "8px 12px", fontSize: "0.82rem", color: "#991b1b", marginBottom: "0.75rem" },
  formSection:{ marginBottom: "1rem" },
  sectionLabel:{ display: "block", fontSize: "0.82rem", fontWeight: 600, color: "#374151", marginBottom: "0.4rem" },
  roleGrid:   { display: "flex", gap: "0.75rem", flexWrap: "wrap" },
  roleOption: (active) => ({
    display: "flex", alignItems: "center", padding: "0.5rem 1rem",
    border: `2px solid ${active ? "#1a365d" : "#d1d5db"}`,
    borderRadius: 7, cursor: "pointer", fontSize: "0.875rem",
    background: active ? "#eff6ff" : "#fff", userSelect: "none",
  }),
  grid2:      { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "0.75rem", marginBottom: "0.75rem" },
  grid3:      { display: "grid", gridTemplateColumns: "1fr 1fr 1fr", gap: "0.75rem", marginBottom: "0.75rem" },
  fieldGroup: { display: "flex", flexDirection: "column" },
  label:      { fontSize: "0.82rem", fontWeight: 600, color: "#374151", marginBottom: 3 },
  req:        { color: "#e53e3e" },
  input:      { padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.875rem", width: "100%", boxSizing: "border-box" },
  submitBtn:  { padding: "0.55rem 1.5rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 7, cursor: "pointer", fontWeight: 600, fontSize: "0.9rem" },
  cancelBtn:  { padding: "0.55rem 1.1rem", background: "#f1f5f9", color: "#374151", border: "1px solid #e2e8f0", borderRadius: 7, cursor: "pointer", fontSize: "0.875rem" },

  // Table
  card:       { background: "#fff", borderRadius: 10, padding: "1rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", overflowX: "auto" },
  table:      { width: "100%", borderCollapse: "collapse", minWidth: 700 },
  th:         { textAlign: "left", fontSize: "0.78rem", textTransform: "uppercase", color: "#6b7280", padding: "0.5rem 0.75rem", borderBottom: "2px solid #e5e7eb" },
  td:         { padding: "0.6rem 0.75rem", borderBottom: "1px solid #f3f4f6", fontSize: "0.85rem", verticalAlign: "middle" },
  tr:         (me) => (me ? { background: "#fefce8" } : {}),
  badge:      { color: "#fff", padding: "2px 8px", borderRadius: 12, fontSize: "0.72rem", fontWeight: 600 },
  roleSelect: { padding: "0.25rem 0.4rem", borderRadius: 6, border: "1px solid #d1d5db", fontSize: "0.8rem", background: "#fff" },
  activateBtn:   { padding: "0.3rem 0.8rem", background: "#2d6a4f", color: "#fff", border: "none", borderRadius: 5, cursor: "pointer", fontSize: "0.78rem" },
  deactivateBtn: { padding: "0.3rem 0.8rem", background: "#fee2e2", color: "#dc2626", border: "1px solid #fca5a5", borderRadius: 5, cursor: "pointer", fontSize: "0.78rem" },
  pager:      { display: "flex", alignItems: "center", gap: "1rem", marginTop: "1rem", justifyContent: "center" },
  pageBtn:    { padding: "0.35rem 1rem", background: "#f1f5f9", border: "1px solid #e2e8f0", borderRadius: 5, cursor: "pointer", fontSize: "0.85rem" },
  pageInfo:   { fontSize: "0.85rem", color: "#6b7280" },
};
