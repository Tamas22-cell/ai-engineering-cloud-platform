import test from 'node:test';
import assert from 'node:assert/strict';
import {parseTrainingCsv} from '../src/app/trainingCsv.mjs';
const rows=Array.from({length:50},(_,i)=>`${i},${i*2}`).join('\n');
test('accepts explicit header and finite decimal values',()=>{
  assert.equal(parseTrainingCsv('x,y\n'+rows).xValues.length,50);
  assert.deepEqual(parseTrainingCsv(rows).yValues.slice(0,3),[0,2,4]);
});
test('rejects missing values and malformed first row instead of dropping or zero-filling',()=>{
  for(const first of [',1','1,','foo,bar','0x10,1','Infinity,1']) assert.throws(()=>parseTrainingCsv(first+'\n'+rows));
});
