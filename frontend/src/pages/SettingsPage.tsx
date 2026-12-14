import { useState, type FormEvent } from "react";
import { api, errorMessage, type Schemas } from "../api/client";
import { ErrorBox, Flash, Loading } from "../components/ui";
import { ROLE_LABEL } from "../components/Layout";
import { tglJam, toMs } from "../lib/format";
import { unwrap } from "../lib/unwrap";
import { useAsync } from "../lib/useAsync";

const ROLES = ["OPERATOR", "MANAJER", "ADMINISTRATOR"] as const;
type Tab = "users" | "devices" | "audit";
type Flashed = { ok: boolean; text: string } | null;

export function SettingsPage() {
  const [tab, setTab] = useState<Tab>("users");
  const tabs: [Tab, string][] = [["users", "Pengguna"], ["devices", "Alat sensor"], ["audit", "Riwayat aktivitas"]];
  return (
    <>
      <h1>Pengaturan</h1>
      <div className="tabs" role="tablist">
        {tabs.map(([k, v]) => <button key={k} role="tab" aria-selected={tab === k} aria-pressed={tab === k} onClick={() => setTab(k)}>{v}</button>)}
      </div>
      {tab === "users" ? <Users /> : tab === "devices" ? <Devices /> : <Audit />}
    </>
  );
}

function Users() {
  const list = useAsync(async () => unwrap(await api.GET("/api/v1/users")), []);
  const [flash, setFlash] = useState<Flashed>(null);
  const [edit, setEdit] = useState<Schemas["UserDetail"] | null>(null);
  const [form, setForm] = useState({ username: "", full_name: "", password: "", role: "OPERATOR" as (typeof ROLES)[number] });

  async function submit(e: FormEvent) {
    e.preventDefault();
    if (edit) {
      const { data, error } = await api.PUT("/api/v1/users/{user_id}", { params: { path: { user_id: edit.id } }, body: { full_name: form.full_name, role: form.role } });
      setFlash(data ? { ok: true, text: `Pengguna ${edit.username} diperbarui.` } : { ok: false, text: errorMessage(error) });
      if (data) setEdit(null);
    } else {
      const { data, error } = await api.POST("/api/v1/users", { body: form });
      setFlash(data ? { ok: true, text: `Pengguna ${data.username} dibuat.` } : { ok: false, text: errorMessage(error) });
      if (data) setForm({ username: "", full_name: "", password: "", role: "OPERATOR" });
    }
    list.reload();
  }
  async function toggle(u: Schemas["UserDetail"]) {
    const { data, error } = await api.PUT("/api/v1/users/{user_id}", { params: { path: { user_id: u.id } }, body: { is_active: !u.is_active } });
    setFlash(data ? { ok: true, text: `Pengguna ${u.username} ${u.is_active ? "dinonaktifkan" : "diaktifkan"}.` } : { ok: false, text: errorMessage(error) });
    list.reload();
  }
  function startEdit(u: Schemas["UserDetail"]) { setEdit(u); setForm({ username: u.username, full_name: u.full_name, password: "", role: u.role as (typeof ROLES)[number] }); }

  return (
    <>
      <Flash flash={flash} />
      <ErrorBox message={list.error} />
      {list.loading && !list.data && <Loading />}
      {list.data && (
        <section className="panel"><h2>Pengguna ({list.data.length})</h2>
          <div className="rows">{list.data.map((u) => (
            <div className="rowi" key={u.id}>
              <div><b>{u.full_name}</b> <span className="muted">· {u.username}</span><br /><span className="small muted">{ROLE_LABEL[u.role] ?? u.role}{u.is_active ? "" : " · nonaktif"}</span></div>
              <div style={{ display: "flex", gap: 8 }}>
                <button className="btn sm" onClick={() => startEdit(u)}>Ubah</button>
                <button className={`btn sm ${u.is_active ? "warn" : ""}`} onClick={() => toggle(u)}>{u.is_active ? "Nonaktifkan" : "Aktifkan"}</button>
              </div>
            </div>))}</div>
          <p className="muted small">Akun tidak dihapus, hanya dinonaktifkan, supaya riwayat siapa melakukan apa tetap lengkap.</p>
        </section>)}
      <form className="panel form" onSubmit={submit}>
        <h2>{edit ? `Ubah ${edit.username}` : "Tambah pengguna"}</h2>
        <div className="f2">
          <div className="field"><label htmlFor="u-full">Nama lengkap</label><input id="u-full" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} required /></div>
          <div className="field"><label htmlFor="u-name">Username</label><input id="u-name" disabled={!!edit} value={form.username} minLength={3} pattern="[A-Za-z0-9._-]+" autoComplete="off" onChange={(e) => setForm({ ...form, username: e.target.value })} required /></div>
        </div>
        <div className="f2">
          <div className="field"><label htmlFor="u-role">Peran</label>
            <select id="u-role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as (typeof ROLES)[number] })}>
              {ROLES.map((r) => <option key={r} value={r}>{ROLE_LABEL[r]}</option>)}</select></div>
          {!edit && <div className="field"><label htmlFor="u-pw">Kata sandi awal</label><span className="hint">Minimal 8 karakter.</span><input id="u-pw" type="password" minLength={8} autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required /></div>}
        </div>
        <div style={{ display: "flex", gap: 10 }}>
          <button className="btn solid" type="submit">{edit ? "Simpan" : "Tambah pengguna"}</button>
          {edit && <button className="btn" type="button" onClick={() => setEdit(null)}>Batal</button>}
        </div>
      </form>
    </>
  );
}

