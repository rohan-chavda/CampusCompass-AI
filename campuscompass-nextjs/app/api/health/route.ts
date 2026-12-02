import { NextResponse } from 'next/server';
import { KNOWLEDGE } from '@/lib/chat';
export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';
export async function GET() {
  return NextResponse.json({
    ok: true,
    mode: process.env.OPENAI_API_KEY ? 'ai-rag' : 'knowledge-only',
    documents: KNOWLEDGE.length,
    intents: 8,
    checked: '2026-12-02',
  }, { headers: { 'Cache-Control': 'no-store' } });
}
