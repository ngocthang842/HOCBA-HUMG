export const STATIC_API_BASE =
  process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

const DEFAULT_HF_BACKEND =
  process.env.NEXT_PUBLIC_CLOUD_BACKEND_ORIGIN ||
  "https://thangwinai66-humg-ocr-backend.hf.space";

function isVercelBrowserHost(): boolean {
  if (typeof window === "undefined") return false;
  return window.location.hostname.endsWith(".vercel.app");
}

function isRemoteBrowserHost(): boolean {
  if (typeof window === "undefined") return false;
  const h = window.location.hostname;
  return h !== "localhost" && h !== "127.0.0.1";
}

export function getApiBase(): string {
  // Khi truy cập qua Vercel / Cloudflare Tunnel / LAN IP -> đi qua Next.js rewrite cùng domain (/api/v1)
  // giúp triệt tiêu 100% lỗi CORS preflight và lỗi vẽ Canvas cắt ảnh mini-crop!
  if (isRemoteBrowserHost()) {
    return "/api/v1";
  }
  return STATIC_API_BASE;
}

export const API_BASE = STATIC_API_BASE;

export const BACKEND_ORIGIN = STATIC_API_BASE.replace(/\/api\/v1\/?$/, "");

export function resolveBackendUrl(url: string | null | undefined): string {
  if (!url) return "";
  if (isRemoteBrowserHost()) {
    if (url.startsWith("http://localhost:8000") || url.startsWith("http://127.0.0.1:8000")) {
      return url.replace(/^http:\/\/(localhost|127\.0\.0\.1):8000/, "");
    }
    if (url.startsWith("/")) return url;
  }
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

  const isLargeUploadOnVercel =
    isVercelBrowserHost() && options.body instanceof FormData;
  const base = isLargeUploadOnVercel
    ? `${DEFAULT_HF_BACKEND.replace(/\/+$/, "")}/api/v1`
    : getApiBase();
  const res = await fetch(`${base}${path}`, {
    ...options,
    headers,
    credentials: isLargeUploadOnVercel ? "omit" : "same-origin",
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
