import { NextResponse } from "next/server";

import { getApiToken } from "@/lib/api";

const API_BASE_URL = process.env.API_BASE_URL ?? "http://127.0.0.1:5001";

/**
 * The browser facing route for links.
 *
 * It forwards the call to the resource API with a bearer token, so the
 * session cookie never leaves this origin.
 */
async function forward(request: Request): Promise<NextResponse> {
  const token = await getApiToken();

  if (!token) {
    return NextResponse.json(
      { error: { code: "unauthorized", message: "Authentication required." } },
      { status: 401 },
    );
  }

  const body =
    request.method === "GET" ? undefined : await request.text();

  const response = await fetch(`${API_BASE_URL}/api/v1/links`, {
    method: request.method,
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body,
    cache: "no-store",
  });

  const payload = await response.json().catch(() => null);

  return NextResponse.json(payload, { status: response.status });
}

export async function GET(request: Request) {
  return forward(request);
}

export async function POST(request: Request) {
  return forward(request);
}
