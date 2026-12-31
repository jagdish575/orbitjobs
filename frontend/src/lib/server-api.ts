import "server-only";
import { cookies } from "next/headers";
import type { Me } from "./types";

const backend = process.env.BACKEND_INTERNAL_URL ?? "http://localhost:8000";

export class ServerApiError extends Error {
  constructor(public status: number) {
    super(`backend responded ${status}`);
  }
}

/** Server-side call to FastAPI over the internal network, forwarding the user's cookies. */
export async function serverApi<T>(path: string): Promise<T> {
  const jar = await cookies();
  const response = await fetch(`${backend}/api${path}`, {
    headers: { cookie: jar.toString(), accept: "application/json" },
    cache: "no-store",
  });
  if (!response.ok) throw new ServerApiError(response.status);
  return (await response.json()) as T;
}

/** Like serverApi, but a 404 becomes null. */
export async function serverApiOrNull<T>(path: string): Promise<T | null> {
  try {
    return await serverApi<T>(path);
  } catch (error) {
    if (error instanceof ServerApiError && error.status === 404) return null;
    throw error;
  }
}

/** Like serverApi, but an error status (401, 403, 404...) is returned instead of thrown. */
export async function serverApiOrStatus<T>(path: string): Promise<T | number> {
  try {
    return await serverApi<T>(path);
  } catch (error) {
    if (error instanceof ServerApiError && error.status < 500) return error.status;
    throw error;
  }
}

export async function getMe(): Promise<Me | null> {
  const jar = await cookies();
  if (!jar.get("jo_session")) return null;
  try {
    return await serverApi<Me>("/me");
  } catch (error) {
    // Signed-out (401) or backend unreachable: render the page as a visitor.
    if (error instanceof ServerApiError && error.status !== 401) console.error("getMe failed", error.status);
    if (!(error instanceof ServerApiError)) console.error("getMe: backend unreachable");
    return null;
  }
}

export function query(params: Record<string, string | number | undefined | null>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") search.set(key, String(value));
  }
  const s = search.toString();
  return s ? `?${s}` : "";
}
