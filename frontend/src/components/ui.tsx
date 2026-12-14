import type { ReactNode } from "react";
import { clamp } from "../lib/chart";
import { nn, deg } from "../lib/format";
import type { Status } from "../lib/domain";

/** Status selalu berupa teks dengan simbol; warna hanya pelengkap (NFR-13). */
export function Chip({ st }: { st: Status }) {
  return <span className={`chip ${st.k}`}><i aria-hidden="true"><b>{st.g}</b></i>{st.t}</span>;
}

export function ResultTag({ label }: { label: string | null | undefined }) {
  if (label === "Anomali") return <span className="lbl-tag bad">Di luar batas</span>;
  if (label === "Normal") return <span className="lbl-tag ok">Aman</span>;
  return <span className="lbl-tag">Sedang diperiksa</span>;
}

/** Posisi suhu terhadap batas aman. */
export function Gauge({ tmin, tmax, t, k }: { tmin: number | null; tmax: number | null; t: number | null; k: string }) {
  if (tmin == null || tmax == null || t == null) return null;
  const span = Math.max(1, tmax - tmin), lo = tmin - span * 0.7, hi = tmax + span * 0.7;
  const p = (v: number) => clamp(((v - lo) / (hi - lo)) * 100, 1, 99);
  return (
    <div className="gauge" role="img" aria-label={`Suhu ${deg(t)}; batas aman ${nn(tmin)} sampai ${nn(tmax)} °C`}>
      <div className="g-track">
        <div className="g-zone" style={{ left: `${p(tmin)}%`, width: `${p(tmax) - p(tmin)}%` }} />
        <div className={`g-mark ${k}`} style={{ left: `${p(t)}%` }} />
      </div>
      <div className="g-lab"><span style={{ left: `${p(tmin)}%` }}>{nn(tmin)}°</span><span style={{ left: `${p(tmax)}%` }}>{nn(tmax)}°</span></div>
    </div>
  );
}

export function Flash({ flash }: { flash: { ok: boolean; text: string } | null }) {
  if (!flash) return null;
  return <div className={`flash ${flash.ok ? "ok" : "bad"}`} role="status">{flash.text}</div>;
}

export function ErrorBox({ message }: { message: string | null }) {
  if (!message) return null;
  return <div className="flash bad" role="alert">{message}</div>;
}

export function Loading({ label = "Memuat..." }: { label?: string }) {
  return <p className="muted" role="status">{label}</p>;
}

export function Field({ label, hint, htmlFor, children }: { label?: string; hint?: string; htmlFor?: string; children: ReactNode }) {
  return (
    <div className="field">
      {label && <label htmlFor={htmlFor}>{label}</label>}
      {hint && <span className="hint">{hint}</span>}
      {children}
    </div>
  );
}

export function Panel({ title, children, className }: { title?: string; children: ReactNode; className?: string }) {
  return <section className={`panel ${className ?? ""}`}>{title && <h2>{title}</h2>}{children}</section>;
}

/** Teks yang dibuat sendiri oleh kode ini (bukan masukan pengguna) dan memuat <b>. */
export function Html({ html, className }: { html: string; className?: string }) {
  return <span className={className} dangerouslySetInnerHTML={{ __html: html }} />;
}

export function Pager({ page, pages, onPage, prev = "Sebelumnya", next = "Berikutnya" }:
  { page: number; pages: number; onPage: (p: number) => void; prev?: string; next?: string }) {
  return (
    <div className="pager">
      {page + 1} / {pages}
      <button className="btn sm" disabled={page === 0} onClick={() => onPage(page - 1)}>{prev}</button>
      <button className="btn sm" disabled={page >= pages - 1} onClick={() => onPage(page + 1)}>{next}</button>
    </div>
  );
}
