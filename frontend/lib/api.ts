export const API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export const BACKEND_ORIGIN = API_BASE.replace(/\/api\/v1\/?$/, "");

export function resolveBackendUrl(url: string | null | undefined): string {
  if (!url) return "";
  if (url.startsWith("http://") || url.startsWith("https://")) return url;
  return `${BACKEND_ORIGIN}${url}`;
}

export function getAccessToken(): string | null {
  if (typeof window === "undefined") return null;
  return localStorage.getItem("mda_access_token");
}

export function setAuthSession(token: string, user: unknown) {
  if (typeof window === "undefined") return;
  localStorage.setItem("mda_access_token", token);
  localStorage.setItem("mda_user", JSON.stringify(user));
}

export function clearAuthSession() {
  if (typeof window === "undefined") return;
  localStorage.removeItem("mda_access_token");
  localStorage.removeItem("mda_user");
}

export function getStoredUser(): {
  id: number;
  email: string;
  full_name: string;
  roles: string[];
} | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem("mda_user");
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit = {}
): Promise<T> {
  const token = getAccessToken();
  const headers = new Headers(options.headers || {});
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
    credentials: "include",
  });

  if (!res.ok) {
    let msg = `Lỗi ${res.status}`;
    try {
      const errJson = await res.json();
      msg = errJson.detail || errJson.message || msg;
    } catch {}
    throw new Error(msg);
  }
  return res.json();
}
