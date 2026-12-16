import WebApp from "@twa-dev/sdk";

const API_BASE = import.meta.env.VITE_API_BASE || "";

export async function apiFetch<T>(path: string, options: RequestInit = {}): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      "X-Telegram-Init-Data": WebApp.initData || "",
      ...(options.headers || {}),
    },
  });
  if (!res.ok) throw new Error(`API Error ${res.status}`);
  return res.json();
}
