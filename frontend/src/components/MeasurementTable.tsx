import type { Schemas } from "../api/client";
import { StatusBadge } from "./ui";
import { formatDateTime, formatDelay, isDelayed } from "../lib/format";

type Measurement = Schemas["MeasurementOut"];

export function MeasurementTable({ items }: { items: Measurement[] }) {
  if (items.length === 0) return <p className="muted">Tidak ada pengukuran.</p>;
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Diukur pada</th><th>Diterima server pada</th><th>Tertunda</th>
            <th>Suhu</th><th>Kelembapan</th><th>Status</th><th>Model</th><th>Perangkat</th>
          </tr>
        </thead>
        <tbody>
          {items.map((m) => (
            <tr key={m.measurement_id} className={m.detection.label === "Anomali" ? "row-anomaly" : undefined}>
              <td>{formatDateTime(m.measured_at)}{m.time_flag === "AHEAD" && <> <span className="badge badge-delayed">Waktu perangkat di depan server</span></>}</td>
              <td>{formatDateTime(m.received_at)}</td>
              <td>{isDelayed(m.delay_seconds) ? <span className="badge badge-delayed">{formatDelay(m.delay_seconds)}</span> : formatDelay(m.delay_seconds)}</td>
              <td>{m.temperature.toFixed(2)} °C</td>
              <td>{m.humidity == null ? "-" : `${m.humidity.toFixed(1)} %`}</td>
              <td><StatusBadge detection={m.detection} /></td>
              <td>
                {m.detection.model_version ?? "-"}
                {m.detection.analyzed_at && <><br /><small className="muted">dianalisis {formatDateTime(m.detection.analyzed_at)}</small></>}
              </td>
              <td>{m.device_id}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
