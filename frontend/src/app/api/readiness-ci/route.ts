import { NextResponse } from 'next/server';
import { fetchReadinessCi } from '../../readinessCi.mjs';

export async function GET() {
  try {
    const evidence = await fetchReadinessCi((url) => fetch(url, {
      headers: { Accept: 'application/vnd.github+json' },
      next: { revalidate: 60 },
      signal: AbortSignal.timeout(6000),
    }));
    return NextResponse.json(evidence);
  } catch {
    return NextResponse.json({ error: 'GitHub CI evidence is unavailable' }, { status: 503 });
  }
}
