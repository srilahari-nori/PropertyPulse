import { useEffect } from "react";
import { Navigate, Route, Routes } from "react-router-dom";

import NavBar from "./components/NavBar";
import useAuth from "./hooks/useAuth";
import Compliance from "./pages/Compliance";
import Dashboard from "./pages/Dashboard";
import Leases from "./pages/Leases";
import Login from "./pages/Login";
import Maintenance from "./pages/Maintenance";
import Properties from "./pages/Properties";
import Tenants from "./pages/Tenants";

function ProtectedLayout({ children }) {
  const { isAuthenticated, isLoading } = useAuth();

  // isLoading is true until authStore's checkSession() (triggered once
  // below, in App itself) resolves — showing nothing/a loading state
  // here instead of the login page avoids a flash-of-login-then-redirect
  // for a user who actually has a valid stored session.
  if (isLoading) {
    return (
      <div style={{ display: "flex", minHeight: "100vh", alignItems: "center", justifyContent: "center" }}>
        <p className="page-subtitle">Loading…</p>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return (
    <div className="app-shell">
      <NavBar />
      <main className="app-main">{children}</main>
    </div>
  );
}

function StaffOnly({ children }) {
  const { isStaff } = useAuth();
  if (!isStaff) {
    // Mirrors the backend: these pages call staff-only endpoints
    // (IsStaffUser, core/permissions.py) that would 403 for a tenant
    // anyway — redirecting here just avoids rendering a page that would
    // fail every request it makes, not a real security boundary itself
    // (the actual boundary is server-side, as it must be).
    return <Navigate to="/" replace />;
  }
  return children;
}

export default function App() {
  const { checkSession } = useAuth();

  // Runs once, on first mount — restores a session from a stored access
  // token (e.g. after a page refresh) via authStore.js's checkSession().
  useEffect(() => {
    checkSession();
  }, [checkSession]);

  return (
    <Routes>
      <Route path="/login" element={<Login />} />

      <Route
        path="/"
        element={
          <ProtectedLayout>
            <Dashboard />
          </ProtectedLayout>
        }
      />

      <Route
        path="/properties"
        element={
          <ProtectedLayout>
            <StaffOnly>
              <Properties />
            </StaffOnly>
          </ProtectedLayout>
        }
      />

      <Route
        path="/tenants"
        element={
          <ProtectedLayout>
            <StaffOnly>
              <Tenants />
            </StaffOnly>
          </ProtectedLayout>
        }
      />

      <Route
        path="/leases"
        element={
          <ProtectedLayout>
            <StaffOnly>
              <Leases />
            </StaffOnly>
          </ProtectedLayout>
        }
      />

      <Route
        path="/compliance"
        element={
          <ProtectedLayout>
            <StaffOnly>
              <Compliance />
            </StaffOnly>
          </ProtectedLayout>
        }
      />

      {/* Not wrapped in StaffOnly — both roles use this page, rendering
          entirely different content internally based on isStaff (see
          pages/Maintenance.jsx), mirroring the backend's split into two
          separate viewsets under one app. */}
      <Route
        path="/maintenance"
        element={
          <ProtectedLayout>
            <Maintenance />
          </ProtectedLayout>
        }
      />

      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
