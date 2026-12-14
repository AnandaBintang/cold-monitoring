import { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { Chip, ErrorBox, Gauge, Loading } from "../components/ui";
import { useDemo } from "../lib/demo";
import { countEpisodes, isLate, statusOf, type Card, type Kind } from "../lib/domain";
import { jam, lama, n1, startOfTodayIso, toMs } from "../lib/format";
import { unwrap } from "../lib/unwrap";
import { useAsync } from "../lib/useAsync";

const ORDER: Record<Kind, number> = { alert: 0, quiet: 1, wait: 2, safe: 3, none: 4, done: 5 };
const ICON_BAD = (
  <svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true"><path d="M17 3 32 30H2Z" fill="currentColor" /><path d="M17 13v8" stroke="var(--surface)" strokeWidth="3" strokeLinecap="round" /><circle cx="17" cy="25.5" r="1.8" fill="var(--surface)" /></svg>
);
const ICON_OK = (
  <svg width="34" height="34" viewBox="0 0 34 34" aria-hidden="true"><circle cx="17" cy="17" r="15" fill="currentColor" /><path d="m10 17.5 5 5 9-10" fill="none" stroke="var(--surface)" strokeWidth="3" strokeLinecap="round" strokeLinejoin="round" /></svg>
);

export function ShipmentsPage() {
  const { hasRole } = useAuth();
  const navigate = useNavigate();
  const [tab, setTab] = useState<"AKTIF" | "SELESAI">("AKTIF");
  const active = useAsync(async () => unwrap(await api.GET("/api/v1/dashboard/summary", { params: { query: { status: "AKTIF" } } })), [], 30_000);
  const done = useAsync(async () => unwrap(await api.GET("/api/v1/dashboard/summary", { params: { query: { status: "SELESAI" } } })), [], 60_000);
  // Mode demo menambah pengiriman dan data; daftar langsung menyegarkan diri, tidak menunggu 30 detik.
  const demoTick = useDemo();
  useEffect(() => { if (demoTick.shipmentId) active.reload(); }, [demoTick.shipmentId, demoTick.sent]);   // eslint-disable-line react-hooks/exhaustive-deps
  const shown = (tab === "AKTIF" ? active.data : done.data)?.shipments ?? [];
  const states = (active.data?.shipments ?? []).map((c) => statusOf(c, c.last_measurement));
  const bad = states.filter((s) => s.k === "alert").length;
  const quiet = states.filter((s) => s.k === "quiet").length;
  const sorted = [...shown].sort((a, b) => ORDER[statusOf(a, a.last_measurement).k] - ORDER[statusOf(b, b.last_measurement).k]);

  return (
    <>
      {active.data && (
        <div className={`banner ${bad ? "alert" : ""}`} data-tour="banner">
          {bad ? ICON_BAD : ICON_OK}
          <div>
            {bad
              ? <><b>{bad} pengiriman perlu dicek sekarang</b><span>Suhunya di luar batas aman. Hubungi sopir atau petugas gudang.</span></>
              : <><b>Semua pengiriman dalam batas aman</b><span>{quiet ? `${quiet} pengiriman belum mengirim kabar baru, kemungkinan sedang tanpa sinyal.` : "Tidak ada yang perlu Anda lakukan sekarang."}</span></>}
          </div>
        </div>
      )}
      <div className="headrow">
        <h1>Pengiriman</h1>
        <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
          <div className="tabs">
            <button aria-pressed={tab === "AKTIF"} onClick={() => setTab("AKTIF")}>Dalam perjalanan ({active.data?.shipments.length ?? 0})</button>
            <button aria-pressed={tab === "SELESAI"} onClick={() => setTab("SELESAI")}>Sudah sampai ({done.data?.shipments.length ?? 0})</button>
          </div>
          {hasRole("ADMINISTRATOR", "OPERATOR") && <button className="btn solid sm" onClick={() => navigate("/shipments/new")}>+ Pengiriman baru</button>}
        </div>
      </div>
      <ErrorBox message={active.error ?? done.error} />
      {active.loading && !active.data && <Loading />}
      <div className="list">
        {sorted.map((c, i) => <ShipCard key={c.shipment_id} c={c} first={i === 0} onOpen={() => navigate(`/shipments/${c.shipment_id}`)} />)}
        {active.data && sorted.length === 0 && <div className="panel muted">Belum ada pengiriman di sini.</div>}
      </div>
    </>
  );
}

function ShipCard({ c, first, onOpen }: { c: Card; first: boolean; onOpen: () => void }) {
  const demoShipment = useDemo().shipmentId;
  const last = c.last_measurement;
  const st = statusOf(c, last);
  // Kejadian hari ini diambil dari log anomali pengiriman ini; hanya untuk yang masih berjalan.
  const today = useAsync(async () => {
    if (c.status !== "AKTIF" || !c.anomaly_count) return 0;
    const page = unwrap(await api.GET("/api/v1/shipments/{shipment_id}/anomalies", {
      params: { path: { shipment_id: c.shipment_id }, query: { from: startOfTodayIso(), limit: 200 } } }));
    return countEpisodes(page.items.map((m) => toMs(m.measured_at)));
  }, [c.shipment_id, c.anomaly_count, c.status]);

  let note: JSX.Element | null = null;
  if (st.k === "quiet" && last) note = <div className="ship-note q">Data terakhir masuk {lama(Date.now() - toMs(last.received_at))} lalu. Mungkin sedang tanpa sinyal.</div>;
  else if (st.k === "alert") note = <div className="ship-note">Suhu terakhir di luar batas aman.</div>;
  else if (today.data && c.status === "AKTIF") note = <div className="ship-note">Suhu sempat bermasalah {today.data} kali hari ini.</div>;

  return (
    <div className="ship" role="link" tabIndex={0} aria-label={`Buka pengiriman ${c.shipment_id}, ${c.commodity_type}`}
         onClick={onOpen} onKeyDown={(e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); onOpen(); } }}
         data-tour={first ? "card" : undefined} data-tour-id={c.shipment_id === demoShipment ? "demo-card" : `card-${c.shipment_id}`}>
      <div className={`ship-temp ${st.k}`}><span className="big">{last ? n1(last.temperature) : "–"}<small>°C</small></span><span className="cap">suhu terakhir</span></div>
      <div className="ship-body">
        <div className="ship-top"><h3>{c.commodity_type}</h3><span data-tour={first ? "chip" : undefined}><Chip st={st} /></span></div>
        <div className="ship-route">{c.origin ?? "?"} → {c.destination ?? "?"} · <span className="id">{c.shipment_id}</span></div>
        {last && <Gauge tmin={c.temp_min_c} tmax={c.temp_max_c} t={last.temperature} k={st.k} />}
        {last && (
          <div className="ship-time" data-tour={first ? "time" : undefined}>
            Diukur pukul <b>{jam(toMs(last.measured_at))}</b>, masuk sistem pukul <b>{jam(toMs(last.received_at))}</b>
            {isLate(last) && <> <span className="muted">(tertahan {lama(last.delay_seconds * 1000)})</span></>}
          </div>
        )}
        {note}
      </div>
    </div>
  );
}
