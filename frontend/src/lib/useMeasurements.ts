import { useEffect, useState } from "react";
import { api, errorMessage } from "../api/client";
import type { Measurement } from "./domain";

const PAGE = 500;
const MAX_PAGES = 20;     // batas pengaman: 10.000 titik; grafik tidak perlu lebih rapat dari itu

/** Semua pengukuran sejak `fromIso` (urut waktu ukur). Dimuat ulang tiap `refreshMs` bila diberikan. */
export function useMeasurements(shipmentId: string, fromIso: string | undefined, refreshMs?: number) {
  const [items, setItems] = useState<Measurement[]>([]);
  const [loading, setLoading] = useState(true);
  const [truncated, setTruncated] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    if (!refreshMs) return;
    const id = setInterval(() => setTick((t) => t + 1), refreshMs);
    return () => clearInterval(id);
  }, [refreshMs]);

  useEffect(() => {
    let cancelled = false;
    (async () => {
      const all: Measurement[] = [];
      let cursor: string | undefined;
      for (let i = 0; i < MAX_PAGES; i++) {
        const { data, error: err } = await api.GET("/api/v1/shipments/{shipment_id}/measurements", {
          params: { path: { shipment_id: shipmentId }, query: { from: fromIso, limit: PAGE, cursor } } });
        if (!data) throw new Error(errorMessage(err));
        all.push(...data.items);
        cursor = data.next_cursor ?? undefined;
        if (!cursor) break;
      }
      if (!cancelled) { setItems(all); setTruncated(!!cursor); setError(null); }
    })()
      .catch((e: unknown) => { if (!cancelled) setError(e instanceof Error ? e.message : "Terjadi kesalahan."); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [shipmentId, fromIso, tick]);

  return { items, loading, truncated, error };
}
