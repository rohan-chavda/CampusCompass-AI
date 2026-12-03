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
    // Optional Python backend: server-side only. The browser still calls /api/chat.
    // A failed local bridge does not break the existing demo experience.
    const pythonUrl = process.env.PYTHON_API_URL?.trim();
    if (pythonUrl) {
      try {
        const endpoint = new URL('/chat', pythonUrl);
        if (!['http:', 'https:'].includes(endpoint.protocol)) throw new Error('Unsupported protocol');
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 8000);
        try {
          const upstream = await fetch(endpoint, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ message: input.message, history, style }),
            cache: 'no-store',
            signal: controller.signal,
          });
          if (!upstream.ok) throw new Error('Python API unavailable');
          const response: unknown = await upstream.json();
          if (!response || typeof response !== 'object') throw new Error('Invalid Python response');
          const parsed = response as Record<string, unknown>;
          if (
            typeof parsed.answer !== 'string' || !parsed.answer.trim() ||
            typeof parsed.intent !== 'string' || !Array.isArray(parsed.sources) ||
            !Array.isArray(parsed.followUps) || (parsed.mode !== 'knowledge-only' && parsed.mode !== 'ai-rag')
          ) throw new Error('Unexpected Python response');
          return NextResponse.json(parsed, { headers: { 'Cache-Control': 'no-store' } });
        } finally {
          clearTimeout(timeout);
        }
      } catch {
        // Fall through to the original TypeScript engine for classroom reliability.
      }
    }
    const answer = await aiAnswer(input.message, history, style);
    return NextResponse.json(answer, { headers: { 'Cache-Control': 'no-store' } });
  } catch {
    return error('Invalid request payload.', 400);
  }
}
