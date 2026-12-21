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

test('empty drift history offers working import and record controls without present-tense health claims',()=>{
 assert.match(source,/AWAITING MEASUREMENTS/);
 assert.doesNotMatch(source,/NO RECORDS/);
 assert.match(source,/currentReportInput\.current\?\.click\(\)/);
 assert.match(source,/measurementDetails\.current\.open = true/);
 assert.match(source,/report\?\.drift_score \?\? "—"/);
 const importer=readFileSync(new URL('../src/app/PerformanceDriftImport.tsx',import.meta.url),'utf8');
 assert.match(importer,/ref=\{currentInputRef\}/);
 assert.match(importer,/current&&confirmed&&reference/);
 assert.match(importer,/result && <button/);
 const form=readFileSync(new URL('../src/app/DriftMeasurementForm.tsx',import.meta.url),'utf8');
 assert.match(form,/ref=\{detailsRef\}/);
 assert.match(form,/latency_ms:String\(performanceSeed\.baseline\.latency_ms\)/);
 assert.match(form,/parseDriftMetrics\(baseline\),current:parseDriftMetrics\(current\)/);
});

test('invalid or pending baseline replacement blocks comparison until explicit recovery',()=>{
 const importer=readFileSync(new URL('../src/app/PerformanceDriftImport.tsx',import.meta.url),'utf8');
 assert.match(importer,/useState<PerformanceReport\|null>\(recorded\)/);
 assert.match(importer,/setBaseline\(file\?null:recorded\)/);
 assert.match(importer,/current&&confirmed&&reference&&baseline/);
 assert.match(importer,/Restore recorded baseline/);
 assert.match(importer,/\+\+ids\.current\.baseline/);
 assert.match(importer,/baselineInput\.current\.value=''/);
 assert.match(importer,/Baseline import: \{errors\.baseline\}/);
 assert.match(importer,/Current import: \{errors\.current\}/);
});
