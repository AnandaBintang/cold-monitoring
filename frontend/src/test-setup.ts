import "@testing-library/jest-dom/vitest";

// Node baru mendefinisikan `localStorage` global yang tidak berfungsi tanpa bendera khusus dan menutupi milik jsdom.
if (typeof window.localStorage === "undefined" || typeof window.localStorage.setItem !== "function") {
  const mem = new Map<string, string>();
  Object.defineProperty(window, "localStorage", { configurable: true, value: {
    getItem: (k: string) => mem.get(k) ?? null, setItem: (k: string, v: string) => void mem.set(k, String(v)),
    removeItem: (k: string) => void mem.delete(k), clear: () => mem.clear(),
  } });
}
