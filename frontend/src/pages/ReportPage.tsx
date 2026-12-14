import { useMemo, useState, type FormEvent } from "react";
import { useSearchParams } from "react-router-dom";
import { api, downloadFile, errorMessage } from "../api/client";
import { ChartLegend, Episodes } from "../components/Episodes";
import { TempChart } from "../components/TempChart";
import { Chip, ErrorBox, Html, Loading, Pager, ResultTag } from "../components/ui";
import { useAuth } from "../auth/AuthContext";
import { episodes, isLate, statusOf } from "../lib/domain";
import { deg, HOUR, jam, n1, nn, tgl, tglJam, toMs } from "../lib/format";
import { unwrap } from "../lib/unwrap";
import { useAsync } from "../lib/useAsync";

const PER = 15;

export function ReportPage() {
  const [params, setParams] = useSearchParams();
  const id = params.get("id") ?? "";
  const [input, setInput] = useState(id);
  const list = useAsync(async () => unwrap(await api.GET("/api/v1/shipments")), []);
  const pick = (v: string) => { setInput(v); setParams(v ? { id: v } : {}); };

  return (
    <>
      <div><h1>Laporan perjalanan</h1><p className="muted" style={{ marginTop: 8 }}>Rekam jejak lengkap satu pengiriman. Berguna untuk pemeriksaan mutu atau klaim asuransi.</p></div>
      <form className="panel" style={{ gap: 10 }} onSubmit={(e: FormEvent) => { e.preventDefault(); pick(input.trim().toUpperCase()); }}>
        <div className="field"><label htmlFor="t-id">Nomor pengiriman</label>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            <input id="t-id" className="id" value={input} onChange={(e) => setInput(e.target.value)} autoComplete="off" style={{ flex: 1, minWidth: 180 }} placeholder="Contoh: SHP-2026-001" />
            <button className="btn solid" type="submit">Tampilkan</button>
          </div></div>
        <div className="pickers">
          {(list.data ?? []).map((s) => <button type="button" key={s.shipment_id} aria-pressed={id === s.shipment_id} onClick={() => pick(s.shipment_id)}>{s.commodity_type} · {s.shipment_id}</button>)}
        </div>
      </form>
      {id ? <Result id={id} /> : <div className="panel muted">Pilih pengiriman di atas untuk melihat laporannya.</div>}
    </>
  );
}

