import { errorMessage } from "../api/client";

/** Ubah hasil openapi-fetch ({data, error}) menjadi data atau lempar Error berpesan Indonesia. */
export function unwrap<T>(result: { data?: T; error?: unknown }): T {
  if (result.data === undefined) throw new Error(errorMessage(result.error));
  return result.data;
}
