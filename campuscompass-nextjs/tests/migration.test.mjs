import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
const root = new URL('../', import.meta.url);
const read = p => readFileSync(new URL(p, root), 'utf8');

test('Next.js App Router has home page, root layout and two API routes', () => {
  for (const path of ['app/page.tsx','app/layout.tsx','app/api/chat/route.ts','app/api/health/route.ts','next.config.ts','tsconfig.json']) {
    assert.ok(existsSync(new URL(path, root)), `${path} missing`);
  }
  assert.match(read('app/api/chat/route.ts'), /export async function POST/);
  assert.match(read('app/api/health/route.ts'), /export async function GET/);
});
test('The frontend is a React client component, not the previous static JavaScript page', () => {
  const app = read('components/CampusApp.tsx');
  assert.match(app, /'use client'/);
  assert.match(app, /useState/);
  assert.match(app, /onClick=/);
  assert.match(app, /TOPICS\.map\(/);
  assert.doesNotMatch(app, /innerHTML\s*=/);
  assert.equal(existsSync(new URL('public/app.js',root)), false);
  assert.equal(existsSync(new URL('server.mjs',root)), false);
});
test('Theme, command search, responsive layout, sources and follow-ups are wired', () => {
  const app = read('components/CampusApp.tsx');
  const css = read('app/globals.css');
  for (const marker of ['campuscompass-theme','Ctrl K','searchResults.map','SourcePanel','followUps','abort','aria-live','sourceHome']) assert.ok(app.includes(marker), marker);
  assert.match(css,/max-width:620px/);
  assert.match(css,/prefers-reduced-motion:reduce/);
});
test('Private key only used on the server and chat is not stored in localStorage', () => {
  const app = read('components/CampusApp.tsx');
  assert.doesNotMatch(app,/OPENAI_API_KEY/);
  assert.match(read('lib/chat.ts'),/process\.env\.OPENAI_API_KEY/);
  assert.match(app,/localStorage\.setItem\('campuscompass-theme'/);
  assert.doesNotMatch(app,/localStorage\.setItem\(['"](?:chat|messages|history|conversation)/);
});
test('Eight supported intents and required RAG handouts are retained', () => {
  const topics = read('lib/topics.ts');
  assert.equal((topics.match(/kicker: '/g) || []).length,8);
  for (const name of ['CampusCompass_RAG_01_registration','CampusCompass_RAG_02_advising','CampusCompass_RAG_03_accounts','CampusCompass_RAG_04_aid','CampusCompass_RAG_05_graduation','CampusCompass_RAG_06_international','CampusCompass_RAG_07_records']) {
    assert.ok(existsSync(new URL(`rag-documents/${name}.docx`,root)));
    assert.ok(existsSync(new URL(`rag-documents/${name}.txt`,root)));
  }
});
