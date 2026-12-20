import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
const source=readFileSync(new URL('../src/app/ModelDriftPanel.tsx',import.meta.url),'utf8');
test('drift import and measurement form render once with distinct sibling keys',()=>{
 assert.equal([...source.matchAll(/<PerformanceDriftImport\b/g)].length,1);
 assert.equal([...source.matchAll(/<DriftMeasurementForm\b/g)].length,1);
 const keys=[...source.matchAll(/<(?:PerformanceDriftImport|DriftMeasurementForm)\s+key=\{([^}]*\}[^}]*)\}/g)].map(m=>m[1]);
 assert.equal(keys.length,2);
 assert.equal(new Set(keys).size,2);
 assert.ok(source.includes('key={`performance:${model.trim()}`}'));
 assert.ok(source.includes('key={`measurement:${model.trim()}`}'));
});
