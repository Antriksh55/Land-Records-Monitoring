/**
 * UsersPage — admin-only user management.
 *
 * Lists all users with role filter + pagination. Supports:
 *   - Activate / deactivate accounts
 *   - Change roles (audited as CRITICAL on the backend)
 * Routes: /users
 */
import React, { useEffect, useState, useCallback } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { listUsers, updateUser } from "../api/auth";
import { useAuthStore } from "../store/authStore";

const ROLES       = ["admin", "district_collector", "revenue_officer", "surveyor", "citizen"];
const ROLE_COLORS = {
  admin: "#7c3aed", district_collector: "#0369a1", revenue_officer: "#0f766e",
  surveyor: "#b45309", citizen: "#2d6a4f",
};

const PAGE_SIZE = 20;

export default function UsersPage() {
  const navigate = useNavigate();
  const { user } = useAuthStore();

  const [users, setUsers]       = useState([]);
  const [total, setTotal]       = useState(0);
  const [page, setPage]         = useState(1);
  const [role, setRole]         = useState("");
  const [loading, setLoading]   = useState(true);
  const [msg, setMsg]           = useState("");
  const [busyId, setBusyId]     = useState(null);

  const load = useCallback(async (p = page, r = role) => {
    setLoading(true);
    try {
      const params = { page: p, page_size: PAGE_SIZE };
      if (r) params.role = r;
      const res = await listUsers(params);
      setUsers(res.data.data.results || []);
      setTotal(res.data.data.total || 0);
    } catch (err) {
      setMsg(err.response?.data?.message || "Failed to load users.");
    } finally { setLoading(false); }
  }, [page, role]);

  useEffect(() => { load(page, role); }, [page, role]);

  const toggleActive = async (u) => {
    setBusyId(u._id);
    try {
      await updateUser(u._id, { is_active: !u.is_active });
      setMsg(`${u.email} ${u.is_active ? "deactivated" : "activated"}.`);
      load();
    } catch (err) { setMsg(err.response?.data?.message || "Update failed."); }
    finally { setBusyId(null); }
  };

  const changeRole = async (u, newRole) => {
    if (newRole === u.role) return;
    if (!window.confirm(`Change role of ${u.email} from ${u.role} to ${newRole}? This is a CRITICAL audited action.`)) return;
    setBusyId(u._id);
    try {
      await updateUser(u._id, { role: newRole });
      setMsg(`Role of ${u.email} changed to ${newRole}.`);
      load();
    } catch (err) { setMsg(err.response?.data?.message || "Role change failed."); }
    finally { setBusyId(null); }
  };

  const totalPages = Math.max(1, Math.ceil(total / PAGE_SIZE));

  return (
    <div>
      <Navbar />
      <div style={S.page}>
        <div style={S.headerRow}>
          <h1 style={S.heading}>👥 User Management</h1>
          <div style={S.filters}>
            <select style={S.select} value={role}
              onChange={e => { setRole(e.target.value); setPage(1); }}>
              <option value="">All roles ({total})</option>
              {ROLES.map(r => <option key={r} value={r}>{r.replace(/_/g, " ")}</option>)}
            </select>
          </div>
        </div>

        {msg && (
          <div style={S.banner}>
            {msg}
            <button style={{ background: "none", border: "none", cursor: "pointer", marginLeft: "auto" }}
              onClick={() => setMsg("")}>✕</button>
          </div>
        )}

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
              {loading && (
                <tr><td colSpan={5} style={S.td}>Loading users…</td></tr>
              )}
              {!loading && users.length === 0 && (
                <tr><td colSpan={5} style={S.td}>No users found.</td></tr>
              )}
              {users.map(u => (
                <tr key={u._id} style={S.tr(u._id === user?._id)}>
                  <td style={S.td}>
                    <div style={{ fontWeight: 600 }}>{u.full_name || u.username || "—"}</div>
                    <div style={{ fontSize: "0.75rem", color: "#6b7280" }}>{u.email}</div>
                  </td>
                  <td style={S.td}>
                    <select style={S.roleSelect} value={u.role} disabled={busyId === u._id || u._id === user?._id}
                      onChange={e => changeRole(u, e.target.value)}>
                      {ROLES.map(r => <option key={r} value={r}>{r.replace(/_/g, " ")}</option>)}
                    </select>
                  </td>
                  <td style={S.td}>
                    <span style={{ ...S.badge, background: u.is_active ? "#2d6a4f" : "#9ca3af" }}>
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
  page:      { padding: "1.5rem", maxWidth: 1200, margin: "0 auto" },
  headerRow: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "1rem", flexWrap: "wrap", gap: "0.75rem" },
  heading:   { fontSize: "1.4rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  filters:   { display: "flex", gap: "0.5rem" },
  select:    { padding: "0.4rem 0.6rem", borderRadius: 6, border: "1px solid #d1d5db", fontSize: "0.85rem" },
  roleSelect:{ padding: "0.25rem 0.4rem", borderRadius: 6, border: "1px solid #d1d5db", fontSize: "0.8rem", background: "#fff" },
  banner:    { background: "#dcfce7", border: "1px solid #86efac", color: "#166534", borderRadius: 7, padding: "8px 14px", marginBottom: "0.75rem", display: "flex", alignItems: "center" },
  card:      { background: "#fff", borderRadius: 10, padding: "1rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", overflowX: "auto" },
  table:     { width: "100%", borderCollapse: "collapse", minWidth: 700 },
  th:        { textAlign: "left", fontSize: "0.78rem", textTransform: "uppercase", color: "#6b7280", padding: "0.5rem 0.75rem", borderBottom: "2px solid #e5e7eb" },
  td:        { padding: "0.6rem 0.75rem", borderBottom: "1px solid #f3f4f6", fontSize: "0.85rem", verticalAlign: "middle" },
  tr:        (me) => (me ? { background: "#fefce8" } : {}),
  badge:     { color: "#fff", padding: "2px 8px", borderRadius: 12, fontSize: "0.72rem", fontWeight: 600 },
  activateBtn:   { padding: "0.3rem 0.8rem", background: "#2d6a4f", color: "#fff", border: "none", borderRadius: 5, cursor: "pointer", fontSize: "0.78rem" },
  deactivateBtn: { padding: "0.3rem 0.8rem", background: "#fee2e2", color: "#dc2626", border: "1px solid #fca5a5", borderRadius: 5, cursor: "pointer", fontSize: "0.78rem" },
  pager:     { display: "flex", alignItems: "center", gap: "1rem", marginTop: "1rem", justifyContent: "center" },
  pageBtn:   { padding: "0.35rem 1rem", background: "#f1f5f9", border: "1px solid #e2e8f0", borderRadius: 5, cursor: "pointer", fontSize: "0.85rem" },
  pageInfo:  { fontSize: "0.85rem", color: "#6b7280" },
};
