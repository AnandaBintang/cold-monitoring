import { useMemo, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { ChartLegend, Episodes } from "../components/Episodes";
import { TempChart } from "../components/TempChart";
import { TrackMap, type TrackPoint } from "../components/TrackMap";
import { Chip, ErrorBox, Flash, Html, Loading, Pager, Panel, ResultTag, Gauge } from "../components/ui";
import { episodes, isLate, statusOf } from "../lib/domain";
import { HOUR, deg, lama, n1, nn, tgl, toMs, when } from "../lib/format";
import { unwrap } from "../lib/unwrap";
import { useAsync } from "../lib/useAsync";
import { useMeasurements } from "../lib/useMeasurements";

type Range = 6 | 12 | "all";
const PER = 12;

export function ShipmentDetailPage() {
  const { shipmentId = "" } = useParams();
  const { hasRole } = useAuth();
  const navigate = useNavigate();
  const canEdit = hasRole("ADMINISTRATOR", "OPERATOR");
  const [range, setRange] = useState<Range>(12);
  const [hum, setHum] = useState(false);
  const [page, setPage] = useState(0);
  const [confirm, setConfirm] = useState(false);
  const [flash, setFlash] = useState<{ ok: boolean; text: string } | null>(null);

  const info = useAsync(async () => unwrap(await api.GET("/api/v1/shipments/{shipment_id}", { params: { path: { shipment_id: shipmentId } } })), [shipmentId]);
  const s = info.data;
  const active = s?.status === "AKTIF";
  const card = useAsync(async () => {
    const sum = unwrap(await api.GET("/api/v1/dashboard/summary", { params: { query: { status: s?.status === "SELESAI" ? "SELESAI" : "AKTIF" } } }));
    return sum.shipments.find((c) => c.shipment_id === shipmentId) ?? null;
  }, [shipmentId, s?.status], 30_000);

  const ref = active ? Date.now() : toMs(s?.closed_at) || Date.now();
  // Dibulatkan ke menit agar parameter tidak berubah tiap render.
  const refMin = Math.floor(ref / 60_000) * 60_000;
  const fromMs = range === "all" ? undefined : refMin - range * HOUR;
  const hist = useMeasurements(shipmentId, fromMs ? new Date(fromMs).toISOString() : undefined, active ? 30_000 : undefined);
  const items = hist.items;
  const first = items[0] ? toMs(items[0].measured_at) : refMin - 12 * HOUR;
  const from = fromMs ?? first;

  const last = card.data?.last_measurement ?? null;
  const st = s ? statusOf(s, last) : null;
  const eps = useMemo(() => episodes(items, s?.temp_min_c ?? null, s?.temp_max_c ?? null), [items, s?.temp_min_c, s?.temp_max_c]);
  const track = useMemo<TrackPoint[]>(() => items.filter((m) => m.latitude != null && m.longitude != null).map((m) => ({
    lat: m.latitude as number, lon: m.longitude as number, anomaly: m.detection.label === "Anomali",
    label: `${when(toMs(m.measured_at))} · ${deg(m.temperature)}` })), [items]);

  const desc = useMemo(() => [...items].reverse(), [items]);
  const pages = Math.max(1, Math.ceil(desc.length / PER));
  const p = Math.min(page, pages - 1);

  async function close() {
    const { data, error } = await api.POST("/api/v1/shipments/{shipment_id}/close", { params: { path: { shipment_id: shipmentId } } });
    setConfirm(false);
    if (data) { setFlash({ ok: true, text: `Pengiriman ${shipmentId} ditandai sudah sampai.` }); info.reload(); card.reload(); }
    else setFlash({ ok: false, text: errorMessage(error) });
  }

  if (info.loading && !s) return <Loading />;
  if (info.error || !s || !st) return <><ErrorBox message={info.error ?? "Pengiriman tidak ditemukan."} /><Link className="textbtn" to="/">← Semua pengiriman</Link></>;

  let say: string;
  const hasLim = s.temp_min_c != null && s.temp_max_c != null;
  const lim = hasLim ? `${nn(s.temp_min_c)} sampai ${nn(s.temp_max_c)} °C` : "belum diisi";
  if (!last) say = "Belum ada data dari alat sensor.";
  else if (st.k === "done") say = `Pengiriman ini sudah sampai pada ${tgl(toMs(s.closed_at))}. ${eps.length ? `Selama perjalanan suhu sempat bermasalah <b>${eps.length} kali</b>.` : "Suhu selalu dalam batas aman selama perjalanan."}`;
  else if (st.k === "quiet") say = `Belum ada data baru selama <b>${lama(Date.now() - toMs(last.received_at))}</b>. Mungkin truk atau kapal sedang tanpa sinyal. Alat tetap mencatat suhu, dan datanya akan masuk otomatis saat sinyal kembali.`;
  else if (st.k === "alert") say = `<b>Suhu terakhir ditandai di luar batas aman</b>${hasLim ? ` (${lim})` : ""}. Segera hubungi sopir untuk memeriksa pendingin.`;
  else if (st.k === "wait") say = "Data baru saja masuk dan sedang diperiksa sistem. Hasilnya muncul dalam beberapa detik.";
  else say = `${hasLim ? `Suhu saat ini aman, di dalam batas ${lim}.` : "Hasil pemeriksaan otomatis: Normal. Batas suhu aman belum diisi, jadi suhu belum bisa dibandingkan dengan batas."}${eps.length ? ` Sebelumnya suhu sempat bermasalah ${eps.length} kali; lihat bagian Kejadian.` : ""}`;

  return (
    <>
      <Flash flash={flash} />
      <button className="textbtn back" onClick={() => navigate("/")}>← Semua pengiriman</button>
      <div className="dhead">
        <div><div className="eyebrow">{s.origin ?? "?"} → {s.destination ?? "?"} · <span className="id">{s.shipment_id}</span></div><h1>{s.commodity_type}</h1></div>
        <Chip st={st} />
      </div>
      <ErrorBox message={hist.error ?? card.error} />
      <div className="dlayout">
        <div className="dmain">
          <section className="panel" data-tour="chart">
            <div className="ctrl"><h2>Suhu selama perjalanan</h2>
              <div className="tabs">
                {([[6, "6 jam"], [12, "12 jam"], ["all", "Semua"]] as [Range, string][]).map(([v, t]) =>
                  <button key={String(v)} aria-pressed={range === v} onClick={() => { setRange(v); setPage(0); }}>{t}</button>)}
              </div>
            </div>
            <TempChart items={items} tmin={s.temp_min_c} tmax={s.temp_max_c} from={from} to={refMin} episodes={eps} showHumidity={hum} label={s.commodity_type} />
            <ChartLegend humidity={hum} onHumidity={setHum} />
            <p className="muted small">Setiap titik diletakkan di jam suhu diukur, jadi data yang terlambat masuk tetap berada di tempat yang benar.{hist.truncated && " Rentang ini sangat padat; hanya 10.000 titik pertama yang dimuat."}</p>
          </section>
          <section className="panel" data-tour="events"><h2>Kejadian</h2><Episodes list={eps} /></section>
          <details className="panel">
            <summary>Semua catatan suhu ({items.length})</summary>
            <div className="tw"><table><thead><tr><th>Diukur</th><th>Masuk sistem</th><th>Suhu</th><th>Kelembapan</th><th>Hasil</th></tr></thead><tbody>
              {desc.slice(p * PER, (p + 1) * PER).map((m) => (
                <tr key={m.measurement_id}>
                  <td>{when(toMs(m.measured_at))}</td>
                  <td>{when(toMs(m.received_at))}{isLate(m) && <> <span className="muted">· tertahan</span></>}</td>
                  <td>{deg(m.temperature)}</td><td>{m.humidity == null ? "–" : `${n1(m.humidity)}%`}</td>
                  <td><ResultTag label={m.detection.label} /></td>
                </tr>))}
            </tbody></table></div>
            <Pager page={p} pages={pages} onPage={setPage} prev="Lebih baru" next="Lebih lama" />
          </details>
          {track.length > 0 && <Panel title="Lokasi"><TrackMap points={track} /></Panel>}
        </div>
        <div className="dside">
          <section className="panel now" data-tour="now">
            <div>
              <div className="big num" style={{ color: `var(--${st.k === "alert" ? "alert" : st.k === "safe" ? "safe" : "quiet"})` }}>{last ? n1(last.temperature) : "–"}<small>°C</small></div>
              <div className="cap">suhu terakhir yang diterima</div>
              {last && <Gauge tmin={s.temp_min_c} tmax={s.temp_max_c} t={last.temperature} k={st.k} />}
            </div>
            <div style={{ display: "grid", gap: 14 }}>
              <p className="say"><Html html={say} /></p>
              {last && (
                <dl className="times">
                  <dt>Diukur alat</dt><dd>{when(toMs(last.measured_at))}</dd>
                  <dt>Masuk sistem</dt><dd>{when(toMs(last.received_at))}{isLate(last) && <> <span className="muted" style={{ fontWeight: 400 }}>(tertahan {lama(last.delay_seconds * 1000)})</span></>}</dd>
                </dl>)}
            </div>
          </section>
          <section className="panel infop"><h2>Info pengiriman</h2>
            <dl className="info">
              <div><dt>Barang</dt><dd>{s.commodity_type}</dd></div>
              <div><dt>Batas suhu aman</dt><dd>{lim}</dd></div>
              <div><dt>Rute</dt><dd>{s.origin ?? "–"} → {s.destination ?? "–"}</dd></div>
              <div><dt>Sopir</dt><dd>{hasRole("MANAJER") ? <span className="muted" style={{ fontWeight: 400 }}>Hanya terlihat oleh petugas</span> : s.driver_name ?? "–"}</dd></div>
              <div><dt>Alat sensor</dt><dd>{s.devices.map((d) => d.device_id).join(", ") || "–"}</dd></div>
              <div><dt>Lokasi</dt><dd>{track.length ? `${track.length} titik GPS` : <span className="muted" style={{ fontWeight: 400 }}>Belum tersedia (alat belum mengirim GPS)</span>}</dd></div>
            </dl>
            {canEdit && active ? (confirm
              ? <div className="confirm" role="alertdialog" aria-label="Konfirmasi sampai"><b>Barang sudah diterima di tujuan?</b><span>Pengiriman akan dipindah ke “Sudah sampai”. Catatan suhunya tetap bisa dilihat di Laporan.</span>
                  <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}><button className="btn solid" onClick={close}>Ya, sudah sampai</button><button className="btn" onClick={() => setConfirm(false)}>Batal</button></div></div>
              : <div className="actions"><button className="btn solid" onClick={() => setConfirm(true)}>Tandai sudah sampai</button><button className="btn" onClick={() => navigate(`/shipments/${shipmentId}/edit`)}>Ubah data</button><button className="btn" onClick={() => navigate(`/report?id=${shipmentId}`)}>Lihat laporan</button></div>)
              : <div className="actions"><button className="btn" onClick={() => navigate(`/report?id=${shipmentId}`)}>Lihat laporan lengkap</button></div>}
          </section>
        </div>
      </div>
    </>
  );
}
