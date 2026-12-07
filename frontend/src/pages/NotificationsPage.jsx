/**
 * NotificationsPage — shows all notifications with smart navigation.
 *
 * Every notification has a ref_type and ref_id.
 * Clicking "Go to" routes directly to the relevant page:
 *   mutation  → /mutations/:id
 *   dispute   → /disputes/:id
 *   survey    → /surveys/:id
 *   document  → /documents
 *   land_records → /parcels
 *   otherwise → stays on page, shows full message
 */
import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import Navbar from "../components/Dashboard/Navbar";
import { getNotifications, markNotificationRead } from "../api/analytics";

const TYPE_ICONS = {
  mutation:     "📝",
  dispute:      "⚖️",
  survey:       "📐",
  document:     "📄",
  land_records: "🏡",
  escalation:   "🚨",
  system:       "🔔",
  default:      "📬",
};

const TYPE_ROUTES = {
  mutation:   (id) => `/mutations/${id}`,
  dispute:    (id) => `/disputes/${id}`,
  survey:     (id) => `/surveys/${id}`,
  document:   ()   => `/documents`,
  escalation: (id) => `/dc/escalations`,   // DC escalation queue
};

export default function NotificationsPage() {
  const navigate = useNavigate();

  const [notifications, setNotifications] = useState([]);
  const [loading,       setLoading]       = useState(true);
  const [filter,        setFilter]        = useState("all"); // all | unread
  const [expanded,      setExpanded]      = useState(null);

  const load = async () => {
    setLoading(true);
    try {
      const r = await getNotifications(filter === "unread");
      setNotifications(r.data.data || []);
    } catch (e) { console.error(e); }
    finally { setLoading(false); }
  };

  useEffect(() => { load(); }, [filter]);

  const handleRead = async (notif) => {
    // Mark read
    if (!notif.is_read) {
      try { await markNotificationRead(notif._id); } catch {}
    }
    // Navigate to the relevant page
    const route = TYPE_ROUTES[notif.ref_type];
    if (route && notif.ref_id) {
      navigate(route(notif.ref_id));
    } else {
      // No route — toggle expanded to show full message
      setExpanded(expanded === notif._id ? null : notif._id);
    }
    // Refresh unread count
    load();
  };

  const handleMarkAllRead = async () => {
    const unread = notifications.filter(n => !n.is_read);
    await Promise.all(unread.map(n => markNotificationRead(n._id).catch(() => {})));
    load();
  };

  const unreadCount = notifications.filter(n => !n.is_read).length;

  return (
    <div>
      <Navbar />
      <div style={S.page}>
        <div style={S.header}>
          <div>
            <h1 style={S.heading}>🔔 Notifications</h1>
            {unreadCount > 0 && (
              <p style={{ color: "#6b7280", fontSize: "0.875rem", marginTop: 2 }}>
                {unreadCount} unread notification{unreadCount !== 1 ? "s" : ""}
              </p>
            )}
          </div>
          <div style={{ display: "flex", gap: "0.5rem", alignItems: "center" }}>
            <select style={S.select} value={filter} onChange={e => setFilter(e.target.value)}>
              <option value="all">All Notifications</option>
              <option value="unread">Unread Only</option>
            </select>
            {unreadCount > 0 && (
              <button style={S.markAllBtn} onClick={handleMarkAllRead}>
                Mark All Read
              </button>
            )}
          </div>
        </div>

        {loading ? (
          <p style={{ color: "#6b7280" }}>Loading notifications…</p>
        ) : notifications.length === 0 ? (
          <div style={S.empty}>
            <div style={{ fontSize: "3rem", marginBottom: "0.5rem" }}>🔕</div>
            <p style={{ color: "#6b7280" }}>No notifications{filter === "unread" ? " — you're all caught up!" : " yet."}</p>
          </div>
        ) : (
          <div style={S.list}>
            {notifications.map(n => {
              const icon = TYPE_ICONS[n.ref_type] || TYPE_ICONS.default;
              const hasRoute = TYPE_ROUTES[n.ref_type] && n.ref_id;
              const isExpanded = expanded === n._id;

              return (
                <div key={n._id} style={{ ...S.card, ...(n.is_read ? {} : S.cardUnread) }}>
                  <div style={S.cardTop}>
                    {/* Icon + content */}
                    <div style={S.iconWrap}>{icon}</div>
                    <div style={S.content}>
                      <div style={S.title}>
                        {!n.is_read && <span style={S.unreadDot} />}
                        {n.title}
                      </div>
                      <div style={S.message}>
                        {isExpanded ? n.message : (
                          n.message?.length > 100 ? n.message.substring(0, 100) + "…" : n.message
                        )}
                      </div>
                      <div style={S.meta}>
                        <span style={{ ...S.typeBadge }}>
                          {n.ref_type?.replace(/_/g, " ") || "general"}
                        </span>
                        <span style={S.time}>
                          {n.created_at ? new Date(n.created_at).toLocaleString("en-IN", {
                            day: "2-digit", month: "short", year: "numeric",
                            hour: "2-digit", minute: "2-digit"
                          }) : ""}
                        </span>
                      </div>
                    </div>

                    {/* Actions */}
                    <div style={S.actions}>
                      {hasRoute ? (
                        <button style={S.goBtn} onClick={() => handleRead(n)}>
                          {n.is_read ? "Open →" : "View →"}
                        </button>
                      ) : (
                        <button style={S.expandBtn} onClick={() => handleRead(n)}>
                          {isExpanded ? "▲ Less" : "▼ More"}
                        </button>
                      )}
                      {!n.is_read && (
                        <button style={S.readBtn}
                          onClick={async e => { e.stopPropagation(); await markNotificationRead(n._id); load(); }}>
                          ✓ Mark Read
                        </button>
                      )}
                    </div>
                  </div>

                  {/* Expanded full message (when no route) */}
                  {isExpanded && !hasRoute && (
                    <div style={S.expanded}>{n.message}</div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

const S = {
  page:   { padding: "1.5rem", maxWidth: 900, margin: "0 auto" },
  header: { display: "flex", justifyContent: "space-between", alignItems: "flex-start", marginBottom: "1.25rem", flexWrap: "wrap", gap: "0.5rem" },
  heading: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", margin: 0 },
  select: { padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, fontSize: "0.875rem" },
  markAllBtn: { padding: "0.4rem 1rem", background: "#f1f5f9", color: "#374151", border: "1px solid #e2e8f0", borderRadius: 6, cursor: "pointer", fontSize: "0.8rem" },
  empty:  { textAlign: "center", padding: "3rem", color: "#9ca3af" },
  list:   { display: "flex", flexDirection: "column", gap: "0.6rem" },
  card:   { background: "#fff", borderRadius: 10, padding: "1rem 1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.07)", border: "1px solid #e5e7eb" },
  cardUnread: { borderLeft: "4px solid #1a365d", background: "#f8faff" },
  cardTop:{ display: "flex", gap: "0.75rem", alignItems: "flex-start" },
  iconWrap: { fontSize: "1.5rem", flexShrink: 0, marginTop: 2 },
  content:  { flex: 1, minWidth: 0 },
  title:    { fontWeight: 700, fontSize: "0.9rem", color: "#1a365d", display: "flex", alignItems: "center", gap: "0.4rem", marginBottom: 2 },
  unreadDot: { width: 8, height: 8, borderRadius: "50%", background: "#2563eb", flexShrink: 0 },
  message:  { fontSize: "0.825rem", color: "#374151", lineHeight: 1.5, marginBottom: 4 },
  meta:     { display: "flex", alignItems: "center", gap: "0.5rem", flexWrap: "wrap" },
  typeBadge:{ background: "#ede9fe", color: "#5b21b6", padding: "1px 7px", borderRadius: 10, fontSize: "0.72rem", textTransform: "capitalize" },
  time:     { fontSize: "0.72rem", color: "#9ca3af" },
  actions:  { display: "flex", flexDirection: "column", gap: "0.3rem", flexShrink: 0 },
  goBtn:    { padding: "4px 12px", background: "#1a365d", color: "#fff", border: "none", borderRadius: 5, cursor: "pointer", fontSize: "0.8rem", fontWeight: 600, whiteSpace: "nowrap" },
  expandBtn:{ padding: "4px 10px", background: "#f1f5f9", color: "#374151", border: "1px solid #e2e8f0", borderRadius: 5, cursor: "pointer", fontSize: "0.78rem", whiteSpace: "nowrap" },
  readBtn:  { padding: "3px 8px", background: "none", color: "#9ca3af", border: "1px solid #e5e7eb", borderRadius: 5, cursor: "pointer", fontSize: "0.75rem", whiteSpace: "nowrap" },
  expanded: { background: "#f8fafc", borderRadius: 7, padding: "0.75rem", fontSize: "0.85rem", lineHeight: 1.6, marginTop: "0.5rem", color: "#374151" },
};
