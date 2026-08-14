import { Link, NavLink } from "react-router-dom";

import useAuth from "../hooks/useAuth";

const STAFF_LINKS = [
  { to: "/properties", label: "Properties" },
  { to: "/tenants", label: "Tenants" },
  { to: "/leases", label: "Leases" },
  { to: "/compliance", label: "Compliance" },
  { to: "/maintenance", label: "Maintenance" },
];

// Tenants get a single link — everything else in the app (properties,
// leases, compliance) is a staff-only surface, matching the backend's
// own IsStaffUser-gated viewsets (core/permissions.py).
const TENANT_LINKS = [{ to: "/maintenance", label: "My Requests" }];

export default function NavBar() {
  const { user, isStaff, logout } = useAuth();
  const links = isStaff ? STAFF_LINKS : TENANT_LINKS;

  return (
    <nav className="navbar">
      {/* The wordmark IS the dashboard link — there's no separate
          "Dashboard" tab in the nav list below. */}
      <Link to="/" className="navbar-brand">
        <span className="brand-mark">PP</span>
        <span className="brand-word">PropertyPulse</span>
      </Link>
      <ul className="navbar-links">
        {links.map((link) => (
          <li key={link.to}>
            <NavLink to={link.to} className={({ isActive }) => `navbar-link${isActive ? " active" : ""}`}>
              {link.label}
            </NavLink>
          </li>
        ))}
      </ul>
      <div className="navbar-user">
        <span>
          {user?.username} · {user?.company?.name ?? "PropertyPulse"}
        </span>
        <button type="button" className="btn btn-secondary" onClick={logout}>
          Log out
        </button>
      </div>
    </nav>
  );
}
