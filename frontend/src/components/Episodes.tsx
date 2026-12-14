import type { Episode } from "../lib/domain";
import { LATE_MS, jam, lama, sameDay, tgl } from "../lib/format";
import { Html } from "./ui";

export function Episodes({ list, showDate = false }: { list: Episode[]; showDate?: boolean }) {
  if (list.length === 0) return <div className="none-ev">✓ Tidak ada kejadian. Suhu selalu dalam batas aman.</div>;
  return (
    <div className="events">
      {list.map((e) => (
        <div className="ev" key={e.start}>
          <div className="when">
            {showDate && <>{tgl(e.start)}<br /></>}{jam(e.start)}{e.end > e.start && `–${jam(e.end)}`}
            {!showDate && !sameDay(e.start, Date.now()) && <><br /><span className="muted small">{tgl(e.start)}</span></>}
          </div>
          <div className="what">
            <Html html={e.text} />
            {e.delayMs > LATE_MS
              ? <span className="muted small">Data ini baru masuk pukul {jam(e.arrived)} karena alat sempat tanpa sinyal {lama(e.delayMs)}.</span>
              : <span className="muted small">Terdeteksi beberapa saat setelah diukur.</span>}
          </div>
        </div>
      ))}
    </div>
  );
}

export function ChartLegend({ humidity, onHumidity }: { humidity: boolean; onHumidity: (v: boolean) => void }) {
  return (
    <div className="ctrl">
      <div className="legend">
        <span><svg width="26" height="12" aria-hidden="true"><rect width="26" height="12" rx="3" className="c-zone" /></svg>Batas aman</span>
        <span><svg width="14" height="14" aria-hidden="true"><polygon points="7,1 13,12 1,12" className="c-bad" /></svg>Di luar batas (segitiga merah)</span>
        <span><svg width="12" height="12" aria-hidden="true"><circle cx="6" cy="6" r="4.5" className="c-late" /></svg>Sempat tertahan (tanpa sinyal)</span>
      </div>
      <label className="check"><input type="checkbox" checked={humidity} onChange={(e) => onHumidity(e.target.checked)} />Tampilkan kelembapan</label>
    </div>
  );
}
