import { useCallback, useEffect, useLayoutEffect, useRef, useState, useSyncExternalStore } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { clamp } from "../lib/chart";
import { demo, demoState } from "../lib/demo";

/** Panduan berlangkah: menyorot satu elemen (atribut data-tour) dan menjelaskannya. */
interface Ctx { navigate: (to: string) => void; openDrawer: () => void; closeDrawer: () => void }
interface Step {
  target?: string; title: string; text?: string; html?: string;
  before?: (c: Ctx) => void | Promise<void>;
  next?: string; skip?: string;
  onNext?: (c: Ctx) => void | Promise<void>;
  adminOnly?: boolean;
}
type Name = "intro" | "scenario";

const KEY = "scc-tour-v3";
const store = { get: () => { try { return window.localStorage.getItem(KEY); } catch { return null; } },
  set: () => { try { window.localStorage.setItem(KEY, "done"); } catch { /* tidak tersedia */ } } };

const legend = `<div class="legendlist">
  <span><span class="chip safe"><i><b>✓</b></i>Aman</span> suhu terakhir dalam batas</span>
  <span><span class="chip alert"><i><b>!</b></i>Perlu dicek</span> suhu terakhir di luar batas</span>
  <span><span class="chip quiet"><i><b>?</b></i>Belum ada kabar</span> alat belum mengirim data baru</span></div>`;

const INTRO: Step[] = [
  { title: "Selamat datang", text: "Aplikasi ini membantu Anda memantau suhu barang dingin selama perjalanan, misalnya vaksin, daging, dan susu. Ikuti panduan singkat ini." },
  { target: '[data-tour="banner"]', before: (c) => c.navigate("/"), title: "Lihat ini dulu", text: "Kotak ini langsung memberi tahu apakah ada pengiriman yang perlu dicek. Kalau hijau, semua aman." },
  { target: '[data-tour="card"]', title: "Satu kartu, satu pengiriman", text: "Angka besar adalah suhu terakhir. Garis di bawahnya menunjukkan posisi suhu itu: area hijau berarti batas aman." },
  { target: '[data-tour="chip"]', title: "Arti status", html: legend },
  { target: '[data-tour="time"]', title: "Dua jam yang berbeda", text: "“Diukur” adalah saat alat mencatat suhu. “Masuk sistem” adalah saat datanya sampai ke sini. Saat truk tanpa sinyal, alat tetap mencatat dan mengirimnya belakangan." },
  { target: '[data-tour="card"]', title: "Klik untuk detail", text: "Klik kartu mana pun untuk melihat grafik suhu dan kejadian selama perjalanan." },
  { target: '[data-tour="launch"]', adminOnly: true, title: "Mode demo", text: "Khusus Admin: Anda bisa berpura-pura menjadi alat sensor, memutus sinyal, merusak pendingin, dan melihat apa yang terjadi. Datanya sungguhan." },
  { adminOnly: true, title: "Siap mencoba?", text: "Kami siapkan skenario terpandu: truk vaksin kehilangan sinyal lalu pendinginnya rusak. Sekitar satu menit.", next: "Coba skenario", skip: "Nanti saja", onNext: () => api.swap("scenario") },
  { title: "Selesai", text: "Anda bisa membuka panduan ini lagi kapan saja lewat tombol Panduan di kanan atas." },
];

const wait = (ms: number) => new Promise((r) => setTimeout(r, ms));
const SCENARIO: Step[] = [
  { before: (c) => { c.navigate("/"); c.openDrawer(); }, target: '[data-tour="setup"]', title: "Siapkan pengiriman contoh", text: "Kita buat satu alat sensor dan satu pengiriman Vaksin dengan batas aman 2 sampai 8 °C. Ini membuat data sungguhan.", next: "Siapkan sekarang",
    onNext: async () => { if (!demoState().ready) await demo.setup(); } },
  { target: '[data-tour="now-btn"]', title: "Mulai dari suhu aman", text: "Alat mengirim satu catatan. Suhunya sekitar 5 °C, di dalam batas.", next: "Catat suhu sekarang", onNext: () => demo.now() },
  { target: '[data-tour="cool"]', title: "Pendingin rusak", text: "Suhu akan naik pelan-pelan di setiap catatan berikutnya.", next: "Rusakkan pendingin", onNext: () => { if (!demoState().broken) demo.toggleCooling(); } },
  { target: '[data-tour="sig"]', title: "Truk masuk daerah tanpa sinyal", text: "Selama 40 menit alat tetap mencatat tetapi tidak bisa mengirim. Saat sinyal kembali, 8 catatan dikirim sekaligus.", next: "Kirim yang tertahan", onNext: () => demo.offline() },
  { target: '[data-tour="feed"]', title: "Semua data masuk sekaligus", text: "Sistem menyimpan semuanya dan menjawab per catatan: tersimpan, dobel, atau rusak. Pemeriksaan otomatis berjalan setelahnya." },
  { before: async (c) => { c.closeDrawer(); await wait(250); c.navigate("/"); },
    target: '[data-tour-id="demo-card"]', title: "Dashboard bereaksi", text: "Kartu Vaksin menampilkan suhu terakhir dan jam diukur serta jam masuk sistem yang berbeda. Bila hasilnya belum muncul, worker deteksi belum memeriksanya." },
  { before: async (c) => { const id = demoState().shipmentId; if (id) c.navigate(`/shipments/${id}`); await wait(400); },
    target: '[data-tour="chart"]', title: "Masalah terlihat di waktu yang benar", text: "Segitiga merah muncul di jam suhu diukur, bukan jam data masuk. Titik berongga adalah catatan yang sempat tertahan." },
  { target: '[data-tour="events"]', title: "Kejadian dalam kalimat", text: "Bagian ini merangkum masalahnya dengan bahasa sederhana, termasuk berapa lama data sempat tertahan." },
  { title: "Selesai", text: "Pengiriman contoh tetap ada. Tandai sudah sampai di halaman detail bila tidak dipakai lagi. Silakan coba sendiri lewat Mode demo.", next: "Selesai" },
];
const STEPS: Record<Name, Step[]> = { intro: INTRO, scenario: SCENARIO };

