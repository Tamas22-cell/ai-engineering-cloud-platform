import test from 'node:test';
import assert from 'node:assert/strict';
import { fetchProductionSmokeEvidence } from '../src/app/productionSmokeEvidence.mjs';

const now = Date.parse('2026-12-22T13:22:00Z');
const run = { id: 51067941618, name: 'Production smoke (read-only)', head_branch: 'main', event: 'push',
  status: 'completed', conclusion: 'success', head_sha: 'a'.repeat(40), updated_at: '2026-12-22T13:21:52Z' };
const step = { name: 'Check public production endpoints', status: 'completed', conclusion: 'success' };
const job = { name: 'public-contracts', status: 'completed', conclusion: 'success', steps: [step] };
const json = body => new Response(JSON.stringify(body));
function request(runs = [run], jobs = [job], calls = []) {
  return async url => {
    calls.push(url);
    if (url.includes('/workflows/production-smoke.yml/runs?branch=main&per_page=1')) return json({workflow_runs:runs});
    if (url.includes('/runs/51067941618/jobs?filter=latest&per_page=100')) return json({jobs});
    throw new Error('unexpected URL');
  };
}

test('passing requires the actual public endpoint step and generates a trusted run URL', async () => {
  const calls = [];
  const evidence = await fetchProductionSmokeEvidence(request([run], [job], calls), now);
  assert.equal(evidence.state,'passed');
  assert.equal(evidence.stale,false);
  assert.equal(evidence.commit,run.head_sha);
  assert.equal(evidence.url,'https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/runs/51067941618');
  assert.equal(calls.length,2);
});
test('latest queued, failed, cancelled or skipped result must not inherit an older success', async () => {
  for (const [change,expected] of [[{status:'queued',conclusion:null},'pending'],[{conclusion:'failure'},'failed'],[{conclusion:'cancelled'},'failed'],[{conclusion:'skipped'},'not-verified']]) {
    const calls=[];
    const evidence = await fetchProductionSmokeEvidence(request([{...run,...change},run],[job],calls),now);
    assert.equal(evidence.state,expected);
    assert.equal(calls.length,1);
  }
});
test('missing, skipped or duplicate check jobs/steps do not pass',async()=>{
  for (const jobs of [[],[job,job],[{...job,conclusion:'skipped'}],[{...job,steps:[]}],[{...job,steps:[step,step]}],[{...job,steps:[{...step,conclusion:'skipped'}]}]]) {
    assert.equal((await fetchProductionSmokeEvidence(request([run],jobs),now)).state,'not-verified');
  }
});
test('stale historic success is explicitly flagged, and no run is not verified',async()=>{
  assert.equal((await fetchProductionSmokeEvidence(request([{...run,updated_at:'2026-12-19T13:00:00Z'}]),now)).stale,true);
  assert.equal((await fetchProductionSmokeEvidence(request([]),now)).state,'not-verified');
});
test('invalid upstream evidence and rate limits fail closed',async()=>{
  for (const change of [{head_branch:'other'},{name:'CI'},{event:'pull_request'},{id:'12'},{head_sha:'invalid'},{updated_at:'not a date'},{updated_at:'2027-01-01T00:00:00Z'}]) {
    await assert.rejects(fetchProductionSmokeEvidence(request([{...run,...change}]),now));
  }
  await assert.rejects(fetchProductionSmokeEvidence(async()=>new Response(null,{status:429}),now));
});
