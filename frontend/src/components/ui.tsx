import type { ReactNode } from "react";
import { statusOf, type Detection } from "../lib/format";

/** Status selalu berupa teks dengan simbol; warna hanya pelengkap (NFR-13). */
export function StatusBadge({ detection }: { detection: Detection | null | undefined }) {
  const { kind, text } = statusOf(detection);
  const symbol = kind === "anomaly" ? "▲" : kind === "normal" ? "●" : "○";
  return (
    <span className={`badge badge-${kind}`}>
      <span aria-hidden="true">{symbol}</span> {text}
    </span>
  );
}

export function ErrorBox({ message }: { message: string | null }) {
  if (!message) return null;
  return <div className="alert alert-error" role="alert">{message}</div>;
}

export function Loading({ label = "Memuat..." }: { label?: string }) {
  return <p className="muted" role="status">{label}</p>;
}

export function Card({ title, children, actions }: { title?: ReactNode; children: ReactNode; actions?: ReactNode }) {
  return (
    <section className="card">
      {(title || actions) && (
        <header className="card-head">
          {title && <h2>{title}</h2>}
          {actions && <div className="card-actions">{actions}</div>}
        </header>
      )}
      {children}
    </section>
  );
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
      {hint && <small className="muted">{hint}</small>}
    </label>
  );
}
