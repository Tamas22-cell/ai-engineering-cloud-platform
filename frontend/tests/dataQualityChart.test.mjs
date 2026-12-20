import test from 'node:test';
import assert from 'node:assert/strict';
import {columnQuality,qualitySummary} from '../src/app/dataQualityChart.mjs';
const profile={rows:4,duplicateRows:1,columns:[{name:'a',missing:0,unique:4},{name:'b',missing:2,unique:1},{name:'c',missing:4,unique:0}]};
test('missing and completeness use all rows',()=>{assert.deepEqual(columnQuality(profile,'missing').map(c=>c.value),[100,50,0]);assert.deepEqual(columnQuality(profile,'complete').map(c=>c.value),[0,50,100]);});
test('distinctness uses nonblank cells and empty columns remain unavailable',()=>{assert.deepEqual(columnQuality(profile,'unique','source').map(c=>c.value),[100,50,null]);});
test('summary counts cells and excess duplicate rows',()=>{assert.deepEqual(qualitySummary(profile),{total:12,missing:6,completeness:50,duplicateRate:25});});
test('invalid count rejected and zero rows yield no bars',()=>{assert.equal(columnQuality({rows:4,columns:[{name:'bad',missing:5,unique:0}]},'missing')[0].value,null);assert.deepEqual(columnQuality({rows:0,columns:[]},'missing'),[]);assert.throws(()=>columnQuality(profile,'bad'));});
