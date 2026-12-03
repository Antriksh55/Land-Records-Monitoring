/**
 * LandingPage — public homepage for BHU-SETU.
 *
 * Anyone can:
 *   - Learn about BHU-SETU
 *   - Search land parcels by ULPIN / Khasra / Khata / Survey / Village
 *   - View limited public parcel information
 *   - Open the parcel on the public GIS map
 *   - Navigate to Login / Register
 *
 * No authentication required for this page.
 */
import React, { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { publicSearch, publicStats } from "../api/public";
import PublicParcelCard from "../components/Public/PublicParcelCard";

const SEARCH_MODES = [
  { value: "q",       label: "Any Identifier" },
  { value: "ulpin",   label: "ULPIN" },
  { value: "khasra",  label: "Khasra No." },
  { value: "khata",   label: "Khata No." },
  { value: "survey",  label: "Survey No." },
  { value: "village", label: "Village Name" },
];

export default function LandingPage() {
  const navigate = useNavigate();

  const [stats,       setStats]       = useState(null);
  const [searchMode,  setSearchMode]  = useState("q");
  const [searchInput, setSearchInput] = useState("");
  const [results,     setResults]     = useState(null);
  const [total,       setTotal]       = useState(0);
  const [page,        setPage]        = useState(1);
  const [loading,     setLoading]     = useState(false);
  const [searchError, setSearchError] = useState("");
  const [selectedParcel, setSelectedParcel] = useState(null);
  const resultsRef = useRef(null);

  useEffect(() => {
    publicStats().then(r => setStats(r.data.data)).catch(() => {});
  }, []);

  const doSearch = async (p = 1) => {
    if (!searchInput.trim()) { setSearchError("Enter a search term."); return; }
    setSearchError(""); setLoading(true); setSelectedParcel(null);
    try {
      const params = { [searchMode]: searchInput.trim(), page: p, page_size: 10 };
      const r = await publicSearch(params);
      setResults(r.data.data);
      setTotal(r.data.meta?.total || 0);
      setPage(p);
      setTimeout(() => resultsRef.current?.scrollIntoView({ behavior: "smooth" }), 100);
    } catch (err) {
      setSearchError(err.response?.data?.message || "Search failed. Please try again.");
      setResults([]);
    } finally { setLoading(false); }
  };

  const handleViewOnMap = (parcel) => {
    navigate(`/public/map?parcel=${parcel._id}`);
  };

  return (
    <div style={S.root}>
      {/* ── Top Nav ──────────────────────────────────────────────────────── */}
      <nav style={S.nav}>
        <div style={S.navBrand}>
          <span style={S.brandIcon}>🌾</span>
          <span style={S.brandName}>BHU-SETU</span>
          <span style={S.brandTagline}>Digital Land Governance</span>
        </div>
        <div style={S.navLinks}>
          <a href="#about"    style={S.navLink}>About</a>
          <a href="#services" style={S.navLink}>Services</a>
          <a href="#search"   style={S.navLink}>Search</a>
          <button style={S.trackNavBtn} onClick={() => navigate("/track")}>📋 Track Request</button>
          <button style={S.loginBtn} onClick={() => navigate("/login")}>Login</button>
          <button style={S.registerBtn} onClick={() => navigate("/register")}>Register</button>
        </div>
      </nav>

      {/* ── Hero ─────────────────────────────────────────────────────────── */}
      <section style={S.hero}>
        <div style={S.heroContent}>
          <div style={S.heroBadge}>Government of Punjab — DEMO PLATFORM</div>
          <h1 style={S.heroTitle}>BHU-SETU</h1>
          <p style={S.heroSubtitle}>
            Integrated GIS-Based Digital Public Infrastructure for Land Governance
          </p>
          <p style={S.heroDesc}>
            Search land records using ULPIN, Khasra Number, Khata Number or Survey Number.
            View parcel boundaries on interactive maps. Transparent, accessible and secure.
          </p>
          <div style={S.heroBtns}>
            <button style={S.heroPrimaryBtn} onClick={() => document.getElementById("search").scrollIntoView({ behavior: "smooth" })}>
              🔍 Search Land Records
            </button>
            <button style={S.heroSecondaryBtn} onClick={() => navigate("/public/map")}>
              🗺 View Map
            </button>
            <button style={S.heroTrackBtn} onClick={() => navigate("/track")}>
              📋 Track Your Request
            </button>
            <button style={S.heroLoginBtn} onClick={() => navigate("/login")}>
              Login / Register →
            </button>
          </div>
        </div>

        {/* Stats */}
        {stats && (
          <div style={S.statsRow}>
            {[
              ["🏘", stats.total_parcels,   "Land Parcels"],
              ["🗺", stats.parcels_mapped,   "Parcels Mapped"],
              ["🏡", stats.total_villages,  "Villages"],
              ["📍", stats.total_districts, "Districts"],
            ].map(([icon, val, label]) => (
              <div key={label} style={S.statCard}>
                <span style={S.statIcon}>{icon}</span>
                <span style={S.statVal}>{val?.toLocaleString("en-IN") || "—"}</span>
                <span style={S.statLabel}>{label}</span>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* ── About ────────────────────────────────────────────────────────── */}
      <section id="about" style={S.section}>
        <div style={S.sectionInner}>
          <h2 style={S.sectionTitle}>About BHU-SETU</h2>
          <p style={S.sectionText}>
            BHU-SETU (भू-सेतु) is an integrated GIS-based Digital Public Infrastructure for
            Land Governance. It digitises land records, enables ULPIN-based parcel identification,
            streamlines mutation workflows, provides transparent dispute resolution, and makes
            land boundary information accessible to all citizens.
          </p>
          <div style={S.featureGrid}>
            {[
              ["🔍", "ULPIN Search",        "Find any parcel using its Unique Land Parcel Identification Number, Khasra, Khata or Survey number."],
              ["🗺", "GIS Map Viewer",      "View exact parcel boundaries on an interactive map powered by OpenStreetMap and Leaflet."],
              ["📄", "Mutation Workflow",   "Submit and track ownership mutation requests online. Full audit trail preserved."],
              ["⚖", "Dispute Management",  "File and track land disputes. Transparent status tracking at every stage."],
              ["📐", "Survey Integration",  "Surveyors can submit GPS-measured boundaries. Overlap detection prevents conflicts."],
              ["🔒", "Secure & Audited",    "Every action is logged. Role-based access ensures the right people see the right data."],
            ].map(([icon, title, desc]) => (
              <div key={title} style={S.featureCard}>
                <div style={S.featureIcon}>{icon}</div>
                <h3 style={S.featureTitle}>{title}</h3>
                <p style={S.featureDesc}>{desc}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Search ───────────────────────────────────────────────────────── */}
      <section id="search" style={S.searchSection}>
        <div style={S.sectionInner}>
          <h2 style={{ ...S.sectionTitle, color: "#fff" }}>Public Land Record Search</h2>
          <p style={{ color: "rgba(255,255,255,0.75)", textAlign: "center", marginBottom: "1.5rem" }}>
            Search using ULPIN · Khasra No · Khata No · Survey No · Village Name
          </p>

          <div style={S.searchCard}>
            <div style={S.searchRow}>
              <select style={S.modeSelect} value={searchMode} onChange={e => setSearchMode(e.target.value)}>
                {SEARCH_MODES.map(m => <option key={m.value} value={m.value}>{m.label}</option>)}
              </select>
              <input
                style={S.searchInput}
                placeholder={
                  searchMode === "ulpin"   ? "e.g. DPBLDH000200001" :
                  searchMode === "khasra"  ? "e.g. 101/A" :
                  searchMode === "khata"   ? "e.g. K-100" :
                  searchMode === "survey"  ? "e.g. 101/A" :
                  searchMode === "village" ? "e.g. Sahnewal" :
                  "ULPIN, Khasra, Khata, Survey or Village…"
                }
                value={searchInput}
                onChange={e => setSearchInput(e.target.value)}
                onKeyDown={e => e.key === "Enter" && doSearch(1)}
              />
              <button style={S.searchBtn} onClick={() => doSearch(1)} disabled={loading}>
                {loading ? "Searching…" : "🔍 Search"}
              </button>
            </div>
            {searchError && <p style={S.searchError}>{searchError}</p>}
            <p style={S.searchHint}>
              ⓘ Public search shows limited information only. <span style={{ color: "#1a56db", cursor: "pointer" }} onClick={() => navigate("/login")}>Login</span> for full access.
            </p>
          </div>

          {/* Results */}
          <div ref={resultsRef}>
            {results !== null && (
              <div style={S.resultsArea}>
                <div style={S.resultsHeader}>
                  <span style={{ color: "#fff", fontWeight: 600 }}>
                    {total === 0 ? "No parcels found" : `${total} parcel${total !== 1 ? "s" : ""} found`}
                  </span>
                  {total > 0 && (
                    <span style={{ color: "rgba(255,255,255,0.65)", fontSize: "0.85rem" }}>
                      Page {page} of {Math.ceil(total / 10)}
                    </span>
                  )}
                </div>

                {results.map(parcel => (
                  <PublicParcelCard
                    key={parcel._id}
                    parcel={parcel}
                    onViewMap={handleViewOnMap}
                    onLoginRequired={() => navigate("/login")}
                  />
                ))}

                {total > 10 && (
                  <div style={S.pagination}>
                    <button disabled={page === 1} style={S.pageBtn} onClick={() => doSearch(page - 1)}>← Prev</button>
                    <span style={{ color: "#fff", padding: "0 1rem" }}>Page {page} of {Math.ceil(total / 10)}</span>
                    <button disabled={page * 10 >= total} style={S.pageBtn} onClick={() => doSearch(page + 1)}>Next →</button>
                  </div>
                )}
              </div>
            )}
          </div>
        </div>
      </section>

      {/* ── Services ─────────────────────────────────────────────────────── */}
      <section id="services" style={S.section}>
        <div style={S.sectionInner}>
          <h2 style={S.sectionTitle}>Available Services</h2>
          <div style={S.serviceGrid}>
            {[
              { icon: "🔍", title: "Land Record Search",     desc: "Search parcels by ULPIN, Khasra, Khata or Survey number. Free for all.",    public: true  },
              { icon: "🗺", title: "GIS Map Viewer",         desc: "View parcel boundaries on interactive map. No registration needed.",          public: true  },
              { icon: "📝", title: "Mutation Request",       desc: "Submit ownership transfer requests online. Login required.",                  public: false },
              { icon: "⚖", title: "Dispute Filing",         desc: "File and track land boundary or ownership disputes. Login required.",          public: false },
              { icon: "📄", title: "Document Upload",        desc: "Submit title deeds, Jamabandi and other land documents. Login required.",     public: false },
              { icon: "📊", title: "Application Status",    desc: "Track the status of your submitted applications. Login required.",             public: false },
            ].map(svc => (
              <div key={svc.title} style={S.serviceCard}>
                <div style={S.serviceIcon}>{svc.icon}</div>
                <h3 style={S.serviceTitle}>{svc.title}</h3>
                <p style={S.serviceDesc}>{svc.desc}</p>
                {svc.public ? (
                  <span style={S.publicBadge}>✓ Public Access</span>
                ) : (
                  <button style={S.loginRequiredBtn} onClick={() => navigate("/login")}>
                    Login Required →
                  </button>
                )}
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* ── Footer ───────────────────────────────────────────────────────── */}
      <footer style={S.footer}>
        <div style={S.footerInner}>
          <div style={S.footerBrand}>
            <span style={{ fontSize: "1.5rem" }}>🌾</span>
            <div>
              <div style={{ fontWeight: 700, fontSize: "1.1rem" }}>BHU-SETU</div>
              <div style={{ fontSize: "0.8rem", opacity: 0.6 }}>Digital Land Governance — Demo Platform</div>
            </div>
          </div>
          <p style={S.footerNote}>
            ⚠ This is a DEMO platform for academic/project purposes only.
            All data shown is fictional and does not represent actual government land records.
            ULPINs shown are fictional demo identifiers, not officially assigned by DoLR/NIC.
          </p>
          <div style={S.footerLinks}>
            <button style={S.footerBtn} onClick={() => navigate("/login")}>Login</button>
            <button style={S.footerBtn} onClick={() => navigate("/register")}>Register</button>
            <button style={S.footerBtn} onClick={() => navigate("/public/map")}>Map</button>
          </div>
        </div>
      </footer>
    </div>
  );
}

const S = {
  root: { fontFamily: "-apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif", background: "#f8fafc" },

  // Nav
  nav: { display: "flex", alignItems: "center", justifyContent: "space-between", padding: "0 2rem", height: 60, background: "#1a365d", position: "sticky", top: 0, zIndex: 100, boxShadow: "0 2px 8px rgba(0,0,0,0.3)" },
  navBrand: { display: "flex", alignItems: "center", gap: "0.5rem" },
  brandIcon: { fontSize: "1.4rem" },
  brandName: { color: "#fff", fontWeight: 800, fontSize: "1.3rem", letterSpacing: 1 },
  brandTagline: { color: "#93c5fd", fontSize: "0.75rem", marginLeft: "0.5rem", display: "none" },
  navLinks: { display: "flex", alignItems: "center", gap: "0.75rem" },
  navLink: { color: "#cbd5e0", textDecoration: "none", fontSize: "0.875rem", padding: "0.25rem 0.5rem" },
  loginBtn: { padding: "0.4rem 1rem", background: "transparent", color: "#fff", border: "1px solid rgba(255,255,255,0.4)", borderRadius: 6, cursor: "pointer", fontSize: "0.875rem" },
  registerBtn: { padding: "0.4rem 1rem", background: "#2563eb", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontSize: "0.875rem", fontWeight: 600 },
  trackNavBtn: { padding: "0.4rem 1rem", background: "#d97706", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontSize: "0.875rem", fontWeight: 600 },

  // Hero
  hero: { background: "linear-gradient(135deg, #1a365d 0%, #1e3a5f 50%, #2d6a4f 100%)", padding: "4rem 2rem 3rem", textAlign: "center", color: "#fff" },
  heroContent: { maxWidth: 800, margin: "0 auto" },
  heroBadge: { display: "inline-block", background: "rgba(255,255,255,0.15)", borderRadius: 20, padding: "4px 14px", fontSize: "0.78rem", letterSpacing: 1, marginBottom: "1rem", textTransform: "uppercase" },
  heroTitle: { fontSize: "3.5rem", fontWeight: 900, margin: "0 0 0.5rem", letterSpacing: 2 },
  heroSubtitle: { fontSize: "1.2rem", fontWeight: 300, color: "#93c5fd", marginBottom: "1rem" },
  heroDesc: { color: "rgba(255,255,255,0.75)", lineHeight: 1.6, fontSize: "1rem", maxWidth: 640, margin: "0 auto 2rem" },
  heroBtns: { display: "flex", gap: "0.75rem", justifyContent: "center", flexWrap: "wrap" },
  heroPrimaryBtn: { padding: "0.7rem 1.5rem", background: "#2563eb", color: "#fff", border: "none", borderRadius: 8, cursor: "pointer", fontWeight: 700, fontSize: "1rem" },
  heroSecondaryBtn: { padding: "0.7rem 1.5rem", background: "rgba(255,255,255,0.15)", color: "#fff", border: "1px solid rgba(255,255,255,0.3)", borderRadius: 8, cursor: "pointer", fontWeight: 600, fontSize: "1rem" },
  heroLoginBtn: { padding: "0.7rem 1.5rem", background: "#2d6a4f", color: "#fff", border: "none", borderRadius: 8, cursor: "pointer", fontWeight: 600, fontSize: "1rem" },
  heroTrackBtn: { padding: "0.7rem 1.5rem", background: "#d97706", color: "#fff", border: "none", borderRadius: 8, cursor: "pointer", fontWeight: 700, fontSize: "1rem" },
  statsRow: { display: "flex", justifyContent: "center", gap: "1rem", flexWrap: "wrap", marginTop: "2.5rem", paddingTop: "2rem", borderTop: "1px solid rgba(255,255,255,0.15)" },
  statCard: { background: "rgba(255,255,255,0.1)", borderRadius: 10, padding: "1rem 1.5rem", textAlign: "center", minWidth: 120 },
  statIcon: { display: "block", fontSize: "1.5rem", marginBottom: "0.25rem" },
  statVal: { display: "block", fontSize: "1.75rem", fontWeight: 800 },
  statLabel: { display: "block", fontSize: "0.75rem", opacity: 0.75, marginTop: "0.2rem" },

  // Sections
  section: { padding: "4rem 2rem" },
  sectionInner: { maxWidth: 1100, margin: "0 auto" },
  sectionTitle: { fontSize: "2rem", fontWeight: 700, color: "#1a365d", textAlign: "center", marginBottom: "1rem" },
  sectionText: { color: "#6b7280", lineHeight: 1.7, textAlign: "center", maxWidth: 700, margin: "0 auto 2rem" },

  // Features
  featureGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(300px,1fr))", gap: "1.25rem", marginTop: "1rem" },
  featureCard: { background: "#fff", borderRadius: 10, padding: "1.5rem", boxShadow: "0 1px 6px rgba(0,0,0,0.07)", borderTop: "3px solid #1a365d" },
  featureIcon: { fontSize: "2rem", marginBottom: "0.5rem" },
  featureTitle: { fontWeight: 700, color: "#1a365d", marginBottom: "0.4rem" },
  featureDesc: { color: "#6b7280", fontSize: "0.875rem", lineHeight: 1.6 },

  // Search section
  searchSection: { background: "linear-gradient(135deg, #1a365d 0%, #2d6a4f 100%)", padding: "4rem 2rem" },
  searchCard: { background: "rgba(255,255,255,0.08)", backdropFilter: "blur(8px)", borderRadius: 12, padding: "1.5rem", maxWidth: 800, margin: "0 auto 1.5rem", border: "1px solid rgba(255,255,255,0.15)" },
  searchRow: { display: "flex", gap: "0.5rem", flexWrap: "wrap" },
  modeSelect: { padding: "0.6rem 0.75rem", borderRadius: 8, border: "none", background: "rgba(255,255,255,0.9)", fontSize: "0.875rem", cursor: "pointer", minWidth: 140 },
  searchInput: { flex: 1, minWidth: 200, padding: "0.6rem 1rem", borderRadius: 8, border: "none", fontSize: "0.95rem", background: "rgba(255,255,255,0.95)" },
  searchBtn: { padding: "0.6rem 1.5rem", background: "#2563eb", color: "#fff", border: "none", borderRadius: 8, cursor: "pointer", fontWeight: 700, fontSize: "0.95rem", whiteSpace: "nowrap" },
  searchError: { color: "#fca5a5", fontSize: "0.875rem", marginTop: "0.5rem" },
  searchHint: { color: "rgba(255,255,255,0.55)", fontSize: "0.8rem", marginTop: "0.5rem" },
  resultsArea: { maxWidth: 800, margin: "0 auto" },
  resultsHeader: { display: "flex", justifyContent: "space-between", alignItems: "center", marginBottom: "0.75rem" },
  pagination: { display: "flex", justifyContent: "center", alignItems: "center", gap: "0.5rem", marginTop: "1rem" },
  pageBtn: { padding: "0.4rem 1rem", background: "rgba(255,255,255,0.15)", color: "#fff", border: "1px solid rgba(255,255,255,0.3)", borderRadius: 6, cursor: "pointer", fontSize: "0.875rem" },

  // Services
  serviceGrid: { display: "grid", gridTemplateColumns: "repeat(auto-fit,minmax(280px,1fr))", gap: "1.25rem", marginTop: "1rem" },
  serviceCard: { background: "#fff", borderRadius: 10, padding: "1.5rem", boxShadow: "0 1px 6px rgba(0,0,0,0.07)", textAlign: "center" },
  serviceIcon: { fontSize: "2.5rem", marginBottom: "0.5rem" },
  serviceTitle: { fontWeight: 700, color: "#1a365d", marginBottom: "0.4rem" },
  serviceDesc: { color: "#6b7280", fontSize: "0.875rem", lineHeight: 1.5, marginBottom: "1rem" },
  publicBadge: { background: "#dcfce7", color: "#166534", padding: "3px 10px", borderRadius: 12, fontSize: "0.78rem", fontWeight: 600 },
  loginRequiredBtn: { padding: "0.4rem 1rem", background: "#1a365d", color: "#fff", border: "none", borderRadius: 6, cursor: "pointer", fontSize: "0.8rem" },

  // Footer
  footer: { background: "#0f1f35", color: "#fff", padding: "2rem" },
  footerInner: { maxWidth: 1100, margin: "0 auto", display: "flex", flexDirection: "column", alignItems: "center", gap: "1rem" },
  footerBrand: { display: "flex", alignItems: "center", gap: "0.75rem" },
  footerNote: { color: "rgba(255,255,255,0.45)", fontSize: "0.78rem", textAlign: "center", maxWidth: 700 },
  footerLinks: { display: "flex", gap: "0.75rem" },
  footerBtn: { padding: "0.35rem 0.9rem", background: "rgba(255,255,255,0.1)", color: "#fff", border: "1px solid rgba(255,255,255,0.2)", borderRadius: 5, cursor: "pointer", fontSize: "0.8rem" },
};
