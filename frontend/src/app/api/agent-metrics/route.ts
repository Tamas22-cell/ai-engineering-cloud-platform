import { NextResponse } from "next/server";
import { proxyAgentMetrics } from "../../agentMetricsProxy.mjs";

export const runtime = "nodejs";
export const dynamic = "force-dynamic";

export async function GET(request: Request) {
  const result = await proxyAgentMetrics(
    request.headers.get("Authorization"),
    process.env.MONITORING_BACKEND_URL || process.env.BACKEND_URL || "https://ai-engineering-api.onrender.com",
    fetch,
  );
  return NextResponse.json(result.body, { status: result.status, headers: { "Cache-Control": "no-store" } });
}
