import { Route, Routes } from "react-router-dom";
import { RequireAuth, RequireRole } from "./components/Layout";
import { IceCalculatorPage } from "./pages/IceCalculatorPage";
import { LoginPage } from "./pages/LoginPage";
import { ReportPage } from "./pages/ReportPage";
import { SettingsPage } from "./pages/SettingsPage";
import { ShipmentDetailPage } from "./pages/ShipmentDetailPage";
import { ShipmentFormPage } from "./pages/ShipmentFormPage";
import { ShipmentsPage } from "./pages/ShipmentsPage";

export function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<RequireAuth />}>
        <Route index element={<ShipmentsPage />} />
        <Route path="shipments/new" element={<RequireRole roles={["ADMINISTRATOR", "OPERATOR"]}><ShipmentFormPage /></RequireRole>} />
        <Route path="shipments/:shipmentId" element={<ShipmentDetailPage />} />
        <Route path="shipments/:shipmentId/edit" element={<RequireRole roles={["ADMINISTRATOR", "OPERATOR"]}><ShipmentFormPage /></RequireRole>} />
        <Route path="report" element={<ReportPage />} />
        <Route path="ice-calculator" element={<IceCalculatorPage />} />
        <Route path="settings" element={<RequireRole roles={["ADMINISTRATOR"]}><SettingsPage /></RequireRole>} />
        <Route path="*" element={<p>Halaman tidak ditemukan.</p>} />
      </Route>
    </Routes>
  );
}
