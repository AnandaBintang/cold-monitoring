import { lazy, Suspense } from "react";
import { Route, Routes } from "react-router-dom";
import { RequireAuth, RequireRole } from "./components/Layout";
import { AdminPage } from "./pages/AdminPage";
import { AnomaliesPage } from "./pages/AnomaliesPage";
import { DashboardPage } from "./pages/DashboardPage";
import { IceCalculatorPage } from "./pages/IceCalculatorPage";
import { LoginPage } from "./pages/LoginPage";
import { ShipmentsPage } from "./pages/ShipmentsPage";

// Grafik dan peta berat; dimuat hanya saat halaman pengiriman dibuka.
const ShipmentDetailPage = lazy(() =>
  import("./pages/ShipmentDetailPage").then((m) => ({ default: m.ShipmentDetailPage })));

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route index element={<DashboardPage />} />
        <Route path="shipments" element={<ShipmentsPage />} />
        <Route path="shipments/:shipmentId" element={<Suspense fallback={<p role="status">Memuat...</p>}><ShipmentDetailPage /></Suspense>} />
        <Route path="shipments/:shipmentId/anomalies" element={<AnomaliesPage />} />
        <Route path="ice-calculator" element={<IceCalculatorPage />} />
        <Route path="admin" element={<RequireRole roles={["ADMINISTRATOR"]}><AdminPage /></RequireRole>} />
        <Route path="*" element={<p>Halaman tidak ditemukan.</p>} />
      </Route>
    </Routes>
  );
}
