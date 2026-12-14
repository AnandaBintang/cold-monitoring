import { useEffect, useState, type FormEvent } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api, errorMessage } from "../api/client";
import { ErrorBox, Field, Loading } from "../components/ui";
import { num } from "../lib/domain";
import { unwrap } from "../lib/unwrap";
import { useAsync } from "../lib/useAsync";

const EMPTY = { kom: "", tmin: "", tmax: "", org: "", dst: "", drv: "", dev: "" };

export function ShipmentFormPage() {
  const { shipmentId } = useParams();
  const editing = !!shipmentId;
  const navigate = useNavigate();
  const [f, setF] = useState(EMPTY);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof EMPTY) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  const existing = useAsync(async () => editing
    ? unwrap(await api.GET("/api/v1/shipments/{shipment_id}", { params: { path: { shipment_id: shipmentId! } } })) : null, [shipmentId]);
  const devices = useAsync(async () => editing ? [] : unwrap(await api.GET("/api/v1/devices")), [editing]);
  useEffect(() => {
    const s = existing.data;
    if (s) setF({ kom: s.commodity_type, tmin: s.temp_min_c?.toString() ?? "", tmax: s.temp_max_c?.toString() ?? "",
      org: s.origin ?? "", dst: s.destination ?? "", drv: s.driver_name ?? "", dev: "" });
  }, [existing.data]);

  const free = (devices.data ?? []).filter((d) => d.is_active && !d.active_shipment_id);
  const back = editing ? `/shipments/${shipmentId}` : "/";

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    if (!f.kom.trim()) return setError("Isi dulu barang yang dikirim.");
    const lo = num(f.tmin), hi = num(f.tmax);
    if (lo != null && hi != null && lo > hi) return setError("Batas paling dingin tidak boleh lebih tinggi dari batas paling hangat.");
    setBusy(true);
    const body = { commodity_type: f.kom.trim(), temp_min_c: lo, temp_max_c: hi, origin: f.org.trim() || null,
      destination: f.dst.trim() || null, driver_name: f.drv.trim() || null };
    if (editing) {
      const { error: err } = await api.PUT("/api/v1/shipments/{shipment_id}", { params: { path: { shipment_id: shipmentId! } }, body });
      setBusy(false);
      if (err) return setError(errorMessage(err));
      return navigate(back);
    }
    const { data, error: err } = await api.POST("/api/v1/shipments", { body });
    if (!data) { setBusy(false); return setError(errorMessage(err)); }
    if (f.dev) {
      const att = await api.POST("/api/v1/shipments/{shipment_id}/devices", { params: { path: { shipment_id: data.shipment_id } }, body: { device_id: f.dev } });
      if (att.error) {
        setBusy(false);
        return setError(`Pengiriman ${data.shipment_id} sudah dibuat, tetapi alat gagal dipasang: ${errorMessage(att.error)} Buka pengirimannya untuk mencoba lagi.`);
      }
    }
    setBusy(false);
    navigate(`/shipments/${data.shipment_id}`);
  }

  if (editing && existing.loading) return <Loading />;
  return (
    <>
      <button className="textbtn back" onClick={() => navigate(back)}>← Kembali</button>
      <div>
        <h1>{editing ? "Ubah pengiriman" : "Pengiriman baru"}</h1>
        <p className="muted" style={{ marginTop: 8 }}>{editing ? <>Mengubah data <span className="id">{shipmentId}</span>.</> : "Isi sebelum truk berangkat. Nomor pengiriman dibuat otomatis."}</p>
      </div>
      <form className="panel form" onSubmit={submit} noValidate>
        <Field label="Barang apa yang dikirim?" htmlFor="f-kom"><input id="f-kom" value={f.kom} onChange={set("kom")} placeholder="Contoh: Ikan beku" /></Field>
        <Field label="Batas suhu aman" hint="Tanyakan ke pemilik barang. Contoh: vaksin 2 sampai 8 °C, daging beku −25 sampai −18 °C.">
          <div className="f2">
            <Field label="Paling dingin (°C)" htmlFor="f-min"><input id="f-min" type="number" step="0.1" inputMode="decimal" value={f.tmin} onChange={set("tmin")} /></Field>
            <Field label="Paling hangat (°C)" htmlFor="f-max"><input id="f-max" type="number" step="0.1" inputMode="decimal" value={f.tmax} onChange={set("tmax")} /></Field>
          </div>
        </Field>
        <div className="f2">
          <Field label="Berangkat dari" htmlFor="f-org"><input id="f-org" value={f.org} onChange={set("org")} placeholder="Kota asal" /></Field>
          <Field label="Tujuan" htmlFor="f-dst"><input id="f-dst" value={f.dst} onChange={set("dst")} placeholder="Kota tujuan" /></Field>
        </div>
        <Field label="Nama sopir (boleh dikosongkan)" htmlFor="f-drv" hint="Hanya terlihat oleh petugas dan admin."><input id="f-drv" value={f.drv} onChange={set("drv")} /></Field>
        {!editing && (
          <Field label="Alat sensor yang dipasang" htmlFor="f-dev" hint={free.length ? "Hanya alat yang sedang tidak dipakai yang muncul di sini." : "Semua alat sedang dipakai. Minta admin mendaftarkan alat baru."}>
            <select id="f-dev" value={f.dev} onChange={set("dev")}>
              <option value="">Pilih alat</option>
              {free.map((d) => <option key={d.device_id} value={d.device_id}>{d.device_id}{d.description ? ` · ${d.description}` : ""}</option>)}
            </select>
          </Field>
        )}
        <ErrorBox message={error} />
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <button className="btn solid" type="submit" disabled={busy}>{editing ? "Simpan perubahan" : "Simpan dan mulai pantau"}</button>
          <button className="btn" type="button" onClick={() => navigate(back)}>Batal</button>
        </div>
      </form>
    </>
  );
}
