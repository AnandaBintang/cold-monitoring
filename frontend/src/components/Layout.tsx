import { useState } from "react";
import { Navigate, NavLink, Outlet, useLocation } from "react-router-dom";
import { useAuth, type Role } from "../auth/AuthContext";
import { DemoDrawer, DemoLauncher } from "./Demo";
import { TourHost, useTour } from "./Tour";

export const ROLE_LABEL: Record<string, string> = {
  ADMINISTRATOR: "Admin", OPERATOR: "Petugas pengiriman", MANAJER: "Manajer (hanya melihat)",
};

export const LOGO = (
  <svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true">
    <rect width="34" height="34" rx="9" fill="var(--primary)" />
    <rect x="14" y="7" width="6" height="14" rx="3" fill="none" stroke="var(--primary-ink)" strokeWidth="2" />
    <circle cx="17" cy="23.5" r="4" fill="var(--primary-ink)" />
    <path d="M17 13v9" stroke="var(--primary-ink)" strokeWidth="2" strokeLinecap="round" />
  </svg>
);

export function RequireAuth() {
  const { user } = useAuth();
  const location = useLocation();
  if (!user) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <Layout />;
}

export function RequireRole({ roles, children }: { roles: Role[]; children: JSX.Element }) {
  const { hasRole } = useAuth();
  if (!hasRole(...roles)) return <div className="flash bad" role="alert">Peran Anda tidak berhak membuka halaman ini.</div>;
  return children;
}

function Layout() {
  const { user, logout, hasRole } = useAuth();
  const tour = useTour();
  const [drawer, setDrawer] = useState(false);
  const location = useLocation();
  const wide = location.pathname === "/" || location.pathname.startsWith("/shipments/") && !location.pathname.endsWith("/edit") && !location.pathname.endsWith("/new");
  return (
    <>
      <header className="top">
        <div className="wrap">
          <div className="brand">{LOGO}<span>Smart Cold Chain<small>Pemantauan suhu pengiriman</small></span></div>
          <nav className="nav" aria-label="Navigasi utama">
            <NavLink to="/" end className={({ isActive }) => (isActive || location.pathname.startsWith("/shipments") ? "on" : "")}>Pengiriman</NavLink>
            <NavLink to="/report">Laporan</NavLink>
            <NavLink to="/ice-calculator">Kalkulator Es</NavLink>
            {hasRole("ADMINISTRATOR") && <NavLink to="/settings">Pengaturan</NavLink>}
          </nav>
          <div className="me">
            <div className="who"><b>{user?.full_name}</b><br /><span className="muted">{ROLE_LABEL[user?.role ?? ""] ?? user?.role}</span></div>
            <button className="btn sm" data-tour="help" onClick={() => tour.start("intro")}>Panduan</button>
            <button className="btn sm" onClick={logout}>Keluar</button>
          </div>
        </div>
      </header>
      <main className={`wrap ${wide ? "wide" : ""}`} id="page"><Outlet /></main>
      {hasRole("ADMINISTRATOR") && <DemoLauncher open={drawer} onOpen={() => setDrawer(true)} />}
      {hasRole("ADMINISTRATOR") && <DemoDrawer open={drawer} onClose={() => setDrawer(false)} />}
      <TourHost openDrawer={() => setDrawer(true)} closeDrawer={() => setDrawer(false)} />
    </>
  );
}
