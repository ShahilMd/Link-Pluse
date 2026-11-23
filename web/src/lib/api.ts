import { headers } from "next/headers";

import { auth } from "./auth";

/**
 * The bridge to the resource API.
 *
 * The browser never talks to the FastAPI service directly. The session
 * cookie stays on this origin, the token is fetched here, and the request
 * to the API carries it as a bearer token.
 */

const API_BASE_URL =
  process.env.API_BASE_URL ?? "http://127.0.0.1:5001";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

export async function getApiToken(): Promise<string | null> {
  try {
    const { token } = await auth.api.getToken({ headers: await headers() });

    return token ?? null;
  } catch {
    return null;
  }
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
): Promise<T> {
  const token = await getApiToken();

  if (!token) {
    throw new ApiError(401, "unauthorized", "Authentication required.");
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
      ...init.headers,
    },
    cache: "no-store",
  });

  const payload = await response.json().catch(() => null);

  if (!response.ok) {
    const detail = payload?.detail ?? payload?.error?.message ?? "The request failed.";
    const code = payload?.error?.code ?? "request_failed";

    throw new ApiError(response.status, code, String(detail));
  }

  return payload as T;
}

export type LinkOut = {
  id: number;
  short_code: string;
  short_url: string;
  original_url: string;
  deep_link_enabled: boolean;
  og_title: string | null;
  og_description: string | null;
  og_image: string | null;
  created_at: string;
};

export type LinkPage = {
  items: LinkOut[];
  next_cursor: string | null;
};
