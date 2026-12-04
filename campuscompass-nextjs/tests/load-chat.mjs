// Import the actual Next.js TypeScript RAG engine in Node.js tests.
// TypeScript transpilation is needed because Node does not resolve Next's @/ alias.
import ts from 'typescript';
import { mkdtempSync, readFileSync, writeFileSync, copyFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { pathToFileURL, fileURLToPath } from 'node:url';

const project = fileURLToPath(new URL('../', import.meta.url));
const file = readFileSync(join(project, 'lib/chat.ts'), 'utf8')
  .replace("import knowledge from '@/data/knowledge.json';", "import knowledge from './knowledge.json' with { type: 'json' };")
  .replace("import studentGuides from '@/data/student-guides.json';", "import studentGuides from './student-guides.json' with { type: 'json' };");
const js = ts.transpileModule(file, { fileName: 'chat.ts', compilerOptions: {
  target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.ESNext,
}, reportDiagnostics: true });
const errors = (js.diagnostics || []).filter(item => item.category === ts.DiagnosticCategory.Error);
if (errors.length) throw new Error(`chat.ts contains TypeScript syntax errors: ${errors.map(e => ts.flattenDiagnosticMessageText(e.messageText, ' ')).join(', ')}`);
const dir = mkdtempSync(join(tmpdir(), 'campus-chat-tests-'));
writeFileSync(join(dir, 'chat.mjs'), js.outputText);
copyFileSync(join(project, 'data/knowledge.json'), join(dir, 'knowledge.json'));
copyFileSync(join(project, 'data/student-guides.json'), join(dir, 'student-guides.json'));
export const chat = await import(pathToFileURL(join(dir, 'chat.mjs')).href);
