import { NextRequest, NextResponse } from 'next/server';
import { backendUrl, parseReply } from '@/lib/backend';
export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';
const MAX_REQUEST_BYTES = 25000;
const BACKEND_TIMEOUT_MS = 40000;

// Classroom/demo per-process guard only; serverless instances do not share state.
// Use a shared store (for example Upstash) and an OpenAI spend cap before public use.
const attempts = new Map<string, { count: number; resetAt: number }>();
function rateLimited(ip: string) {
  const now = Date.now();
  const record = attempts.get(ip);
  if (!record || record.resetAt < now) {
    attempts.set(ip, { count: 1, resetAt: now + 600_000 });
    if (attempts.size > 5000) attempts.clear();
    return false;
  }
  record.count += 1;
  return record.count > 45;
}
function error(message: string, status: number) {
  return NextResponse.json({ error: message }, { status, headers: { 'Cache-Control': 'no-store' } });
}
type HistoryEntry = { role: 'user' | 'assistant'; content: string; topicId?: string };

export async function POST(request: NextRequest) {
  // x-real-ip is set by the hosting platform (e.g. Vercel); x-forwarded-for can be spoofed locally.
  const ip = request.headers.get('x-real-ip') || request.headers.get('x-forwarded-for')?.split(',')[0]?.trim() || 'local';
  if (rateLimited(ip)) return error('Too many requests. Please try again later.', 429);
  let body: { message: string; history: HistoryEntry[]; style: string };
  try {
    const bodyText = await request.text();
    if (bodyText.length > MAX_REQUEST_BYTES) return error('Request too large.', 413);
    const data: unknown = JSON.parse(bodyText || '{}');
    if (!data || typeof data !== 'object') return error('Invalid JSON payload.', 400);
    const input = data as { message?: unknown; history?: unknown; style?: unknown };
    if (typeof input.message !== 'string' || !input.message.trim() || input.message.length > 1000)
      return error('Please send a question between 1 and 1000 characters.', 400);
    const style = input.style === 'concise' || input.style === 'checklist' ? input.style : 'detailed';
    const history: HistoryEntry[] = Array.isArray(input.history)
      ? input.history.slice(-8).filter((m: unknown): m is HistoryEntry =>
          !!m && typeof m === 'object' && 'role' in m && (m.role === 'user' || m.role === 'assistant') &&
          'content' in m && typeof m.content === 'string' && m.content.trim().length > 0
        ).map(m => ({ role: m.role, content: m.content.slice(0, 4000),
          ...(typeof m.topicId === 'string' && /^[a-z0-9_-]{1,64}$/.test(m.topicId) ? { topicId: m.topicId } : {}) }))
      : [];
    body = { message: input.message.trim(), history, style };
  } catch {
    return error('Invalid request payload.', 400);
  }

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), BACKEND_TIMEOUT_MS);
  try {
    const upstream = await fetch(backendUrl('chat'), {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body),
      cache: 'no-store', signal: controller.signal,
    });
    if (!upstream.ok) throw new Error(`backend HTTP ${upstream.status}`);
    return NextResponse.json(parseReply(await upstream.json()), { headers: { 'Cache-Control': 'no-store' } });
  } catch (err) {
    console.error('CampusCompass backend error:', err instanceof Error ? err.message : 'unknown');
    return error('The CampusCompass answer service (Python API) is not reachable. Start it with "uvicorn main:app" in python-api/, or check PYTHON_API_URL.', 503);
  } finally {
    clearTimeout(timeout);
  }
}
