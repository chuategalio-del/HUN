import { NextRequest, NextResponse } from "next/server";

const API = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

export async function GET(request: NextRequest) {
  const cookie = request.headers.get("cookie");
  if (!cookie) return NextResponse.json({ authenticated: false }, { status: 401 });

  try {
    const upstream = await fetch(`${API}/v1/auth/me`, {
      headers: { Cookie: cookie },
      cache: "no-store",
    });
    const body = await upstream.text();
    return new NextResponse(body, {
      status: upstream.status,
      headers: { "Content-Type": upstream.headers.get("content-type") ?? "application/json" },
    });
  } catch {
    return NextResponse.json({ detail: "Identity service unavailable" }, { status: 503 });
  }
}
