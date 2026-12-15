import { NextRequest, NextResponse } from "next/server";

const API = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

export async function POST(request: NextRequest) {
  let payload: unknown;
  try {
    payload = await request.json();
  } catch {
    return NextResponse.json({ detail: "Invalid request body" }, { status: 400 });
  }

  try {
    const upstream = await fetch(`${API}/v1/auth/login`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(request.headers.get("origin")
          ? { Origin: request.headers.get("origin") as string }
          : {}),
      },
      body: JSON.stringify(payload),
      cache: "no-store",
    });
    const body = await upstream.text();
    const response = new NextResponse(body, {
      status: upstream.status,
      headers: { "Content-Type": upstream.headers.get("content-type") ?? "application/json" },
    });
    const cookie = upstream.headers.get("set-cookie");
    if (cookie) response.headers.set("set-cookie", cookie);
    return response;
  } catch {
    return NextResponse.json({ detail: "Identity service unavailable" }, { status: 503 });
  }
}