// --- penyimpanan status panduan (di luar React agar bisa dipanggil dari langkah) ---
let active: { name: Name; i: number } | null = null;
const subs = new Set<() => void>();
const set = (v: typeof active) => { active = v; subs.forEach((f) => f()); };
const useActive = () => useSyncExternalStore((f) => { subs.add(f); return () => { subs.delete(f); }; }, () => active);
const api = {
  start: (n: Name) => set({ name: n, i: 0 }),
  swap: (n: Name) => { if (active?.name === "intro") store.set(); set({ name: n, i: 0 }); },
  end: () => { if (active?.name === "intro") store.set(); set(null); },
};
export const useTour = () => ({ start: api.start, end: api.end });

export function TourHost({ openDrawer, closeDrawer }: { openDrawer: () => void; closeDrawer: () => void }) {
  const live = useActive();
  // Saat panduan ditutup, isi terakhir ditahan (sinkron, tanpa terlepas dulu) supaya bisa memudar keluar.
  const held = useRef<typeof live>(null);
  const [, bump] = useState(0);
  if (live) held.current = live;
  useEffect(() => {
    if (live || !held.current) return;
    const t = setTimeout(() => { held.current = null; bump((n) => n + 1); }, 340);
    return () => clearTimeout(t);
  }, [live]);
  const cur = live ?? held.current;
  // `on` = fade masuk/keluar; `glide` = sorotan dan kartu meluncur antarlangkah (tidak pada kemunculan pertama).
  const [on, setOn] = useState(false);
  const [glide, setGlide] = useState(false);
  useEffect(() => {
    if (!live) { setOn(false); setGlide(false); return; }
    const r = requestAnimationFrame(() => requestAnimationFrame(() => setOn(true)));
    const g = setTimeout(() => setGlide(true), 500);
    return () => { cancelAnimationFrame(r); clearTimeout(g); };
  }, [!!live]);   // eslint-disable-line react-hooks/exhaustive-deps
  const { hasRole } = useAuth();
  const navigate = useNavigate();
  const admin = hasRole("ADMINISTRATOR");
  const ctx: Ctx = { navigate, openDrawer, closeDrawer };
  const ctxRef = useRef(ctx); ctxRef.current = ctx;

  // Pertama kali masuk: tampilkan panduan pengantar sekali (selesai atau dilewati = tidak muncul lagi).
  useEffect(() => { if (store.get() !== "done") { const id = setTimeout(() => api.start("intro"), 400); return () => clearTimeout(id); } }, []);

  const steps = cur ? STEPS[cur.name].filter((s) => admin || !s.adminOnly) : [];
  const step = cur ? steps[cur.i] : undefined;
  const [rect, setRect] = useState<DOMRect | null>(null);
  const [cw, setCw] = useState({ w: 360, h: 220 });
  const card = useRef<HTMLDivElement>(null);
  const token = useRef(0);
  const dir = useRef(1);                          // arah langkah terakhir: 1 maju, -1 mundur (menentukan arah geser isi)

  const place = useCallback(() => {
    if (!step?.target) { setRect(null); return; }
    const el = document.querySelector(step.target);
    setRect(el ? el.getBoundingClientRect() : null);
  }, [step]);

  // Jalankan `before`, tunggu elemen sasaran muncul, gulir ke sana, lalu tempatkan sorotan.
  useEffect(() => {
    if (!step) return;
    const my = ++token.current;
    let stop = false;
    (async () => {
      // Langkah yang sudah ditinggalkan tidak boleh lagi memindahkan halaman (klik cepat pada "Lanjut").
      const c = ctxRef.current;
      await step.before?.({ navigate: (to) => { if (!stop) c.navigate(to); }, openDrawer: () => { if (!stop) c.openDrawer(); }, closeDrawer: () => { if (!stop) c.closeDrawer(); } });
      for (let n = 0; n < 25 && !stop; n++) {
        const el = step.target ? document.querySelector(step.target) : null;
        if (!step.target || el) {
          if (el) { const r = el.getBoundingClientRect(); if (r.top < 84 || r.bottom > innerHeight - 24) el.scrollIntoView({ block: "center", behavior: "auto" }); }
          break;
        }
        await wait(80);
      }
      if (!stop && my === token.current) { place(); await wait(120); if (!stop) place(); }
    })();
    return () => { stop = true; };
  }, [step, place]);

  useLayoutEffect(() => { if (card.current) setCw({ w: card.current.offsetWidth, h: card.current.offsetHeight }); }, [step, rect]);
  useEffect(() => {
    if (!live) return;
    const f = () => place();
    addEventListener("resize", f); addEventListener("scroll", f, { passive: true, capture: true });
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") api.end(); };
    addEventListener("keydown", key);
    return () => { removeEventListener("resize", f); removeEventListener("scroll", f, true); removeEventListener("keydown", key); };
  }, [live, place]);

  if (!cur || !step) return null;
  const last = cur.i === steps.length - 1;
  const W = innerWidth, H = innerHeight, p = 8;
  let pos = { left: Math.max(16, (W - cw.w) / 2), top: Math.max(16, (H - cw.h) / 2) };
  if (rect) {
    if (W < 640) pos = { left: 12, top: rect.top + rect.height / 2 < H / 2 ? Math.max(12, H - cw.h - 12) : 12 };
    else {
      let top = rect.bottom + p + 14;
      if (top + cw.h > H - 12) { top = rect.top - p - 14 - cw.h; if (top < 12) top = Math.max(12, H - cw.h - 16); }
      let left = rect.left + rect.width / 2 - cw.w / 2;
      if (rect.left > W * 0.55 && rect.width < W * 0.5) { left = rect.left - cw.w - 20; if (left >= 12) top = clamp(rect.top + rect.height / 2 - cw.h / 2, 12, H - cw.h - 12); }
      pos = { left: clamp(left, 12, W - cw.w - 12), top };
    }
  }

  async function next() {
    if (!cur) return;
    const before = active;
    if (step?.onNext) await step.onNext(ctxRef.current);
    if (active !== before) return;                // langkah itu sendiri berpindah panduan (swap)
    dir.current = 1;
    if (cur.i < steps.length - 1) set({ name: cur.name, i: cur.i + 1 }); else api.end();
  }

  return (
    <div className={`tour${on ? " on" : ""}${glide ? " glide" : ""}`} role="presentation">
      <div className="block" />
      <div className={`hole ${rect ? "" : "blank"}`} style={rect
        ? { transform: `translate(${rect.left - p}px,${rect.top - p}px)`, width: rect.width + p * 2, height: rect.height + p * 2 }
        : { transform: `translate(${W / 2}px,${H / 2}px)`, width: 0, height: 0 }} />
      <div className="tcard" ref={card} role="dialog" aria-modal="true" aria-labelledby="tc-h" style={{ transform: `translate(${pos.left}px,${pos.top}px)` }}>
        <div className={`tc-body ${dir.current < 0 ? "back" : "fwd"}`} key={`${cur.name}-${cur.i}`}>
          <div className="n">Langkah {cur.i + 1} dari {steps.length}</div>
          <h3 id="tc-h">{step.title}</h3>
          {step.text && <p>{step.text}</p>}
          {step.html && <div dangerouslySetInnerHTML={{ __html: step.html }} />}
          <div className="row">
            <div className="prog"><i style={{ width: `${((cur.i + 1) / steps.length) * 100}%` }} /></div>
            <div style={{ display: "flex", gap: 8 }}>
              {cur.i > 0 && !step.onNext && !steps[cur.i - 1].onNext && <button className="btn sm" onClick={() => { dir.current = -1; set({ name: cur.name, i: cur.i - 1 }); }}>Kembali</button>}
              <button className="btn sm solid" autoFocus onClick={() => void next()}>{step.next ?? (last ? "Selesai" : "Lanjut")}</button>
            </div>
          </div>
          <button className="textbtn small" onClick={api.end} style={{ justifySelf: "start", color: "var(--muted)", fontWeight: 500 }}>{step.skip ?? "Lewati panduan"}</button>
        </div>
      </div>
    </div>
  );
}
