import { CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { Schemas } from "../api/client";
import { formatDateTime, formatShortTime } from "../lib/format";

type Measurement = Schemas["MeasurementOut"];

/** Titik anomali berupa segitiga (bentuk, bukan hanya warna; NFR-13). */
function TriangleDot(props: { cx?: number; cy?: number; value?: number | null }) {
  const { cx, cy, value } = props;
  if (cx == null || cy == null || value == null) return null;
  const r = 8;
  return <polygon points={`${cx},${cy - r} ${cx + r},${cy + r * 0.8} ${cx - r},${cy + r * 0.8}`}
                  fill="#a3191f" stroke="#ffffff" strokeWidth={1} />;
}

interface Row { t: number; temperature: number; anomaly: number | null; iso: string }

export function TemperatureChart({ items }: { items: Measurement[] }) {
  if (items.length === 0) return null;
  // Urutan sumbu waktu mengikuti measured_at, bukan urutan kedatangan.
  const rows: Row[] = items.map((m) => ({
    t: new Date(m.measured_at).getTime(),
    temperature: m.temperature,
    anomaly: m.detection.label === "Anomali" ? m.temperature : null,
    iso: m.measured_at,
  }));
  return (
    <div className="chart" role="img" aria-label="Grafik suhu menurut waktu ukur; titik anomali ditandai segitiga merah">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={{ top: 8, right: 16, bottom: 8, left: 0 }}>
          <CartesianGrid strokeDasharray="3 3" opacity={0.4} />
          <XAxis dataKey="t" type="number" scale="time" domain={["dataMin", "dataMax"]}
                 tickFormatter={(v: number) => formatShortTime(new Date(v).toISOString())} minTickGap={40} />
          <YAxis unit=" °C" width={64} domain={["auto", "auto"]} />
          <Tooltip labelFormatter={(v: number) => "Diukur pada " + formatDateTime(new Date(v).toISOString())}
                   formatter={(v: number, name: string) => [`${v.toFixed(2)} °C`, name]} />
          <Legend />
          <Line type="monotone" dataKey="temperature" name="Suhu" stroke="#0b5cad" dot={false} strokeWidth={2} isAnimationActive={false} />
          <Line type="monotone" dataKey="anomaly" name="Anomali" stroke="none" isAnimationActive={false}
                dot={<TriangleDot />} activeDot={false} connectNulls={false} legendType="triangle" />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
