import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const source=name=>readFileSync(new URL('../src/app/'+name,import.meta.url),'utf8');
test('probe trend uses existing browser measurements',()=>{assert.match(source('LiveApiObservability.tsx'),/<ProbeTrendPanel samples=\{samples\}/);assert.match(source('ProbeTrendPanel.tsx'),/summarizeSamples\(rows\)/);});
test('recovery history uses recorded table counts and describes limitations',()=>{assert.match(source('ValidationViews.tsx'),/<RecoveryHistoryPanel\s*\/>/);assert.match(source('RecoveryHistoryPanel.tsx'),/date:'2026-11-25',tables:14/);assert.match(source('RecoveryHistoryPanel.tsx'),/date:'2026-12-20',tables:18/);});
