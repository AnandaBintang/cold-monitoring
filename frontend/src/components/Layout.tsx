import { NavLink, Outlet, Navigate, useLocation } from "react-router-dom";
import { useAuth, type Role } from "../auth/AuthContext";

const ROLE_LABEL: Record<string, string> = {
  ADMINISTRATOR: "Administrator",
  OPERATOR: "Operator",
  MANAJER: "Manajer",
};

export function RequireAuth() {
  const { user } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <Layout />;
}

export function RequireRole({ roles, children }: { roles: Role[]; children: JSX.Element }) {
  const { hasRole } = useAuth();
  if (!hasRole(...roles)) {
    return <div className="alert alert-error" role="alert">Peran Anda tidak berhak membuka halaman ini.</div>;
  }
  return children;
}

function Layout() {
  const { user, logout, hasRole } = useAuth();
  return (
    <div className="app">
      <header className="topbar">
        <div className="brand">Smart Cold Chain</div>
        <nav aria-label="Navigasi utama">
          <NavLink to="/" end>Dashboard</NavLink>
          <NavLink to="/shipments">Pengiriman</NavLink>
          <NavLink to="/ice-calculator">Kalkulator Es</NavLink>
          {hasRole("ADMINISTRATOR") && <NavLink to="/admin">Administrasi</NavLink>}
        </nav>
        <div className="who">
          <span>{user?.full_name} <small className="muted">({ROLE_LABEL[user?.role ?? ""] ?? user?.role})</small></span>
          <button className="btn btn-quiet" onClick={logout}>Keluar</button>
        </div>
      </header>
      <main className="content"><Outlet /></main>
    </div>
  );
}
