import test from 'node:test';
import assert from 'node:assert/strict';
import {parseMonitoringMetrics} from '../src/app/monitoringCards.mjs';

const valid = () => ({total_runs:2, successful_runs:1, failed_runs:1,
  success_rate:50, average_duration_ms:15,
  recent_runs:[
    {timestamp:1760000000, duration_ms:10, success:true, tools_used:['fixture']},
    {timestamp:1760000001, duration_ms:20, success:false, tools_used:[]}
  ]});
test('accept complete valid monitoring response',()=>assert.deepEqual(parseMonitoringMetrics(valid()),valid()));
test('accept measured empty window',()=>assert.equal(parseMonitoringMetrics({total_runs:0,successful_runs:0,failed_runs:0,success_rate:0,average_duration_ms:0,recent_runs:[]}).total_runs,0));
for(const [name,mutate] of [
  ['negative count',v=>v.total_runs=-1],
  ['mismatched count',v=>v.failed_runs=2],
  ['fabricated rate',v=>v.success_rate=100],
  ['infinite average',v=>v.average_duration_ms=Infinity],
  ['missing recent run',v=>v.recent_runs.pop()],
  ['invalid timestamp',v=>v.recent_runs[0].timestamp=1e15],
  ['invalid duration',v=>v.recent_runs[0].duration_ms=-1],
  ['coerced outcome',v=>v.recent_runs[0].success='true'],
  ['invalid tools',v=>v.recent_runs[0].tools_used=[null]],
  ['inconsistent recent outcomes',v=>v.recent_runs[1].success=true],
]) {
  test('reject '+name,()=>{const v=valid();mutate(v);assert.throws(()=>parseMonitoringMetrics(v));});
}
