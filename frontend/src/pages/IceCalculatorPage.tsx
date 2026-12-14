import { useState, type FormEvent } from "react";
import { api, errorMessage, type Schemas } from "../api/client";
import { ErrorBox, Field, Panel } from "../components/ui";

const TYPES = ["Tuna", "Cumi", "Tongkol", "Layang", "Udang"];
interface Row { jenis: string; berat: string }

const nf = new Intl.NumberFormat("id-ID", { maximumFractionDigits: 2 });

export function IceCalculatorPage() {
  const [rows, setRows] = useState<Row[]>([{ jenis: "Tuna", berat: "" }]);
  const [initial, setInitial] = useState("");
  const [hours, setHours] = useState("");
  const [outside, setOutside] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Schemas["IceResponse"] | null>(null);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setResult(null);
    const { data, error: err } = await api.POST("/api/v1/ice-calculations", { body: {
      produk: rows.map((r) => ({ jenis: r.jenis, berat_kg: Number(r.berat) })),
      suhu_awal_c: Number(initial), durasi_jam: Number(hours), suhu_luar_c: Number(outside) } });
    if (data) setResult(data); else setError(errorMessage(err));
  }

  const setRow = (i: number, patch: Partial<Row>) => setRows(rows.map((r, k) => (k === i ? { ...r, ...patch } : r)));

  return (
    <>
      <div>
        <h1>Kalkulator Kebutuhan Es</h1>
        <p className="muted" style={{ marginTop: 8 }}>Perkiraan sebelum pengiriman, bukan ukuran kondisi selama perjalanan. Hasil tidak disimpan.</p>
      </div>
      <Panel title="Masukan">
        <form className="form" onSubmit={submit}>
          <div className="rows">
            {rows.map((r, i) => (
              <div className="f2" key={i} style={{ alignItems: "end" }}>
                <Field label={i === 0 ? "Jenis produk" : undefined}>
                  <select aria-label={`Jenis produk ${i + 1}`} value={r.jenis} onChange={(e) => setRow(i, { jenis: e.target.value })}>
                    {TYPES.map((t) => <option key={t}>{t}</option>)}
                  </select>
                </Field>
                <Field label={i === 0 ? "Berat (kg)" : undefined}>
                  <input aria-label={`Berat produk ${i + 1} (kg)`} type="number" step="any" value={r.berat} onChange={(e) => setRow(i, { berat: e.target.value })} required />
                </Field>
                {rows.length > 1 && <button type="button" className="btn btn-quiet" onClick={() => setRows(rows.filter((_, k) => k !== i))}>Hapus</button>}
              </div>
            ))}
            <div><button type="button" className="btn btn-quiet" onClick={() => setRows([...rows, { jenis: "Tuna", berat: "" }])}>Tambah produk</button></div>
          </div>
          <Field label="Suhu awal produk (°C)" htmlFor="ic-init" hint="Satu nilai untuk semua produk"><input id="ic-init" type="number" step="any" value={initial} onChange={(e) => setInitial(e.target.value)} required /></Field>
          <Field label="Durasi perjalanan (jam)" htmlFor="ic-hours"><input id="ic-hours" type="number" step="any" value={hours} onChange={(e) => setHours(e.target.value)} required /></Field>
          <Field label="Suhu luar (°C)" htmlFor="ic-out"><input id="ic-out" type="number" step="any" value={outside} onChange={(e) => setOutside(e.target.value)} required /></Field>
          <ErrorBox message={error} />
          <button className="btn solid">Hitung</button>
        </form>
      </Panel>
      {result && <Result r={result} />}
    </>
  );
}

function Result({ r }: { r: Schemas["IceResponse"] }) {
  const cls = r.status === "AMAN" ? "ok" : "bad";
  const text = r.status === "AMAN" ? "AMAN" : r.status === "OVERLOAD" ? "OVERLOAD: melebihi kapasitas wadah" : "MENDEKATI BATAS";
  return (
    <Panel title="Hasil">
      <div className={`flash ${cls}`} role="status"><strong>Status: {text}</strong> (isi wadah {nf.format(r.isi_pct)}%)</div>
      <dl className="info">
        <div><dt>Kebutuhan es</dt><dd><strong>{nf.format(r.es_kg)} kg</strong></dd></div>
        <div><dt>Untuk mendinginkan produk</dt><dd>{nf.format(r.es_produk_kg)} kg</dd></div>
        <div><dt>Untuk panas dari luar</dt><dd>{nf.format(r.es_luar_kg)} kg</dd></div>
        <div><dt>Berat produk</dt><dd>{nf.format(r.berat_produk_kg)} kg</dd></div>
        <div><dt>Rasio produk : es</dt><dd>{r.rasio_produk_es == null ? "-" : `${nf.format(r.rasio_produk_es)} : 1`}</dd></div>
        <div><dt>Volume produk</dt><dd>{nf.format(r.volume_produk_l)} L</dd></div>
        <div><dt>Volume es</dt><dd>{nf.format(r.volume_es_l)} L</dd></div>
        <div><dt>Volume total / kapasitas</dt><dd>{nf.format(r.volume_total_l)} L dari {nf.format(r.kapasitas_wadah_l)} L</dd></div>
        <div><dt>Laju lebur es</dt><dd>{nf.format(r.laju_lebur_kg_per_jam)} kg/jam</dd></div>
      </dl>
    </Panel>
  );
}
