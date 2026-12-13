import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Card, ErrorBox, Field, Loading } from "../components/ui";
import { formatDateTime } from "../lib/format";
import { unwrap } from "../lib/unwrap";
import { useAsync } from "../lib/useAsync";

export function ShipmentsPage() {
  const { hasRole } = useAuth();
  const canWrite = hasRole("ADMINISTRATOR", "OPERATOR");
  const [status, setStatus] = useState<"" | "AKTIF" | "SELESAI">("");
  const list = useAsync(async () => unwrap(await api.GET("/api/v1/shipments", {
    params: { query: { status: status || undefined } } })), [status]);
  const [message, setMessage] = useState<{ ok: boolean; text: string } | null>(null);

  return (
    <>
      <div className="page-head">
        <div><h1>Pengiriman</h1><p className="muted">Daftar pengiriman, pemasangan perangkat, dan penutupan.</p></div>
        <Field label="Status">
          <select value={status} onChange={(e) => setStatus(e.target.value as typeof status)}>
            <option value="">Semua</option><option value="AKTIF">Aktif</option><option value="SELESAI">Selesai</option>
          </select>
        </Field>
      </div>
      {message && <div className={`alert ${message.ok ? "alert-ok" : "alert-error"}`} role="status">{message.text}</div>}
      {canWrite && <CreateShipment onDone={(m) => { setMessage(m); list.reload(); }} />}
      <ErrorBox message={list.error} />
      {list.loading && !list.data && <Loading />}
      {list.data && (
        <Card title={`Daftar (${list.data.length})`}>
          <div className="table-wrap">
            <table>
              <thead><tr><th>ID</th><th>Komoditas</th><th>Rute</th><th>Pengemudi</th><th>Status</th><th>Dibuat</th><th>Aksi</th></tr></thead>
              <tbody>
                {list.data.map((s) => (
                  <tr key={s.shipment_id}>
                    <td><Link to={`/shipments/${s.shipment_id}`}>{s.shipment_id}</Link></td>
                    <td>{s.commodity_type}</td>
                    <td>{s.origin ?? "?"} → {s.destination ?? "?"}</td>
                    <td>{s.driver_name ?? "-"}</td>
                    <td>{s.status === "AKTIF" ? "Aktif" : "Selesai"}</td>
                    <td>{formatDateTime(s.created_at)}</td>
                    <td>{canWrite && s.status === "AKTIF" && <RowActions id={s.shipment_id} onDone={(m) => { setMessage(m); list.reload(); }} />}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {list.data.length === 0 && <p className="muted">Belum ada pengiriman.</p>}
        </Card>
      )}
    </>
  );
}

type Done = (m: { ok: boolean; text: string }) => void;

function CreateShipment({ onDone }: { onDone: Done }) {
  const [form, setForm] = useState({ commodity_type: "", origin: "", destination: "", driver_name: "", temp_min_c: "", temp_max_c: "" });
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof form) => (e: { target: { value: string } }) => setForm({ ...form, [k]: e.target.value });

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    const num = (v: string) => (v === "" ? null : Number(v));
    const { data, error } = await api.POST("/api/v1/shipments", { body: {
      commodity_type: form.commodity_type, origin: form.origin || null, destination: form.destination || null,
      driver_name: form.driver_name || null, temp_min_c: num(form.temp_min_c), temp_max_c: num(form.temp_max_c) } });
    setBusy(false);
    if (data) {
      setForm({ commodity_type: "", origin: "", destination: "", driver_name: "", temp_min_c: "", temp_max_c: "" });
      onDone({ ok: true, text: `Pengiriman ${data.shipment_id} dibuat.` });
    } else onDone({ ok: false, text: errorMessage(error) });
  }

  return (
    <Card title="Buat pengiriman">
      <form className="inline" onSubmit={submit}>
        <Field label="Komoditas"><input value={form.commodity_type} onChange={set("commodity_type")} required /></Field>
        <Field label="Asal"><input value={form.origin} onChange={set("origin")} /></Field>
        <Field label="Tujuan"><input value={form.destination} onChange={set("destination")} /></Field>
        <Field label="Pengemudi"><input value={form.driver_name} onChange={set("driver_name")} /></Field>
        <Field label="Suhu min (°C)"><input type="number" step="0.01" value={form.temp_min_c} onChange={set("temp_min_c")} /></Field>
        <Field label="Suhu maks (°C)"><input type="number" step="0.01" value={form.temp_max_c} onChange={set("temp_max_c")} /></Field>
        <button className="btn" disabled={busy}>Buat</button>
      </form>
    </Card>
  );
}

function RowActions({ id, onDone }: { id: string; onDone: Done }) {
  const [attach, setAttach] = useState(false);
  const [deviceId, setDeviceId] = useState("");

  async function close() {
    if (!window.confirm(`Tutup pengiriman ${id}? Perangkat akan dilepas dan data pengiriman tidak bisa diubah lagi.`)) return;
    const { data, error } = await api.POST("/api/v1/shipments/{shipment_id}/close", { params: { path: { shipment_id: id } } });
    onDone(data ? { ok: true, text: `Pengiriman ${id} ditutup.` } : { ok: false, text: errorMessage(error) });
  }

  async function submitAttach(e: FormEvent) {
    e.preventDefault();
    const { data, error } = await api.POST("/api/v1/shipments/{shipment_id}/devices", {
      params: { path: { shipment_id: id } }, body: { device_id: deviceId } });
    if (data) { setAttach(false); setDeviceId(""); }
    onDone(data ? { ok: true, text: `Perangkat ${deviceId} dipasang pada ${id}.` } : { ok: false, text: errorMessage(error) });
  }

  return (
    <div className="card-actions">
      {attach ? (
        <form className="inline" onSubmit={submitAttach}>
          <input aria-label="Device ID" placeholder="Device ID" value={deviceId} onChange={(e) => setDeviceId(e.target.value)} required />
          <button className="btn">Pasang</button>
          <button type="button" className="btn btn-quiet" onClick={() => setAttach(false)}>Batal</button>
        </form>
      ) : (
        <>
          <button className="btn btn-quiet" onClick={() => setAttach(true)}>Pasang perangkat</button>
          <button className="btn btn-danger" onClick={close}>Tutup</button>
        </>
      )}
    </div>
  );
}
