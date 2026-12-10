import { NextResponse } from 'next/server';
import { backendHeaders, backendUrl, type BackendHealth } from '@/lib/backend';
export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

export async function GET() {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 4000);
  try {
    const upstream = await fetch(backendUrl('health'), { headers: backendHeaders(), cache: 'no-store', signal: controller.signal });
    if (!upstream.ok) throw new Error(`backend HTTP ${upstream.status}`);
    const data = await upstream.json() as Partial<BackendHealth>;
    const num = (v: unknown) => (typeof v === 'number' && Number.isFinite(v) ? v : undefined);
    const body: BackendHealth = {
      ok: true,
      mode: data.mode === 'ai-rag' ? 'ai-rag' : 'knowledge-only',
      engine: typeof data.engine === 'string' ? data.engine : 'python',
      model: typeof data.model === 'string' ? data.model : null,
      provider: typeof data.provider === 'string' && /^[a-z]{2,20}$/.test(data.provider) ? data.provider : null,
      semanticSearch: data.semanticSearch === true,
      articles: num(data.articles), officeCards: num(data.officeCards), manualSections: num(data.manualSections),
      documents: num(data.documents), intents: num(data.intents),
    };
    return NextResponse.json(body, { headers: { 'Cache-Control': 'no-store' } });
  } catch {
    return NextResponse.json({ ok: false, mode: 'unavailable', engine: 'python' } satisfies BackendHealth,
      { status: 503, headers: { 'Cache-Control': 'no-store' } });
  } finally {
    clearTimeout(timeout);
  }
}
