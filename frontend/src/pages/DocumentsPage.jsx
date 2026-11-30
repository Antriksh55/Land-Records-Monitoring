import React, { useEffect, useState, useRef } from "react";
import Navbar from "../components/Dashboard/Navbar";
import { listDocuments, uploadDocument, verifyDocument } from "../api/documents";
import { useAuthStore } from "../store/authStore";

export default function DocumentsPage() {
  const { user } = useAuthStore();
  const [docs, setDocs] = useState([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [uploadForm, setUploadForm] = useState({ parcel_id: "", document_type: "title_deed" });
  const fileRef = useRef();
  const isOfficer = ["revenue_officer", "district_collector", "admin"].includes(user?.role);

  const fetch = async () => {
    setLoading(true);
    try {
      const res = await listDocuments({ page, page_size: 20 });
      setDocs(res.data.data.results || []);
      setTotal(res.data.data.total || 0);
    } finally { setLoading(false); }
  };

  useEffect(() => { fetch(); }, [page]);

  const handleUpload = async (e) => {
    e.preventDefault();
    const file = fileRef.current?.files[0];
    if (!file || !uploadForm.parcel_id) return;
    const fd = new FormData();
    fd.append("file", file);
    fd.append("parcel_id", uploadForm.parcel_id);
    fd.append("document_type", uploadForm.document_type);
    setUploading(true);
    try {
      await uploadDocument(fd);
      setUploadForm({ parcel_id: "", document_type: "title_deed" });
      fileRef.current.value = "";
      fetch();
    } catch (err) {
      alert(err.response?.data?.message || "Upload failed.");
    } finally { setUploading(false); }
  };

  return (
    <div>
      <Navbar />
      <div style={styles.page}>
        <h1 style={styles.heading}>Land Documents</h1>

        <div style={styles.uploadCard}>
          <h2 style={styles.subheading}>Upload Document</h2>
          <form onSubmit={handleUpload} style={styles.form}>
            <input style={styles.input} placeholder="Parcel Object ID" value={uploadForm.parcel_id} onChange={e => setUploadForm({ ...uploadForm, parcel_id: e.target.value })} required />
            <select style={styles.select} value={uploadForm.document_type} onChange={e => setUploadForm({ ...uploadForm, document_type: e.target.value })}>
              <option value="title_deed">Title Deed</option>
              <option value="survey_map">Survey Map</option>
              <option value="mutation_deed">Mutation Deed</option>
              <option value="court_order">Court Order</option>
              <option value="other">Other</option>
            </select>
            <input type="file" ref={fileRef} accept=".pdf,.jpg,.jpeg,.png,.tiff" required />
            <button type="submit" style={styles.btn} disabled={uploading}>{uploading ? "Uploading…" : "Upload"}</button>
          </form>
        </div>

        {loading ? <p>Loading…</p> : (
          <div style={styles.tableWrapper}>
            <table style={styles.table}>
              <thead>
                <tr>{["Filename", "Type", "Size", "Verified", "Uploaded At", "Actions"].map(h => <th key={h} style={styles.th}>{h}</th>)}</tr>
              </thead>
              <tbody>
                {docs.map(d => (
                  <tr key={d._id} style={styles.tr}>
                    <td style={styles.td}>{d.original_filename}</td>
                    <td style={styles.td}>{d.document_type}</td>
                    <td style={styles.td}>{d.file_size_bytes ? `${(d.file_size_bytes / 1024).toFixed(1)} KB` : "—"}</td>
                    <td style={styles.td}>{d.is_verified ? <span style={{ color: "#2d6a4f" }}>✓ Yes</span> : <span style={{ color: "#9ca3af" }}>No</span>}</td>
                    <td style={styles.td}>{d.created_at ? new Date(d.created_at).toLocaleDateString() : "—"}</td>
                    <td style={styles.td}>
                      {isOfficer && !d.is_verified && (
                        <button style={styles.actionBtn} onClick={async () => { await verifyDocument(d._id); fetch(); }}>Verify</button>
                      )}
                    </td>
                  </tr>
                ))}
                {docs.length === 0 && <tr><td colSpan={6} style={{ ...styles.td, textAlign: "center", color: "#9ca3af" }}>No documents found</td></tr>}
              </tbody>
            </table>
            <div style={styles.pagination}>
              <button disabled={page === 1} onClick={() => setPage(p => p - 1)} style={styles.pageBtn}>← Prev</button>
              <span style={{ padding: "0 1rem" }}>Page {page} · {total} total</span>
              <button disabled={page * 20 >= total} onClick={() => setPage(p => p + 1)} style={styles.pageBtn}>Next →</button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

const styles = {
  page: { padding: "2rem" },
  heading: { fontSize: "1.5rem", fontWeight: 700, color: "#1a365d", marginBottom: "1.25rem" },
  uploadCard: { background: "#fff", borderRadius: 8, padding: "1.25rem", boxShadow: "0 1px 6px rgba(0,0,0,0.08)", marginBottom: "1.5rem" },
  subheading: { fontSize: "1rem", fontWeight: 600, marginBottom: "0.75rem" },
  form: { display: "flex", gap: "0.75rem", flexWrap: "wrap", alignItems: "center" },
  input: { padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6, minWidth: 200 },
  select: { padding: "0.4rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 6 },
  btn: { padding: "0.4rem 1rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer" },
  tableWrapper: { background: "#fff", borderRadius: 8, boxShadow: "0 1px 6px rgba(0,0,0,0.08)", overflow: "auto" },
  table: { width: "100%", borderCollapse: "collapse" },
  th: { padding: "0.75rem 1rem", background: "#f9fafb", textAlign: "left", fontSize: "0.8rem", color: "#6b7280", fontWeight: 600, borderBottom: "1px solid #e5e7eb" },
  tr: { borderBottom: "1px solid #f3f4f6" },
  td: { padding: "0.75rem 1rem", fontSize: "0.875rem" },
  actionBtn: { padding: "3px 10px", background: "#2d6a4f", color: "#fff", border: "none", borderRadius: 4, cursor: "pointer", fontSize: "0.8rem" },
  pagination: { display: "flex", alignItems: "center", justifyContent: "center", padding: "1rem", fontSize: "0.875rem" },
  pageBtn: { padding: "0.3rem 0.75rem", border: "1px solid #d1d5db", borderRadius: 4, cursor: "pointer", background: "#fff" },
};
