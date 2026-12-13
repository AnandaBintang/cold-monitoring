import { useCallback, useEffect, useState } from "react";
import { api, errorMessage, type Schemas } from "../api/client";

type Measurement = Schemas["MeasurementOut"];
export type PagedKind = "measurements" | "anomalies";

/** Halaman keyset dari riwayat atau log anomali. Ganti filter = mulai dari awal. */
export function usePaged(kind: PagedKind, shipmentId: string, from?: string, to?: string) {
  const [items, setItems] = useState<Measurement[]>([]);
  const [next, setNext] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchPage = useCallback(async (cursor: string | null) => {
    const path = kind === "measurements"
      ? "/api/v1/shipments/{shipment_id}/measurements"
      : "/api/v1/shipments/{shipment_id}/anomalies";
    const { data, error: err } = await api.GET(path, {
      params: { path: { shipment_id: shipmentId }, query: { from, to, limit: 200, cursor: cursor ?? undefined } },
    });
    if (!data) throw new Error(errorMessage(err));
    return data;
  }, [kind, shipmentId, from, to]);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setItems([]);
    fetchPage(null)
      .then((d) => { if (!cancelled) { setItems(d.items); setNext(d.next_cursor ?? null); setError(null); } })
      .catch((e: unknown) => { if (!cancelled) setError(e instanceof Error ? e.message : "Terjadi kesalahan."); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [fetchPage]);

  const loadMore = useCallback(async () => {
    if (!next) return;
    setLoading(true);
    try {
      const d = await fetchPage(next);
      setItems((prev) => [...prev, ...d.items]);
      setNext(d.next_cursor ?? null);
      setError(null);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Terjadi kesalahan.");
    } finally {
      setLoading(false);
    }
  }, [fetchPage, next]);

  return { items, hasMore: next !== null, loading, error, loadMore };
}
