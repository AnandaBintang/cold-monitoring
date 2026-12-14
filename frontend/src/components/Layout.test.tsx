import { render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { AuthProvider } from "../auth/AuthContext";
import { RequireAuth, RequireRole } from "./Layout";
import { Chip } from "./ui";

function setSession(role: string | null) {
  sessionStorage.clear();
  if (role) {
    sessionStorage.setItem("coldchain.session", JSON.stringify({
      token: "t", expiresAt: new Date(Date.now() + 3600_000).toISOString(),
      user: { id: 1, username: "u", full_name: "Pengguna Uji", role },
    }));
  }
}

function app() {
  return (
    <MemoryRouter initialEntries={["/settings"]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<p>halaman login</p>} />
          <Route element={<RequireAuth />}>
            <Route path="settings" element={<RequireRole roles={["ADMINISTRATOR"]}><p>panel admin</p></RequireRole>} />
          </Route>
        </Routes>
      </AuthProvider>
    </MemoryRouter>
  );
}

describe("route guard", () => {
  beforeEach(() => { vi.restoreAllMocks(); window.localStorage.setItem("scc-tour-v3", "done"); });   // tanpa panduan otomatis

  it("mengarahkan ke login bila belum masuk", () => {
    setSession(null);
    render(app());
    expect(screen.getByText("halaman login")).toBeInTheDocument();
  });
  it("menolak peran yang tidak berhak", () => {
    setSession("OPERATOR");
    render(app());
    expect(screen.getByRole("alert")).toHaveTextContent("tidak berhak");
    expect(screen.queryByText("panel admin")).not.toBeInTheDocument();
  });
  it("mengizinkan Administrator dan menampilkan menu Pengaturan", () => {
    setSession("ADMINISTRATOR");
    render(app());
    expect(screen.getByText("panel admin")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Pengaturan" })).toBeInTheDocument();
  });
  it("menyembunyikan menu Pengaturan dari Manajer", () => {
    setSession("MANAJER");
    render(app());
    expect(screen.queryByRole("link", { name: "Pengaturan" })).not.toBeInTheDocument();
  });
  it("mengabaikan sesi yang sudah kedaluwarsa", () => {
    sessionStorage.setItem("coldchain.session", JSON.stringify({
      token: "t", expiresAt: new Date(Date.now() - 1000).toISOString(),
      user: { id: 1, username: "u", full_name: "x", role: "ADMINISTRATOR" },
    }));
    render(app());
    expect(screen.getByText("halaman login")).toBeInTheDocument();
  });
});

describe("Chip", () => {
  it("menampilkan status sebagai teks, bukan hanya warna", () => {
    render(<><Chip st={{ k: "alert", t: "Perlu dicek", g: "!" }} /><Chip st={{ k: "wait", t: "Sedang diperiksa", g: "…" }} /></>);
    expect(screen.getByText("Perlu dicek")).toBeInTheDocument();
    expect(screen.getByText("Sedang diperiksa")).toBeInTheDocument();
  });
});
