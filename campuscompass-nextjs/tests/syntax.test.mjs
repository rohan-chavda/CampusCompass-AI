import test from 'node:test';
import assert from 'node:assert/strict';
import ts from 'typescript';
import {readFileSync} from 'node:fs';
import {fileURLToPath} from 'node:url';
import {join} from 'node:path';
const root=fileURLToPath(new URL('../',import.meta.url));
const names=['components/CampusApp.tsx','components/Icon.tsx','app/layout.tsx','app/page.tsx','app/api/chat/route.ts','app/api/health/route.ts','lib/backend.ts','lib/topics.ts','next.config.ts'];
for(const name of names){
  test(`TypeScript/JSX source parses: ${name}`,()=>{
    const source=readFileSync(join(root,name),'utf8');
    const result=ts.transpileModule(source,{fileName:name,compilerOptions:{target:ts.ScriptTarget.ES2022,module:ts.ModuleKind.ESNext,jsx:ts.JsxEmit.Preserve},reportDiagnostics:true});
    const errors=(result.diagnostics||[]).filter(x=>x.category===ts.DiagnosticCategory.Error);
    assert.deepEqual(errors.map(e=>ts.flattenDiagnosticMessageText(e.messageText,' ')),[]);
    assert.ok(result.outputText.length>50);
  });
}
