import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {qualityRows, thresholds} from '../src/app/qualityChart.mjs';
test('recorded retrieval leaves generation metrics missing',()=>{const r=qualityRows({metrics:[{metric:'recall_at_k',value:1},{metric:'mrr_at_k',value:1}]});assert.equal(r.filter(x=>x.status==='pass').length,2);assert.equal(r.filter(x=>x.status==='missing').length,3);});
test('recalculates thresholds without trusting imported pass flags',()=>{const r=qualityRows({metrics:[{metric:'faithfulness',value:.5,passed:true,threshold:0}]});assert.equal(r.find(x=>x.metric==='faithfulness').status,'fail');});
test('rejects invalid numbers and duplicate metrics',()=>{for(const value of [true,'1',NaN,Infinity,-1,1.1])assert.throws(()=>qualityRows({metrics:[{metric:'mrr_at_k',value}]}));assert.throws(()=>qualityRows({metrics:[{metric:'mrr_at_k',value:1},{metric:'mrr_at_k',value:0}]}));assert.throws(()=>qualityRows({metrics:[{metric:'invented',value:1}]}));});
test('dashboard thresholds match backend defaults',()=>{const source=readFileSync(new URL('../../backend/core/ai_quality_gate.py',import.meta.url),'utf8');const block=source.match(/QUALITY_THRESHOLDS = \{([\s\S]*?)\}/)[1];const entries=[...block.matchAll(/"([^"]+)":\s*([\d.]+)/g)].map(m=>[m[1],Number(m[2])]);assert.deepEqual(thresholds,Object.fromEntries(entries));});
