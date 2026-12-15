"use client";

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public fields: Record<string, string> = {},
  ) {
    super(message);
  }
}

const CSRF_COOKIE = "jo_csrf";

function readCookie(name: string): string | null {
  const match = document.cookie.split("; ").find((c) => c.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.split("=")[1]) : null;
}

async function csrfToken(): Promise<string> {
  const existing = readCookie(CSRF_COOKIE);
  if (existing) return existing;
  const response = await fetch("/api/auth/csrf", { credentials: "include" });
  return (await response.json()).csrf_token as string;
}

type Detail = { code?: string; message?: string } | { loc: (string | number)[]; msg: string }[] | string;

function toError(status: number, detail: Detail | undefined): ApiError {
  if (Array.isArray(detail)) {
    const fields: Record<string, string> = {};
    for (const item of detail) {
      const field = item.loc.filter((p) => p !== "body").join(".");
      fields[field] = item.msg.replace(/^Value error, /, "");
    }
    return new ApiError(status, "validation", Object.values(fields)[0] ?? "Invalid input.", fields);
  }
  if (detail && typeof detail === "object") {
    return new ApiError(status, detail.code ?? "error", detail.message ?? "Request failed.");
  }
  return new ApiError(status, status === 429 ? "rate_limited" : "error", typeof detail === "string" ? detail : "Request failed.");
}

export async function apiFetch<T>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, ...rest } = init;
  const method = (rest.method ?? (json !== undefined ? "POST" : "GET")).toUpperCase();
  const headers = new Headers(rest.headers);
  if (json !== undefined) headers.set("Content-Type", "application/json");
  if (!["GET", "HEAD"].includes(method)) headers.set("X-CSRF-Token", await csrfToken());

  let response: Response;
  try {
    response = await fetch(`/api${path}`, {
      ...rest,
      method,
      headers,
      credentials: "include",
      body: json !== undefined ? JSON.stringify(json) : rest.body,
    });
  } catch {
    throw new ApiError(0, "network", "network");
  }
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => ({}));
  if (!response.ok) throw toError(response.status, body.detail);
  return body as T;
}
