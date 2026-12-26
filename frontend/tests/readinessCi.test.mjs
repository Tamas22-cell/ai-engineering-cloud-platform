import test from 'node:test';
import assert from 'node:assert/strict';
import { fetchReadinessCi } from '../src/app/readinessCi.mjs';

const commit = 'a'.repeat(40);
const mainRun = { id: 42, name: 'CI', head_branch: 'main', event: 'push', status: 'completed',
  conclusion: 'success', head_sha: commit, updated_at: '2026-12-20T19:00:00Z' };
const secretRun = { ...mainRun, id: 43, name: 'Secret Scanning' };
const runtimeRun = {...mainRun,id:44,name:'Kubernetes Runtime Validation',run_attempt:2};
const gateRun = {...mainRun,id:45,name:'Release Gate',event:'workflow_dispatch',run_attempt:1};
const runtimeJob={name:'kubernetes-runtime',status:'completed',conclusion:'success',steps:[{name:'Exercise actual CPU and memory HPA scaling and PDB eviction protection',status:'completed',conclusion:'success'}]};
const gateJob={name:'verify-release',status:'completed',conclusion:'success',steps:[{name:'Verify required workflows and jobs',status:'completed',conclusion:'success'}]};
const jobs = ['backend', 'frontend', 'ai-quality-validation', 'docker-compose-validation', 'kubernetes-validation', 'terraform-validation', 'security-audit']
  .map(name => ({ name, status: 'completed', conclusion: 'success' }));
const ok = body => new Response(JSON.stringify(body));

function fixture({ ciRuns = [mainRun], secretRuns = [secretRun], rows = jobs, head = commit, paths = [], runtimeRuns=[runtimeRun], gateRuns=[gateRun], runtimeJobs=[runtimeJob], gateJobs=[gateJob], gateTotal=gateJobs.length } = {}) {
  return async url => {
    paths.push(url);
    if (url.endsWith('/branches/main')) return ok({ commit: { sha: head } });
    if (url.includes('/workflows/ci.yml/')) return ok({ workflow_runs: ciRuns });
    if (url.includes('/workflows/secret-scanning.yml/')) return ok({ workflow_runs: secretRuns });
    if (url.includes('/workflows/kubernetes-runtime.yml/')) return ok({workflow_runs:runtimeRuns});
    if (url.includes('/workflows/release-gate.yml/')) return ok({workflow_runs:gateRuns});
    if (url.includes('/runs/44/attempts/2/jobs?')) return ok({jobs:runtimeJobs,total_count:runtimeJobs.length});
    if (url.includes('/runs/45/attempts/1/jobs?')) return ok({jobs:gateJobs,total_count:gateTotal});
    if (url.includes('/runs/42/jobs?')) return ok({ jobs: rows });
    throw new Error('Unexpected request: ' + url);
  };
}

test('all seven jobs and secret scanning must pass on the same main SHA', async () => {
  const paths = [];
  const evidence = await fetchReadinessCi(fixture({ paths }));
  assert.match(paths[0], /branches\/main$/);
  for (const path of paths.filter(p => p.includes('/workflows/'))) {
    const event=path.includes('/release-gate.yml/')?'workflow_dispatch':'push';
    assert.match(path, new RegExp('branch=main'+(path.includes('/kubernetes-runtime.yml/')?'':'&event='+event)+'&head_sha=' + commit));
    assert.ok(!path.includes('status=completed'));
  }
  assert.deepEqual([evidence.ci, evidence.infrastructure, evidence.audit, evidence.secretScanning, evidence.releaseChecks], ['passed', 'passed', 'passed', 'passed', 'passed']);
  assert.equal(evidence.commit, commit);
  assert.match(evidence.url, /github\.com\/.+\/actions\/runs\/42$/);
  assert.match(evidence.secretUrl, /github\.com\/.+\/actions\/runs\/43$/);
});

test('queued or running main CI never inherits an earlier successful result', async () => {
  for (const status of ['queued', 'in_progress']) {
    const evidence = await fetchReadinessCi(fixture({ ciRuns: [{ ...mainRun, status, conclusion: null }] }));
    assert.equal(evidence.ci, 'pending');
    assert.equal(evidence.releaseChecks, 'pending');
    assert.equal(evidence.completedAt, null);
  }
});

test('no workflow for the current SHA is not verified', async () => {
  const evidence = await fetchReadinessCi(fixture({ ciRuns: [], secretRuns: [] }));
  assert.equal(evidence.releaseChecks, 'not-verified');
  assert.equal(evidence.commit, commit);
  assert.equal(evidence.completedAt, null);
});

test('a different SHA, event, or workflow is rejected', async () => {
  for (const change of [{ head_sha: 'b'.repeat(40) }, { event: 'pull_request' }, { name: 'Other' }]) {
    await assert.rejects(fetchReadinessCi(fixture({ ciRuns: [{ ...mainRun, ...change }] })));
  }
});

