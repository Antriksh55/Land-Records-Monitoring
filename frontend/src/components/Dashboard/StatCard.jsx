import React from "react";

export default function StatCard({ title, value, color = "#1a365d" }) {
  return (
    <div style={{ ...styles.card, borderLeft: `4px solid ${color}` }}>
      <p style={styles.title}>{title}</p>
      <p style={{ ...styles.value, color }}>{value ?? "—"}</p>
    </div>
  );
}

const styles = {
  card: {
    background: "#fff",
    borderRadius: 8,
    padding: "1.25rem 1.5rem",
    boxShadow: "0 1px 6px rgba(0,0,0,0.08)",
    minWidth: 180,
  },
  title: { color: "#6b7280", fontSize: "0.85rem", marginBottom: 8 },
  value: { fontSize: "2rem", fontWeight: 700 },
};
