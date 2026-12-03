import { NextResponse } from 'next/server';
import { KNOWLEDGE } from '@/lib/chat';
export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';

export async function GET() {
  const pythonUrl = process.env.PYTHON_API_URL?.trim();
  if (pythonUrl) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 2500);
    try {
      const endpoint = new URL('/health', pythonUrl);
      if (endpoint.protocol !== 'http:' && endpoint.protocol !== 'https:') throw new Error('invalid protocol');
      const upstream = await fetch(endpoint, { cache: 'no-store', signal: controller.signal });
      if (upstream.ok) {
        const python = await upstream.json() as { mode?: string; documents?: number; intents?: number; engine?: string };
        return NextResponse.json({
          ok: true,
          mode: python.mode === 'ai-rag' ? 'ai-rag' : 'knowledge-only',
          engine: 'python',
          documents: python.documents ?? KNOWLEDGE.length,
          intents: python.intents ?? 10,
        }, { headers: { 'Cache-Control': 'no-store' } });
      }
    } catch {
      // Python is optional: fall back to the original Next.js knowledge engine.
    } finally { clearTimeout(timeout); }
  }
  return NextResponse.json({
    ok: true,
    mode: process.env.OPENAI_API_KEY ? 'ai-rag' : 'knowledge-only',
    engine: 'typescript-fallback',
    documents: KNOWLEDGE.length,
    intents: 10,
  }, { headers: { 'Cache-Control': 'no-store' } });
}
