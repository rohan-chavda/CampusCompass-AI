import { NextRequest, NextResponse } from 'next/server';
import { aiAnswer, KNOWLEDGE, type AnswerStyle, type HistoryEntry } from '@/lib/chat';
export const runtime = 'nodejs';
export const dynamic = 'force-dynamic';
const MAX_REQUEST_BYTES = 25000;

// Classroom/demo per-process guard only; serverless instances do not share state.
// Add a durable rate limiter and platform abuse protection before public production use.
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
export async function POST(request: NextRequest) {
  const ip = request.headers.get('x-real-ip') || request.headers.get('x-forwarded-for')?.split(',')[0]?.trim() || 'local';
  if (rateLimited(ip)) return error('Too many requests. Please try again later.', 429);
  try {
    const bodyText = await request.text();
    if (bodyText.length > MAX_REQUEST_BYTES) return error('Request too large.', 413);
    const data: unknown = JSON.parse(bodyText || '{}');
    if (!data || typeof data !== 'object') return error('Invalid JSON payload.', 400);
    const input = data as { message?: unknown; history?: unknown; style?: unknown };
    const style: AnswerStyle = input.style === 'concise' || input.style === 'checklist' ? input.style : 'detailed';
    if (typeof input.message !== 'string' || !input.message.trim() || input.message.length > 1000)
      return error('Please send a question between 1 and 1000 characters.', 400);
    const history: HistoryEntry[] = Array.isArray(input.history)
      ? input.history.slice(-8).filter((m: unknown): m is HistoryEntry =>
          !!m && typeof m === 'object' && 'role' in m &&
          (m.role === 'user' || m.role === 'assistant') &&
          'content' in m && typeof m.content === 'string'
        ).map((m: HistoryEntry) => ({ role: m.role, content: m.content.slice(0, 1000), topicId: typeof m.topicId === 'string' && KNOWLEDGE.some(d => d.id === m.topicId) ? m.topicId : undefined }))
      : [];
    const answer = await aiAnswer(input.message, history, style);
    return NextResponse.json(answer, { headers: { 'Cache-Control': 'no-store' } });
  } catch {
    return error('Invalid request payload.', 400);
  }
}
