import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { useEffect, useRef } from "react";

export interface TrackPoint { lat: number; lon: number; label: string; anomaly: boolean }

/** Jalur GPS. Hanya titik dengan koordinat lengkap dan valid dari API yang digambar (FR-37). */
export function TrackMap({ points }: { points: TrackPoint[] }) {
  const el = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!el.current || points.length === 0) return;
    const map = L.map(el.current);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 18,
      attribution: "&copy; OpenStreetMap contributors",
    }).addTo(map);
    const latlngs = points.map((p) => [p.lat, p.lon] as [number, number]);
    L.polyline(latlngs, { weight: 3 }).addTo(map);
    points.forEach((p) =>
      L.circleMarker([p.lat, p.lon], { radius: p.anomaly ? 7 : 4, color: p.anomaly ? "#a3191f" : "#0b5cad" })
        .bindTooltip(p.label)
        .addTo(map));
    map.fitBounds(L.latLngBounds(latlngs), { padding: [20, 20], maxZoom: 15 });
    return () => { map.remove(); };
  }, [points]);

  if (points.length === 0) return <p className="muted">Belum ada data lokasi dari perangkat untuk rentang ini.</p>;
  return <div ref={el} className="map" role="img" aria-label="Peta jalur pengiriman" />;
}