function Devices() {
  const list = useAsync(async () => unwrap(await api.GET("/api/v1/devices")), []);
  const [deviceId, setDeviceId] = useState("");
  const [description, setDescription] = useState("");
  const [cred, setCred] = useState<{ id: string; key: string } | null>(null);
  const [flash, setFlash] = useState<Flashed>(null);

  async function register(e: FormEvent) {
    e.preventDefault();
    const { data, error } = await api.POST("/api/v1/devices", { body: { device_id: deviceId, description: description || null } });
    if (data) { setCred({ id: data.device_id, key: data.credential }); setDeviceId(""); setDescription(""); setFlash(null); list.reload(); }
    else setFlash({ ok: false, text: errorMessage(error) });
  }
  async function toggle(d: Schemas["DeviceOut"]) {
    const { data, error } = await api.PUT("/api/v1/devices/{device_id}", { params: { path: { device_id: d.device_id } }, body: { is_active: !d.is_active } });
    setFlash(data ? { ok: true, text: `Alat ${d.device_id} ${d.is_active ? "dinonaktifkan" : "diaktifkan"}.` } : { ok: false, text: errorMessage(error) });
    list.reload();
  }

  return (
    <>
      <Flash flash={flash} />
      {cred && (
        <div className="cred" role="status">
          <b>Kunci rahasia untuk {cred.id}</b>
          <span>Masukkan kunci ini ke alat sensor. Kunci hanya ditampilkan <b>sekali ini saja</b>. Server hanya menyimpan sidik jarinya, jadi bila hilang alat harus didaftarkan ulang.</span>
          <code>{cred.key}</code>
          <div style={{ display: "flex", gap: 8 }}>
            <button className="btn sm" onClick={() => void navigator.clipboard?.writeText(cred.key)}>Salin kunci</button>
            <button className="btn sm solid" onClick={() => setCred(null)}>Sudah saya simpan</button>
          </div>
        </div>)}
      <ErrorBox message={list.error} />
      {list.loading && !list.data && <Loading />}
      {list.data && (
        <section className="panel"><h2>Alat sensor ({list.data.length})</h2>
          <div className="rows">{list.data.map((d) => (
            <div className="rowi" key={d.device_id}>
              <div><b>{d.device_id}</b> <span className="muted">· {d.description ?? "tanpa keterangan"}</span><br />
                <span className="small muted">{!d.is_active ? "Nonaktif, kirimannya ditolak" : d.active_shipment_id ? `Dipakai untuk pengiriman ${d.active_shipment_id}` : "Sedang tidak dipakai"}</span></div>
              <button className={`btn sm ${d.is_active ? "warn" : ""}`} onClick={() => toggle(d)}>{d.is_active ? "Nonaktifkan" : "Aktifkan"}</button>
            </div>))}</div>
        </section>)}
      <form className="panel form" onSubmit={register}>
        <h2>Daftarkan alat baru</h2>
        <div className="f2">
          <div className="field"><label htmlFor="d-id">Kode alat</label><span className="hint">Huruf, angka, titik, garis. Tertulis di stiker alat.</span><input id="d-id" value={deviceId} pattern="[A-Za-z0-9._-]+" placeholder="IOT-007" autoComplete="off" onChange={(e) => setDeviceId(e.target.value)} required /></div>
          <div className="field"><label htmlFor="d-desc">Keterangan</label><input id="d-desc" value={description} placeholder="Contoh: sensor truk ikan" onChange={(e) => setDescription(e.target.value)} /></div>
        </div>
        <div><button className="btn solid" type="submit">Daftarkan</button></div>
      </form>
    </>
  );
}

const ACTIONS: Record<string, string> = {
  login_success: "Masuk ke aplikasi", login_failed: "Gagal masuk",
  device_auth_failed: "Alat gagal masuk (kunci salah atau nonaktif)", device_shipment_mismatch: "Alat mengirim ke pengiriman yang salah",
  event_id_conflict: "Data dengan kode sama tetapi isi berbeda",
  user_created: "Menambah pengguna", user_updated: "Mengubah pengguna", admin_bootstrapped: "Membuat Administrator pertama",
  device_registered: "Mendaftarkan alat", device_activated: "Mengaktifkan alat", device_deactivated: "Menonaktifkan alat",
  shipment_created: "Membuat pengiriman", shipment_updated: "Mengubah pengiriman", shipment_closed: "Menandai pengiriman sampai",
  device_attached: "Memasang alat pada pengiriman",
};

function Audit() {
  const list = useAsync(async () => unwrap(await api.GET("/api/v1/audit-logs", { params: { query: { limit: 50 } } })), []);
  return (
    <section className="panel"><h2>Riwayat aktivitas</h2>
      <ErrorBox message={list.error} />
      {list.loading && !list.data && <Loading />}
      {list.data && (
        <div className="tw"><table><thead><tr><th>Waktu</th><th>Oleh</th><th>Aktivitas</th><th>Untuk</th></tr></thead><tbody>
          {list.data.map((a) => (
            <tr key={a.id}><td>{tglJam(toMs(a.created_at))}</td><td>{a.actor_name ?? (a.actor_type === "DEVICE" ? "Alat" : "Sistem")}</td><td>{ACTIONS[a.action] ?? a.action}</td><td>{a.entity_id ?? "–"}</td></tr>))}
        </tbody></table></div>)}
      <p className="muted small">Riwayat hanya bisa ditambah, tidak bisa diubah. Kata sandi dan kunci alat tidak pernah dicatat.</p>
    </section>
  );
}
