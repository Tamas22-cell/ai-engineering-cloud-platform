import { NextResponse } from 'next/server';
import { fetchProductionSmokeEvidence } from '../../productionSmokeEvidence.mjs';

export async function GET() {
  try {
    return NextResponse.json(await fetchProductionSmokeEvidence(url => fetch(url, {
      headers: { Accept: 'application/vnd.github+json' },
      next: { revalidate: 60 },
      signal: AbortSignal.timeout(6000),
    })), { headers: { 'Cache-Control': 'no-store' } });
  } catch {
    return NextResponse.json({ error: 'Production smoke evidence unavailable' }, {
      status: 503, headers: { 'Cache-Control': 'no-store' },
    });
  }
}
