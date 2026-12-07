import React from "react";
import { Routes, Route, Navigate } from "react-router-dom";
import { useAuthStore } from "./store/authStore";

import LandingPage       from "./pages/LandingPage";
import PublicMapPage     from "./pages/PublicMapPage";
import TrackRequestPage  from "./pages/TrackRequestPage";
import SurveyDetailPage  from "./pages/SurveyDetailPage";
import NotificationsPage from "./pages/NotificationsPage";
import MutationDetailPage from "./pages/MutationDetailPage";
import DisputeDetailPage  from "./pages/DisputeDetailPage";
import OversightPage     from "./pages/OversightPage";
import ReportsPage       from "./pages/ReportsPage";
import UsersPage         from "./pages/UsersPage";
import LoginPage         from "./pages/LoginPage";
import DashboardPage     from "./pages/DashboardPage";
import ParcelsPage       from "./pages/ParcelsPage";
import ParcelDetailPage  from "./pages/ParcelDetailPage";
import MapPage           from "./pages/MapPage";
import MutationsPage     from "./pages/MutationsPage";
import DisputesPage      from "./pages/DisputesPage";
import SurveysPage       from "./pages/SurveysPage";
import DocumentsPage     from "./pages/DocumentsPage";
import ProfilePage       from "./pages/ProfilePage";
// District Collector module
import DCDashboardPage   from "./pages/DCDashboardPage";
import DCEscalationsPage from "./pages/DCEscalationsPage";
import DCMutationsPage   from "./pages/DCMutationsPage";
import DCDisputesPage    from "./pages/DCDisputesPage";
import DCOfficersPage    from "./pages/DCOfficersPage";
import DCAnalyticsPage   from "./pages/DCAnalyticsPage";
import DCPendingPage     from "./pages/DCPendingPage";

function isTokenValid(token) {
  if (!token) return false;
  try {
    const payload = JSON.parse(atob(token.split(".")[1]));
    return payload.exp * 1000 > Date.now();
  } catch { return false; }
}

function ProtectedRoute({ children }) {
  const { token, logout } = useAuthStore();
  if (!isTokenValid(token)) {
    if (token) logout();
    return <Navigate to="/login" replace />;
  }
  return children;
}

function RoleRoute({ roles, children }) {
  const { user } = useAuthStore();
  if (!roles.includes(user?.role)) return <Navigate to="/dashboard" replace />;
  return children;
}

const OFFICER_ROLES = ["admin", "district_collector", "revenue_officer"];
const DC_ROLES      = ["admin", "district_collector"];

function RootRoute() {
  const { token } = useAuthStore();
  return isTokenValid(token) ? <Navigate to="/dashboard" replace /> : <LandingPage />;
}

export default function App() {
  return (
    <Routes>
      {/* Public */}
      <Route path="/"           element={<RootRoute />} />
      <Route path="/home"       element={<LandingPage />} />
      <Route path="/public/map" element={<PublicMapPage />} />
      <Route path="/track"      element={<TrackRequestPage />} />
      <Route path="/login"      element={<LoginPage />} />
      <Route path="/register"   element={<LoginPage initialView="register" />} />

      {/* Authenticated */}
      <Route path="/dashboard" element={<ProtectedRoute><DashboardPage /></ProtectedRoute>} />
      <Route path="/map"       element={<ProtectedRoute><MapPage /></ProtectedRoute>} />
      <Route path="/parcels"   element={<ProtectedRoute><ParcelsPage /></ProtectedRoute>} />
      <Route path="/parcels/:parcelId"     element={<ProtectedRoute><ParcelDetailPage /></ProtectedRoute>} />
      <Route path="/mutations"             element={<ProtectedRoute><MutationsPage /></ProtectedRoute>} />
      <Route path="/mutations/:mutationId" element={<ProtectedRoute><MutationDetailPage /></ProtectedRoute>} />
      <Route path="/disputes"              element={<ProtectedRoute><DisputesPage /></ProtectedRoute>} />
      <Route path="/disputes/:disputeId"   element={<ProtectedRoute><DisputeDetailPage /></ProtectedRoute>} />
      <Route path="/surveys"               element={<ProtectedRoute><SurveysPage /></ProtectedRoute>} />
      <Route path="/surveys/:surveyId"     element={<ProtectedRoute><SurveyDetailPage /></ProtectedRoute>} />
      <Route path="/notifications" element={<ProtectedRoute><NotificationsPage /></ProtectedRoute>} />
      <Route path="/documents" element={<ProtectedRoute><DocumentsPage /></ProtectedRoute>} />
      <Route path="/profile"   element={<ProtectedRoute><ProfilePage /></ProtectedRoute>} />
      <Route path="/oversight" element={<ProtectedRoute><RoleRoute roles={["admin"]}><OversightPage /></RoleRoute></ProtectedRoute>} />
      <Route path="/reports"   element={<ProtectedRoute><RoleRoute roles={OFFICER_ROLES}><ReportsPage /></RoleRoute></ProtectedRoute>} />
      <Route path="/users"     element={<ProtectedRoute><RoleRoute roles={["admin"]}><UsersPage /></RoleRoute></ProtectedRoute>} />

      {/* District Collector module */}
      <Route path="/dc"                   element={<ProtectedRoute><RoleRoute roles={DC_ROLES}><DCDashboardPage /></RoleRoute></ProtectedRoute>} />
      <Route path="/dc/escalations"       element={<ProtectedRoute><RoleRoute roles={DC_ROLES}><DCEscalationsPage /></RoleRoute></ProtectedRoute>} />
      <Route path="/dc/pending"           element={<ProtectedRoute><RoleRoute roles={DC_ROLES}><DCPendingPage /></RoleRoute></ProtectedRoute>} />
      <Route path="/dc/mutations"         element={<ProtectedRoute><RoleRoute roles={DC_ROLES}><DCMutationsPage /></RoleRoute></ProtectedRoute>} />
      <Route path="/dc/disputes"          element={<ProtectedRoute><RoleRoute roles={DC_ROLES}><DCDisputesPage /></RoleRoute></ProtectedRoute>} />
      <Route path="/dc/officers"          element={<ProtectedRoute><RoleRoute roles={DC_ROLES}><DCOfficersPage /></RoleRoute></ProtectedRoute>} />
      <Route path="/dc/analytics"         element={<ProtectedRoute><RoleRoute roles={DC_ROLES}><DCAnalyticsPage /></RoleRoute></ProtectedRoute>} />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
