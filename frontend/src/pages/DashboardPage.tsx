import { Link } from "react-router-dom";
import { api } from "../api/client";
import { Card, ErrorBox, Loading, StatusBadge } from "../components/ui";
import { formatDateTime, formatDelay, formatTemp, isDelayed } from "../lib/format";
import { unwrap } from "../lib/unwrap";
import { useAsync } from "../lib/useAsync";

const REFRESH_MS = 30_000;

export function DashboardPage() {
  const { data, error, loading } = useAsync(
    async () => unwrap(await api.GET("/api/v1/dashboard/summary")), [], REFRESH_MS);

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Dashboard</h1>
          <p className="muted">Pengiriman aktif. Diperbarui otomatis tiap 30 detik. Setiap kartu menunjukkan waktu ukur sensor dan waktu server menerima data.</p>
        </div>
      </div>
      <ErrorBox message={error} />
      {loading && !data && <Loading />}
      {data && (
        <>
          <div className="stat">
            <div><strong>{data.active_shipments}</strong> pengiriman aktif</div>
            <div><strong>{data.anomaly_total}</strong> pengukuran anomali</div>
          </div>
          {data.shipments.length === 0 && <p className="muted">Belum ada pengiriman aktif.</p>}
          <div className="grid">
            {data.shipments.map((s) => {
              const last = s.last_measurement;
              return (
                <Card key={s.shipment_id} title={<Link to={`/shipments/${s.shipment_id}`}>{s.shipment_id}</Link>}>
                  <p className="muted">
                    {s.commodity_type}
                    {s.origin || s.destination ? ` · ${s.origin ?? "?"} → ${s.destination ?? "?"}` : ""}
                  </p>
                  {last ? (
                    <>
                      <div className="big-temp">{formatTemp(last.temperature)}</div>
                      <StatusBadge detection={last.detection} />
                      <dl className="kv">
                        <dt>Diukur pada</dt><dd>{formatDateTime(last.measured_at)}</dd>
                        <dt>Diterima server pada</dt><dd>{formatDateTime(last.received_at)}</dd>
                        <dt>Keterlambatan</dt><dd>{formatDelay(last.delay_seconds)}</dd>
                        <dt>Perangkat</dt><dd>{last.device_id}</dd>
                      </dl>
                      {isDelayed(last.delay_seconds) && (
                        <div className="alert alert-warn" role="note">
                          <strong>Data tertunda.</strong> Pengukuran ini bukan pembacaan real-time; perangkat kemungkinan sempat offline.
                        </div>
                      )}
                    </>
                  ) : (
                    <p className="muted">Belum ada data pengukuran.</p>
                  )}
                  <p>Anomali tercatat: <strong>{s.anomaly_count}</strong>{" "}
                    {s.anomaly_count > 0 && <Link to={`/shipments/${s.shipment_id}/anomalies`}>Lihat log</Link>}
                  </p>
                </Card>
              );
            })}
          </div>
        </>
      )}
    </>
  );
}
