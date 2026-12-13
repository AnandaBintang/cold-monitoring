import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, downloadFile, errorMessage } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { MeasurementTable } from "../components/MeasurementTable";
import { TemperatureChart } from "../components/TemperatureChart";
import { TrackMap, type TrackPoint } from "../components/TrackMap";
import { Card, ErrorBox, Field, Loading, StatusBadge } from "../components/ui";
import { formatDateTime, localInputToIso } from "../lib/format";
import { unwrap } from "../lib/unwrap";
import { useAsync } from "../lib/useAsync";
import { usePaged } from "../lib/usePaged";

export function ShipmentDetailPage() {
  const { shipmentId = "" } = useParams();
  const { user } = useAuth();
  const [fromInput, setFromInput] = useState("");
  const [toInput, setToInput] = useState("");
  const [applied, setApplied] = useState<{ from?: string; to?: string }>({});
  const [downloadError, setDownloadError] = useState<string | null>(null);

  const info = useAsync(async () => {
    const list = unwrap(await api.GET("/api/v1/shipments"));
    const found = list.find((s) => s.shipment_id === shipmentId);
    if (!found) throw new Error("Pengiriman tidak ditemukan.");
    return found;
  }, [shipmentId]);
  const history = usePaged("measurements", shipmentId, applied.from, applied.to);

  const track = useMemo<TrackPoint[]>(() => history.items
    .filter((m) => m.latitude != null && m.longitude != null)
    .map((m) => ({
      lat: m.latitude as number, lon: m.longitude as number, anomaly: m.detection.label === "Anomali",
      label: `${formatDateTime(m.measured_at)} · ${m.temperature.toFixed(2)} °C`,
    })), [history.items]);

  async function download() {
    setDownloadError(null);
    try {
      await downloadFile(`/api/v1/shipments/${encodeURIComponent(shipmentId)}/report`, `${shipmentId}.csv`);
    } catch (e) {
      setDownloadError(e instanceof Error ? e.message : errorMessage(null));
    }
  }

  const s = info.data;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>{shipmentId}</h1>
          {s && (
            <p className="muted">
              {s.commodity_type} · {s.origin ?? "?"} → {s.destination ?? "?"} · status {s.status === "AKTIF" ? "Aktif" : "Selesai"}
              {s.driver_name && ` · pengemudi ${s.driver_name}`}
            </p>
          )}
        </div>
        <div className="card-actions">
          <Link className="btn btn-quiet" to={`/shipments/${shipmentId}/anomalies`}>Log anomali</Link>
          <button className="btn" onClick={download}>Unduh laporan CSV</button>
        </div>
      </div>
      <ErrorBox message={info.error ?? downloadError} />

      <Card title="Rentang waktu ukur">
        <form className="inline" onSubmit={(e) => { e.preventDefault(); setApplied({ from: localInputToIso(fromInput), to: localInputToIso(toInput) }); }}>
          <Field label="Dari"><input type="datetime-local" value={fromInput} onChange={(e) => setFromInput(e.target.value)} /></Field>
          <Field label="Sampai"><input type="datetime-local" value={toInput} onChange={(e) => setToInput(e.target.value)} /></Field>
          <button className="btn">Terapkan</button>
          <button type="button" className="btn btn-quiet" onClick={() => { setFromInput(""); setToInput(""); setApplied({}); }}>Reset</button>
        </form>
        <p className="muted">Waktu mengikuti zona waktu peramban Anda. Urutan data selalu menurut waktu ukur sensor, jadi data terlambat muncul di posisi kronologisnya.</p>
      </Card>

      <ErrorBox message={history.error} />
      <Card title="Grafik suhu"><TemperatureChart items={history.items} />{history.items.length === 0 && !history.loading && <p className="muted">Belum ada data.</p>}</Card>
      <Card title="Lokasi"><TrackMap points={track} /></Card>
      <Card title={`Riwayat pengukuran (${history.items.length}${history.hasMore ? "+" : ""})`}
            actions={user && <StatusLegend />}>
        <MeasurementTable items={history.items} />
        {history.loading && <Loading />}
        {history.hasMore && !history.loading && <p><button className="btn btn-quiet" onClick={history.loadMore}>Muat lebih banyak</button></p>}
      </Card>
    </>
  );
}

function StatusLegend() {
  return (
    <span className="muted" aria-label="Keterangan status">
      <StatusBadge detection={{ label: "Normal" }} /> <StatusBadge detection={{ label: "Anomali" }} /> <StatusBadge detection={null} />
    </span>
  );
}
