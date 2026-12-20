import test from 'node:test';
import assert from 'node:assert/strict';
import {comparisonPoints,signedBarScale} from '../src/app/modelComparison.mjs';
const a={id:'a',datasetVersion:'v1',mae:0.1,rmse:null,r2:-0.5};
const b={id:'b',datasetVersion:'v1',mae:0.2,rmse:0,r2:0.5};
test('metric order and missing distinct from zero',()=>{assert.equal(comparisonPoints([a,b],'mae')[0].id,'a');assert.deepEqual(comparisonPoints([a,b],'rmse'),[{id:'b',value:0},{id:'a',value:null}]);assert.equal(comparisonPoints([a,b],'r2')[0].id,'b');});
test('mixed datasets are blocked',()=>assert.deepEqual(comparisonPoints([a,{...b,datasetVersion:'v2'}],'mae'),[]));
test('signed scale has true zero baseline and symmetric extents',()=>{const r=signedBarScale(comparisonPoints([a,b],'r2'));assert.equal(r.zero,50);assert.deepEqual(r.bars.map(x=>[x.left,x.width]),[[50,50],[0,50]]);});
test('invalid negative error metrics are missing',()=>assert.equal(comparisonPoints([{...a,mae:-1}],'mae')[0].value,null));
