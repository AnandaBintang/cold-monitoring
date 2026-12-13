import { useState, type FormEvent } from "react";
import { api, errorMessage, type Schemas } from "../api/client";
import { Card, ErrorBox, Field, Loading } from "../components/ui";
import { formatDateTime } from "../lib/format";
import { unwrap } from "../lib/unwrap";
import { useAsync } from "../lib/useAsync";

const ROLES = ["ADMINISTRATOR", "OPERATOR", "MANAJER"] as const;
type Tab = "users" | "devices";

export function AdminPage() {
  const [tab, setTab] = useState<Tab>("users");
  return (
    <>
      <div className="page-head"><div><h1>Administrasi</h1><p className="muted">Kelola pengguna dan perangkat. Hanya Administrator.</p></div></div>
      <div className="tabs" role="tablist">
        <button role="tab" aria-selected={tab === "users"} onClick={() => setTab("users")}>Pengguna</button>
        <button role="tab" aria-selected={tab === "devices"} onClick={() => setTab("devices")}>Perangkat</button>
      </div>
      {tab === "users" ? <Users /> : <Devices />}
    </>
  );
}

function Users() {
  const list = useAsync(async () => unwrap(await api.GET("/api/v1/users")), []);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);
  const [form, setForm] = useState({ username: "", full_name: "", password: "", role: "OPERATOR" as (typeof ROLES)[number] });

  async function create(e: FormEvent) {
    e.preventDefault();
    const { data, error } = await api.POST("/api/v1/users", { body: form });
    if (data) { setForm({ username: "", full_name: "", password: "", role: "OPERATOR" }); list.reload(); }
    setMessage(data ? { ok: true, text: `Pengguna ${data.username} dibuat.` } : { ok: false, text: errorMessage(error) });
  }

  async function update(u: Schemas["UserDetail"], body: Schemas["UserUpdate"]) {
    const { data, error } = await api.PUT("/api/v1/users/{user_id}", { params: { path: { user_id: u.id } }, body });
    setMessage(data ? { ok: true, text: `Pengguna ${u.username} diperbarui.` } : { ok: false, text: errorMessage(error) });
    list.reload();
  }

  return (
    <>
      {message && <div className={`alert ${message.ok ? "alert-ok" : "alert-error"}`} role="status">{message.text}</div>}
      <Card title="Tambah pengguna">
        <form className="inline" onSubmit={create}>
          <Field label="Username"><input value={form.username} minLength={3} pattern="[A-Za-z0-9._-]+" onChange={(e) => setForm({ ...form, username: e.target.value })} required /></Field>
          <Field label="Nama lengkap"><input value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required /></Field>
          <Field label="Kata sandi" hint="Minimal 8 karakter"><input type="password" minLength={8} autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required /></Field>
          <Field label="Peran">
            <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as typeof form.role })}>
              {ROLES.map((r) => <option key={r}>{r}</option>)}
            </select>
          </Field>
          <button className="btn">Tambah</button>
        </form>
      </Card>
      <ErrorBox message={list.error} />
      {list.loading && !list.data && <Loading />}
      {list.data && (
        <Card title={`Pengguna (${list.data.length})`}>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Username</th><th>Nama</th><th>Peran</th><th>Status</th><th>Dibuat</th><th>Aksi</th></tr></thead>
              <tbody>
                {list.data.map((u) => (
                  <tr key={u.id}>
                    <td>{u.username}</td><td>{u.full_name}</td>
                    <td>
                      <select aria-label={`Peran ${u.username}`} value={u.role} onChange={(e) => update(u, { role: e.target.value as (typeof ROLES)[number] })}>
                        {ROLES.map((r) => <option key={r}>{r}</option>)}
                      </select>
                    </td>
                    <td>{u.is_active ? "Aktif" : "Nonaktif"}</td>
                    <td>{formatDateTime(u.created_at)}</td>
                    <td className="card-actions">
                      <button className="btn btn-quiet" onClick={() => update(u, { is_active: !u.is_active })}>{u.is_active ? "Nonaktifkan" : "Aktifkan"}</button>
                      <button className="btn btn-quiet" onClick={() => {
                        const password = window.prompt(`Kata sandi baru untuk ${u.username} (minimal 8 karakter):`);
                        if (password) void update(u, { password });
                      }}>Ganti kata sandi</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </>
  );
}

function Devices() {
  const list = useAsync(async () => unwrap(await api.GET("/api/v1/devices")), []);
  const [deviceId, setDeviceId] = useState("");
  const [description, setDescription] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [created, setCreated] = useState<{ id: string; credential: string } | null>(null);

  async function register(e: FormEvent) {
    e.preventDefault();
    setError(null);
    const { data, error: err } = await api.POST("/api/v1/devices", { body: { device_id: deviceId, description: description || null } });
    if (data) { setCreated({ id: data.device_id, credential: data.credential }); setDeviceId(""); setDescription(""); list.reload(); }
    else setError(errorMessage(err));
  }

  return (
    <>
      <Card title="Registrasi perangkat">
        <form className="inline" onSubmit={register}>
          <Field label="Device ID" hint="Huruf, angka, titik, garis"><input value={deviceId} pattern="[A-Za-z0-9._-]+" onChange={(e) => setDeviceId(e.target.value)} required /></Field>
          <Field label="Keterangan"><input value={description} onChange={(e) => setDescription(e.target.value)} /></Field>
          <button className="btn">Daftarkan</button>
        </form>
        <ErrorBox message={error} />
        {created && (
          <div className="alert alert-warn" role="alert">
            <strong>Kredensial perangkat {created.id} hanya ditampilkan sekali.</strong> Salin sekarang dan simpan di perangkat. Server hanya menyimpan hash-nya, jadi bila hilang perangkat harus didaftarkan ulang.
            <div className="secret">{created.credential}</div>
            <p><button className="btn btn-quiet" onClick={() => void navigator.clipboard?.writeText(created.credential)}>Salin</button>{" "}
              <button className="btn btn-quiet" onClick={() => setCreated(null)}>Sudah saya simpan</button></p>
          </div>
        )}
      </Card>
      <ErrorBox message={list.error} />
      {list.loading && !list.data && <Loading />}
      {list.data && (
        <Card title={`Perangkat (${list.data.length})`}>
          <div className="table-wrap">
            <table>
              <thead><tr><th>Device ID</th><th>Keterangan</th><th>Status</th><th>Terdaftar</th></tr></thead>
              <tbody>
                {list.data.map((d) => (
                  <tr key={d.device_id}><td>{d.device_id}</td><td>{d.description ?? "-"}</td><td>{d.is_active ? "Aktif" : "Nonaktif"}</td><td>{formatDateTime(d.registered_at)}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}
    </>
  );
}