test('failed infrastructure is distinct from a passing dependency audit', async () => {
  const rows = jobs.map(job => job.name === 'terraform-validation' ? { ...job, conclusion: 'failure' } : job);
  const evidence = await fetchReadinessCi(fixture({ rows, ciRuns: [{ ...mainRun, conclusion: 'failure' }] }));
  assert.deepEqual([evidence.ci, evidence.infrastructure, evidence.audit, evidence.releaseChecks], ['failed', 'failed', 'passed', 'failed']);
});

test('missing, skipped or duplicate required jobs cannot pass', async () => {
  for (const rows of [jobs.slice(1), jobs.map(job => ({ ...job, conclusion: 'skipped' })), [...jobs, jobs[0]]]) {
    const evidence = await fetchReadinessCi(fixture({ rows }));
    assert.equal(evidence.releaseChecks, 'not-verified');
  }
});

test('secret scanning failure or pending status blocks release checks', async () => {
  for (const [run, expected] of [[{ ...secretRun, conclusion: 'failure' }, 'failed'], [{ ...secretRun, status: 'in_progress', conclusion: null }, 'pending']]) {
    const evidence = await fetchReadinessCi(fixture({ secretRuns: [run] }));
    assert.equal(evidence.ci, 'passed');
    assert.equal(evidence.releaseChecks, expected);
  }
});

test('GitHub rate limits are not reported as passing evidence', async () => {
  await assert.rejects(fetchReadinessCi(async () => new Response(null, { status: 429 })));
});


test('runtime and manual gate are independently verified on the same SHA and attempt', async()=>{
  const paths=[];
  const result=await fetchReadinessCi(fixture({paths}));
  assert.equal(result.runtime.status,'passed');
  assert.equal(result.gate.status,'passed');
  assert.match(result.gate.url,/runs\/45$/);
  assert.ok(paths.some(p=>p.includes('/runs/44/attempts/2/jobs?')));
  assert.ok(paths.some(p=>p.includes('/runs/45/attempts/1/jobs?')));
});
test('absent manual gate never inherits base CI pass',async()=>{
  const result=await fetchReadinessCi(fixture({gateRuns:[]}));
  assert.equal(result.releaseChecks,'passed');
  assert.equal(result.gate.status,'not-verified');
  assert.equal(result.gate.url,null);
});
for(const [name,patch,expected] of [
  ['pending',{gateRuns:[{...gateRun,status:'queued',conclusion:null}]},'pending'],
  ['failed',{gateRuns:[{...gateRun,conclusion:'failure'}]},'failed'],
  ['PR event',{gateRuns:[{...gateRun,event:'pull_request'}]},'not-verified'],
  ['old SHA',{gateRuns:[{...gateRun,head_sha:'b'.repeat(40)}]},'not-verified'],
  ['missing attempt',{gateRuns:[{...gateRun,run_attempt:undefined}]},'not-verified'],
  ['missing job',{gateJobs:[]},'not-verified'],
  ['duplicate job',{gateJobs:[gateJob,gateJob]},'not-verified'],
  ['incomplete job list',{gateTotal:2},'not-verified'],
  ['skipped verifier',{gateJobs:[{...gateJob,conclusion:'skipped'}]},'not-verified'],
  ['missing verification step',{gateJobs:[{...gateJob,steps:[]}]},'not-verified'],
  ['skipped verification step',{gateJobs:[{...gateJob,steps:[{...gateJob.steps[0],conclusion:'skipped'}]}]},'not-verified'],
]){
  test('manual gate '+name+' does not report pass',async()=>{
    const result=await fetchReadinessCi(fixture(patch));
    assert.equal(result.gate.status,expected);
    assert.equal(result.releaseChecks,'passed');
  });
}
test('missing runtime exercise is not verified',async()=>{
  const result=await fetchReadinessCi(fixture({runtimeJobs:[{...runtimeJob,steps:[]}]}));
  assert.equal(result.runtime.status,'not-verified');
});

for (const event of ['schedule','workflow_dispatch']) {
  test('runtime accepts exact-main '+event+' evidence', async()=>{
    const result=await fetchReadinessCi(fixture({runtimeRuns:[{...runtimeRun,event}]}));
    assert.equal(result.runtime.status,'passed');
  });
}
test('runtime rejects PR and stale scheduled evidence',async()=>{
  for(const run of [{...runtimeRun,event:'pull_request'},{...runtimeRun,event:'schedule',head_sha:'b'.repeat(40)}]) {
    const result=await fetchReadinessCi(fixture({runtimeRuns:[run]}));
    assert.equal(result.runtime.status,'not-verified');
  }
});
