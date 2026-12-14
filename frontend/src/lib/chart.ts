export const clamp = (v: number, a: number, b: number): number => Math.max(a, Math.min(b, v));

/** Langkah sumbu yang rapi (1, 2, 5, 10 x 10^n) agar sekitar `n` garis. */
export function niceStep(range: number, n: number): number {
  const raw = range / n;
  const p = Math.pow(10, Math.floor(Math.log10(raw)));
  const f = raw / p;
  return (f < 1.5 ? 1 : f < 3 ? 2 : f < 7 ? 5 : 10) * p;
}
