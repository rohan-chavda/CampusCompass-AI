// The Next.js proxy validates whatever the Python API returns before it reaches the browser.
import test from 'node:test';
import assert from 'node:assert/strict';
import ts from 'typescript';
import { readFileSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL, fileURLToPath } from 'node:url';

const root = fileURLToPath(new URL('../', import.meta.url));
const js = ts.transpileModule(readFileSync(join(root, 'lib/backend.ts'), 'utf8'), {
  compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext },
}).outputText;
const dir = mkdtempSync(join(tmpdir(), 'campus-backend-'));
writeFileSync(join(dir, 'backend.mjs'), js);
const { parseReply, backendUrl } = await import(pathToFileURL(join(dir, 'backend.mjs')).href);

const good = { answer: 'Use the HUB [1].', intent: 'course_registration', topicId: 'registration', mode: 'ai-rag',
  sources: [{ id: 'a', title: 'Register', url: 'https://www.nyit.edu/x' }, { id: 'b', title: 'Bad', url: 'javascript:alert(1)' }],
  followUps: ['One', 2, 'Three', 'Four'], notice: 'n' };

test('valid backend replies pass and unsafe links are dropped', () => {
  const reply = parseReply(good);
  assert.equal(reply.answer, good.answer);
  assert.deepEqual(reply.sources.map(s => s.id), ['a']);
  assert.deepEqual(reply.followUps, ['One', 'Three', 'Four']);
  assert.equal(reply.notice, 'n');
});
test('general-knowledge reply modes are accepted', () => {
  for (const mode of ['general', 'ai-general', 'knowledge-only']) assert.equal(parseReply({ ...good, mode }).mode, mode);
});
test('malformed backend replies are rejected', () => {
  assert.throws(() => parseReply(null));
  assert.throws(() => parseReply({ ...good, answer: '  ' }));
  assert.throws(() => parseReply({ ...good, mode: 'other' }));
});
test('backend URL defaults to the local Python API and rejects other protocols', () => {
  delete process.env.PYTHON_API_URL;
  assert.equal(backendUrl('chat').href, 'http://127.0.0.1:8000/chat');
  process.env.PYTHON_API_URL = 'https://api.example.edu/campus';
  assert.equal(backendUrl('health').href, 'https://api.example.edu/campus/health');
  process.env.PYTHON_API_URL = 'file:///etc/passwd';
  assert.throws(() => backendUrl('chat'));
  delete process.env.PYTHON_API_URL;
});
