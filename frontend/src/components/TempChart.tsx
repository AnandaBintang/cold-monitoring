import { useEffect, useMemo, useRef, useState } from "react";
import { niceStep } from "../lib/chart";
import type { Episode, Measurement } from "../lib/domain";
import { isLate } from "../lib/domain";
import { deg, HOUR, jam, nn, tgl, toMs } from "../lib/format";
import { ResultTag } from "./ui";

interface Props {
  items: Measurement[];
  tmin: number | null;
  tmax: number | null;
  from: number;
  to: number;
  episodes: Episode[];
  showHumidity?: boolean;
  label: string;
}

/**
 * Grafik suhu SVG. Setiap titik diletakkan di waktu ukur, bukan waktu terima, jadi data terlambat
 * tetap berada di tempat yang benar. Titik Anomali merah dan lebih besar, titik tertahan berongga,
 * dan keduanya punya keterangan teks di tooltip dan legenda (tidak bergantung warna).
 */
export function TempChart({ items, tmin, tmax, from, to, episodes, showHumidity, label }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [W, setW] = useState(800);
  const [hover, setHover] = useState<{ m: Measurement; x: number; y: number } | null>(null);

  useEffect(() => {
    const el = box.current;
    if (!el) return;
    const set = () => setW(Math.max(260, Math.round(el.clientWidth)));
    set();
    if (typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(set);
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  const g = useMemo(() => {
    const narrow = W < 520, L = narrow ? 36 : 46, Rr = 10, T = 14, B = 28;
    const TH = narrow ? 190 : Math.min(280, Math.round(W * 0.32)), TOT = T + TH + B;
    const end = to - from < HOUR ? from + HOUR : to;
    const xs = (t: number) => L + ((t - from) / (end - from)) * (W - L - Rr);
    const temps = items.map((m) => m.temperature);
    let lo = Math.min(...temps, tmin ?? Infinity), hi = Math.max(...temps, tmax ?? -Infinity);
    if (!isFinite(lo)) { lo = 0; hi = 10; }
    const st = niceStep(hi - lo + 2, 4);
    lo = Math.floor((lo - 0.8) / st) * st;
    hi = Math.ceil((hi + 0.8) / st) * st;
    const ys = (v: number) => T + ((hi - v) / (hi - lo)) * TH;
    const grid: number[] = [];
    for (let v = lo; v <= hi + 1e-9; v += st) grid.push(+v.toFixed(1));
    const span = end - from, maxLab = Math.max(3, Math.floor((W - L - Rr) / 64));
    const xstep = [1, 2, 3, 4, 6, 12, 24, 48].map((h) => h * HOUR).find((x) => span / x <= maxLab) ?? 96 * HOUR;
    const ticks: number[] = [];
    for (let t = Math.ceil((from + 7 * HOUR) / xstep) * xstep - 7 * HOUR; t <= end; t += xstep) ticks.push(t);
    return { L, Rr, T, TH, TOT, B, xs, ys, grid, ticks, xstep, end };
  }, [items, tmin, tmax, from, to, W]);

  const pts = useMemo(() => items.map((m) => ({ m, t: toMs(m.measured_at) })), [items]);
  const showDots = items.length <= Math.max(30, W / 9);

  function move(clientX: number) {
    const svg = box.current?.querySelector("svg");
    if (!svg || pts.length === 0) return;
    const r = svg.getBoundingClientRect();
    const vx = ((clientX - r.left) / r.width) * W;
    let best = pts[0], bd = Infinity;
    for (const p of pts) { const d = Math.abs(g.xs(p.t) - vx); if (d < bd) { bd = d; best = p; } }
    setHover({ m: best.m, x: (g.xs(best.t) / W) * r.width, y: (g.ys(best.m.temperature) / g.TOT) * r.height });
  }

  const humPts = showHumidity
    ? pts.filter((p) => p.m.humidity != null).map((p) => `${g.xs(p.t).toFixed(1)},${(g.T + ((100 - (p.m.humidity as number)) / 100) * g.TH).toFixed(1)}`).join(" ")
    : "";

  return (
    <div className="chart" ref={box}>
      <svg viewBox={`0 0 ${W} ${g.TOT}`} role="img" aria-label={`Grafik suhu ${label}`}>
        <g className="ax">
          {g.grid.map((v) => (
            <g key={v}>
              <line x1={g.L} x2={W - g.Rr} y1={g.ys(v)} y2={g.ys(v)} />
              <text x={g.L - 8} y={g.ys(v) + 4} textAnchor="end">{nn(v)}°</text>
            </g>
          ))}
          {g.ticks.map((t) => (
            <text key={t} x={g.xs(t)} y={g.TOT - 6} textAnchor="middle">{g.xstep >= 24 * HOUR ? tgl(t) : jam(t)}</text>
          ))}
        </g>
        {tmin != null && tmax != null && (
          <>
            <rect className="c-zone" x={g.L} y={g.ys(tmax)} width={W - g.L - g.Rr} height={g.ys(tmin) - g.ys(tmax)} rx={4} />
            <text className="c-lim" x={W - g.Rr - 6} y={g.ys(tmax) + 15} textAnchor="end">batas aman</text>
          </>
        )}
        {episodes.filter((e) => e.end >= from).map((e) => {
          const x1 = g.xs(Math.max(from, e.start)) - 6, x2 = g.xs(e.end) + 6;
          return <rect key={e.start} className="c-ep" x={x1} y={g.T} width={Math.max(12, x2 - x1)} height={g.TH} rx={4} />;
        })}
        {humPts && <polyline className="c-hum" points={humPts} />}
        {pts.length === 0
          ? <text x={W / 2} y={g.T + g.TH / 2} textAnchor="middle" style={{ fill: "var(--muted)" }}>Belum ada data pada rentang ini</text>
          : (
            <>
              <polyline className="c-line" points={pts.map((p) => `${g.xs(p.t).toFixed(1)},${g.ys(p.m.temperature).toFixed(1)}`).join(" ")} />
              {pts.map(({ m, t }) => {
                const cx = g.xs(t), cy = g.ys(m.temperature), l = m.detection.label;
                if (l === "Anomali") return <polygon key={m.measurement_id} className="c-bad" points={`${cx},${cy - 6.5} ${cx + 6},${cy + 5} ${cx - 6},${cy + 5}`} />;
                if (isLate(m)) return <circle key={m.measurement_id} className="c-late" cx={cx} cy={cy} r={4} />;
                if (!l) return <circle key={m.measurement_id} className="c-wait" cx={cx} cy={cy} r={3.5} />;
                return showDots ? <circle key={m.measurement_id} className="c-pt" cx={cx} cy={cy} r={2.2} /> : null;
              })}
            </>
          )}
        {hover && <line className="c-cur" x1={(hover.x / (box.current?.clientWidth || W)) * W} x2={(hover.x / (box.current?.clientWidth || W)) * W} y1={g.T} y2={g.T + g.TH} />}
        <rect x={g.L} y={g.T} width={W - g.L - g.Rr} height={g.TH} fill="transparent"
              onMouseMove={(e) => move(e.clientX)} onMouseLeave={() => setHover(null)}
              onTouchStart={(e) => move(e.touches[0].clientX)} />
      </svg>
      {hover && (
        <div className="tip" role="status" style={{ left: Math.max(0, hover.x > (box.current?.clientWidth ?? W) / 2 ? hover.x - 224 : hover.x + 14), top: Math.max(0, hover.y - 40) }}>
          <span className="t">{deg(hover.m.temperature)}</span>
          <span><ResultTag label={hover.m.detection.label} /></span>
          <span>Diukur pukul <b>{jam(toMs(hover.m.measured_at))}</b></span>
          <span className="muted">Masuk sistem pukul {jam(toMs(hover.m.received_at))}{isLate(hover.m) ? " (sempat tertahan)" : ""}</span>
        </div>
      )}
    </div>
  );
}
