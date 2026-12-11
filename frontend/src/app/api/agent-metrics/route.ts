import { NextResponse } from "next/server";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET() {
  const key = process.env.MONITORING_API_KEY;
  const backend = process.env.MONITORING_BACKEND_URL;

  if (!key || !backend) {
    return NextResponse.json(
      { error: "Monitoring backend not configured" },
      { status: 503 }
    );
  }

  try {
    const response = await fetch(
      `${backend.replace(/\/$/, "")}/agent/metrics`,
      {
        headers: { "X-Monitoring-Key": key },
        cache: "no-store",
        signal: AbortSignal.timeout(10000),
      }
    );

    if (!response.ok) {
      return NextResponse.json(
        { error: "Monitoring backend unavailable" },
        { status: 502 }
      );
    }

    return NextResponse.json(await response.json(), {
      headers: { "Cache-Control": "no-store" },
    });
  } catch {
    return NextResponse.json(
      { error: "Monitoring request failed" },
      { status: 502 }
    );
  }
}