function Result({ id }: { id: string }) {
  const { hasRole } = useAuth();
  const [page, setPage] = useState(0);
  const [hum, setHum] = useState(false);
  const [dlError, setDlError] = useState<string | null>(null);
  const tr = useAsync(async () => unwrap(await api.GET("/api/v1/shipments/{shipment_id}/traceability", { params: { path: { shipment_id: id } } })), [id]);
  const syncs = useAsync(async () => unwrap(await api.GET("/api/v1/shipments/{shipment_id}/syncs", { params: { path: { shipment_id: id }, query: { limit: 15 } } })), [id]);
  const ms = tr.data?.measurements ?? [];
  const s = tr.data?.shipment;
  const eps = useMemo(() => episodes(ms, s?.temp_min_c ?? null, s?.temp_max_c ?? null), [ms, s?.temp_min_c, s?.temp_max_c]);

  if (tr.loading && !tr.data) return <Loading />;
  if (tr.error || !tr.data || !s) return <div className="panel">Nomor <b className="id">{id}</b> tidak ditemukan. Periksa lagi, contohnya SHP-2026-001.</div>;

  const lastM = ms[ms.length - 1];
  const st = statusOf(s, lastM ? { received_at: lastM.received_at, detection: lastM.detection } : null);
  const late = ms.filter(isLate).length;
  const bad = ms.filter((m) => m.detection.label === "Anomali").length;
  const ref = s.status === "AKTIF" ? Date.now() : toMs(s.closed_at);
  const from = ms[0] ? toMs(ms[0].measured_at) : ref - 12 * HOUR;
  const pages = Math.max(1, Math.ceil(ms.length / PER));
  const p = Math.min(page, pages - 1);

  async function download() {
    setDlError(null);
    try { await downloadFile(`/api/v1/shipments/${encodeURIComponent(id)}/report`, `${id}.csv`); }
    catch (e) { setDlError(e instanceof Error ? e.message : errorMessage(null)); }
  }

  return (
    <div style={{ display: "grid", gap: 22 }}>
      <section className="panel">
        <div className="dhead"><div><div className="eyebrow id">{s.shipment_id}</div><h2 className="h-xl">{s.commodity_type}</h2></div><Chip st={st} /></div>
        <p className="say" style={{ fontSize: 17 }}>
          {ms.length} catatan suhu dari {s.origin ?? "?"} ke {s.destination ?? "?"}.{" "}
          {bad ? <Html html={`<b style="color:var(--alert)">${bad} catatan di luar batas aman</b> dalam ${eps.length} kejadian.`} /> : "Semua dalam batas aman."}{" "}
          {late ? `${late} catatan sempat tertahan karena tanpa sinyal, lalu masuk belakangan.` : ""}
        </p>
        <dl className="info">
          <div><dt>Batas suhu aman</dt><dd>{s.temp_min_c != null && s.temp_max_c != null ? `${nn(s.temp_min_c)} sampai ${nn(s.temp_max_c)} °C` : "belum diisi"}</dd></div>
          <div><dt>Sopir</dt><dd>{hasRole("MANAJER") ? <span className="muted" style={{ fontWeight: 400 }}>Hanya terlihat oleh petugas</span> : s.driver_name ?? "–"}</dd></div>
          <div><dt>Didaftarkan</dt><dd>{tglJam(toMs(s.created_at))}</dd></div>
          <div><dt>Sampai</dt><dd>{s.closed_at ? tglJam(toMs(s.closed_at)) : "Masih dalam perjalanan"}</dd></div>
          <div><dt>Alat sensor</dt><dd>{tr.data.devices.map((r) => <div key={r.device_id + r.attached_at}>{r.device_id} ({tglJam(toMs(r.attached_at))} – {r.detached_at ? tglJam(toMs(r.detached_at)) : "sekarang"})</div>)}</dd></div>
        </dl>
        <TempChart items={ms} tmin={s.temp_min_c} tmax={s.temp_max_c} from={from} to={ref} episodes={eps} showHumidity={hum} label={s.commodity_type} />
        <ChartLegend humidity={hum} onHumidity={setHum} />
        <ErrorBox message={dlError} />
        <div className="actions" style={{ alignItems: "center" }}>
          <button className="btn solid" onClick={download}>Unduh laporan (CSV)</button>
          <span className="muted small">Berkas CSV bisa dibuka di Excel. Waktu dalam WIB.</span>
        </div>
      </section>
      <section className="panel"><h2>Kejadian selama perjalanan</h2><Episodes list={eps} showDate /></section>
      <details className="panel">
        <summary>Semua catatan suhu ({ms.length})</summary>
        <div className="tw"><table><thead><tr><th>Diukur</th><th>Masuk sistem</th><th>Alat</th><th>Suhu</th><th>Kelembapan</th><th>Hasil</th></tr></thead><tbody>
          {ms.slice(p * PER, (p + 1) * PER).map((m) => (
            <tr key={m.measurement_id}><td>{tgl(toMs(m.measured_at))} {jam(toMs(m.measured_at))}</td><td>{jam(toMs(m.received_at))}{isLate(m) && <> <span className="muted">· tertahan</span></>}</td><td>{m.device_id}</td><td>{deg(m.temperature)}</td><td>{m.humidity == null ? "–" : `${n1(m.humidity)}%`}</td><td><ResultTag label={m.detection.label} /></td></tr>))}
        </tbody></table></div>
        <Pager page={p} pages={pages} onPage={setPage} />
      </details>
      <details className="panel">
        <summary>Riwayat pengiriman data dari alat ({syncs.data?.length ?? 0})</summary>
        <p className="muted small">Setiap baris adalah satu kali alat mengirim data ke sistem. Data dobel dan data rusak tidak disimpan.</p>
        <div className="tw"><table><thead><tr><th>Masuk sistem</th><th>Alat</th><th>Jumlah data</th><th>Disimpan</th><th>Dobel</th><th>Rusak</th></tr></thead><tbody>
          {(syncs.data ?? []).map((x) => <tr key={x.received_at + x.device_id}><td>{tglJam(toMs(x.received_at))}</td><td>{x.device_id}</td><td>{x.items_total}</td><td>{x.items_accepted}</td><td>{x.items_duplicate}</td><td>{x.items_rejected}</td></tr>)}
        </tbody></table></div>
      </details>
    </div>
  );
}
