import { API_URL } from "./config";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

function messageFrom(body: unknown, fallback: string): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail.map((d: { msg?: string }) => d.msg ?? "Invalid value").join("; ");
    }
  }
  return fallback;
}

/** Call the RentPilot backend. Authenticated requests use its HttpOnly session cookie. */
export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");

  const response = await fetch(`${API_URL}/api/v1${path}`, { ...init, headers, credentials: "include" });
  if (!response.ok) {
    let body: unknown = null;
    try {
      body = await response.json();
    } catch {
      body = null;
    }
    if (response.status === 401 && !path.startsWith("/auth/")) {
      window.dispatchEvent(new Event("rentpilot:unauthorized"));
    }
    throw new ApiError(response.status, messageFrom(body, response.statusText || "Request failed"));
  }
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

/** Download an authenticated file (such as a CSV export) through the browser. */
export async function downloadFile(path: string, filename: string): Promise<void> {
  const response = await fetch(`${API_URL}/api/v1${path}`, {
    credentials: "include",
  });
  if (!response.ok) throw new ApiError(response.status, "Download failed");
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  link.click();
  URL.revokeObjectURL(url);
}
