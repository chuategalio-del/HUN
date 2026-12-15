import { NextRequest, NextResponse } from "next/server";

const API = process.env.API_INTERNAL_URL ?? "http://localhost:8000";

export async function POST(request: NextRequest) {
  try {
    const upstream = await fetch(`${API}/v1/auth/logout`, {
      method: "POST",
      headers: {
        ...(request.headers.get("cookie") ? { Cookie: request.headers.get("cookie") as string } : {}),
        ...(request.headers.get("origin") ? { Origin: request.headers.get("origin") as string } : {}),
      },
      cache: "no-store",
    });
    const response = new NextResponse(null, { status: upstream.status });
    const cookie = upstream.headers.get("set-cookie");
    if (cookie) response.headers.set("set-cookie", cookie);
    return response;
  } catch {
    return NextResponse.json({ detail: "Identity service unavailable" }, { status: 503 });
  }
}
