import { useEffect, useState } from "react";
import { demo, useDemo } from "../lib/demo";
import { deg, jam } from "../lib/format";
import { useTour } from "./Tour";

export function DemoLauncher({ open, onOpen }: { open: boolean; onOpen: () => void }) {
  const d = useDemo();
  return (
    <button className={`launch ${open ? "away" : ""}`} data-tour="launch" tabIndex={open ? -1 : 0} onClick={onOpen}>
      <span className={`dot ${d.ready ? "on" : ""}`} />Mode demo{d.ready ? " · aktif" : ""}
    </button>
  );
}

export function DemoDrawer({ open, onClose }: { open: boolean; onClose: () => void }) {
  const d = useDemo();
  const tour = useTour();
  const [, setNow] = useState(0);
  useEffect(() => { if (!open) return; const id = setInterval(() => setNow((n) => n + 1), 30_000); return () => clearInterval(id); }, [open]);
  const dis = d.busy;
  return (
    <aside className={`drawer ${open ? "open" : ""}`} id="drawer" aria-label="Mode demo" aria-hidden={!open} {...(open ? {} : ({ inert: "" } as object))}>
      <div className="dr-h">
        <div className="ttl"><h2>Mode demo</h2><button className="btn sm" onClick={onClose}>Tutup</button></div>
        <p className="muted small">Di sini Anda berperan sebagai alat sensor di dalam truk. Buat kejadian, lalu lihat dashboard bereaksi. Datanya <b>sungguhan</b> dan masuk ke database lewat API yang sama dengan alat asli.</p>
      </div>
      <div className="dr-b">
        <button className="btn solid" data-tour="scenario-btn" onClick={() => tour.start("scenario")}>Ikuti skenario terpandu</button>
        {d.error && <div className="flash bad" role="alert">{d.error}</div>}
        <div style={{ display: "grid", gap: 8 }}>
          <div className="step-h">1 · Siapkan pengiriman contoh</div>
          {d.ready
            ? <p className="small muted">Pengiriman <b>{d.shipmentId}</b> dengan alat <b>{d.deviceId}</b>. Batas aman 2 sampai 8 °C.</p>
            : <p className="small muted">Membuat satu alat dan satu pengiriman Vaksin (diberi tanda demo). Datanya tidak dihapus otomatis; tandai sudah sampai bila sudah selesai.</p>}
          <div><button className="btn sm solid" data-tour="setup" disabled={dis} onClick={() => void demo.setup()}>{d.ready ? "Buat pengiriman contoh baru" : "Siapkan sekarang"}</button></div>
        </div>
        {d.ready && (
          <>
            <div style={{ display: "grid", gap: 8 }}>
              <div className="step-h">2 · Buat kejadian</div>
              <div className="acts">
                <button className="act" data-tour="now-btn" disabled={dis} onClick={() => void demo.now()}><b>Catat suhu sekarang</b><span>Alat mengirim satu catatan baru, diukur beberapa detik lalu.</span><em>＋</em></button>
                <button className="act" data-tour="sig" disabled={dis} onClick={() => void demo.offline()}><b>Tanpa sinyal 40 menit, lalu tersambung</b><span>8 catatan yang tertahan dikirim sekaligus dan muncul sebagai “tertahan”.</span><em>↻</em></button>
                <button className={`act ${d.broken ? "on" : ""}`} data-tour="cool" onClick={() => demo.toggleCooling()}><b>{d.broken ? "Perbaiki pendingin" : "Rusakkan pendingin"}</b><span>{d.broken ? "Suhu akan kembali turun ke batas aman." : "Suhu naik pelan-pelan di setiap catatan."}</span><em>{d.broken ? "✓" : "!"}</em></button>
                <button className="act" onClick={() => demo.door()}><b>Buka pintu sebentar</b><span>Suhu melonjak sekali pada catatan berikutnya.{d.spike ? " Siap terjadi." : ""}</span><em>↗</em></button>
              </div>
            </div>
            <div className="state" data-tour="state">
              <span className={d.broken ? "hot" : ""}>Pendingin: {d.broken ? "rusak" : "normal"}</span>
              <span>Suhu di dalam: {deg(d.temp)}</span><span>Terkirim: {d.sent} catatan</span>
            </div>
          </>
        )}
        <div style={{ display: "grid", gap: 8 }}>
          <div className="step-h">Yang baru terjadi</div>
          <div className="feed" data-tour="feed">
            {d.feed.length === 0 && <p className="small muted">Belum ada kejadian.</p>}
            {d.feed.slice(0, 8).map((f) => (
              <div className={`fi ${f.warn ? "warn" : ""}`} key={f.id}>
                <div><span className="tm">{jam(f.t)}</span>{f.text}</div>
                {f.tech !== undefined && <details><summary>Lihat data teknis</summary><pre>{JSON.stringify(f.tech, null, 1)}</pre></details>}
              </div>))}
          </div>
          {d.ready && <p className="small muted">Hasil Normal atau Anomali muncul setelah worker deteksi memeriksa data (beberapa detik bila worker berjalan). Bila tetap “Sedang diperiksa”, jalankan worker: <code>python -m app.worker</code>.</p>}
        </div>
        {d.ready && (
          <details className="tech">
            <summary>Uji teknis untuk penguji</summary>
            <div className="acts">
              <button className="act" disabled={dis} onClick={() => void demo.resend()}><b>Kirim data yang sama dua kali</b><span>Sistem harus mengenali data dobel dan tidak menyimpannya lagi.</span><em>⧉</em></button>
              <button className="act" disabled={dis} onClick={() => void demo.broken()}><b>Kirim data rusak</b><span>1 data benar dan 2 data rusak dalam satu kiriman.</span><em>✕</em></button>
              <button className="act" disabled={dis} onClick={() => void demo.fake()}><b>Coba alat palsu</b><span>Alat yang tidak terdaftar mencoba mengirim data. Harus ditolak.</span><em>⚠</em></button>
            </div>
          </details>
        )}
      </div>
    </aside>
  );
}
