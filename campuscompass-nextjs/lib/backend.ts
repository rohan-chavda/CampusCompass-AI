// The Python FastAPI service (python-api/) owns all question understanding,
// retrieval and AI generation. Next.js is the user interface and a thin,
// server-side proxy, so API keys and the engine never reach the browser.

export type Source = { id: string; title: string; url: string; updated?: string };
export type ChatReply = {
  answer: string; intent: string; intentLabel?: string; topicId?: string | null;
  sources: Source[]; followUps: string[]; mode: 'knowledge-only' | 'ai-rag'; notice?: string;
};
export type BackendHealth = {
  ok: boolean; mode: 'ai-rag' | 'knowledge-only' | 'unavailable'; engine: string;
  model?: string | null; semanticSearch?: boolean; articles?: number; officeCards?: number;
  manualSections?: number; documents?: number; intents?: number;
};

export function backendUrl(path: string): URL {
  const base = process.env.PYTHON_API_URL?.trim() || 'http://127.0.0.1:8000';
  const url = new URL(path, base.endsWith('/') ? base : `${base}/`);
  if (url.protocol !== 'http:' && url.protocol !== 'https:') throw new Error('PYTHON_API_URL must be http(s)');
  return url;
}

const isString = (v: unknown): v is string => typeof v === 'string';

export function parseReply(value: unknown): ChatReply {
  if (!value || typeof value !== 'object') throw new Error('Invalid backend response');
  const r = value as Record<string, unknown>;
  if (!isString(r.answer) || !r.answer.trim() || !isString(r.intent) || !Array.isArray(r.sources) ||
      !Array.isArray(r.followUps) || (r.mode !== 'knowledge-only' && r.mode !== 'ai-rag')) {
    throw new Error('Unexpected backend response');
  }
  const sources = r.sources.filter((s): s is Source => !!s && typeof s === 'object' &&
    isString((s as Source).url) && (s as Source).url.startsWith('https://') && isString((s as Source).title))
    .map(({ id, title, url, updated }) => ({ id: String(id ?? url), title, url, ...(isString(updated) ? { updated } : {}) }));
  return {
    answer: r.answer,
    intent: r.intent,
    intentLabel: isString(r.intentLabel) ? r.intentLabel : undefined,
    topicId: isString(r.topicId) ? r.topicId : null,
    sources,
    followUps: r.followUps.filter(isString).slice(0, 3),
    mode: r.mode,
    ...(isString(r.notice) ? { notice: r.notice } : {}),
  };
}
