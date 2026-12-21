import test from 'node:test';
import assert from 'node:assert/strict';
import { fetchReadinessCi } from '../src/app/readinessCi.mjs';

const commit = 'a'.repeat(40);
const mainRun = { id: 42, name: 'CI', head_branch: 'main', event: 'push', status: 'completed',
  conclusion: 'success', head_sha: commit, updated_at: '2026-12-20T19:00:00Z' };
const secretRun = { ...mainRun, id: 43, name: 'Secret Scanning' };
const jobs = ['backend', 'frontend', 'ai-quality-validation', 'docker-compose-validation', 'kubernetes-validation', 'terraform-validation', 'security-audit']
  .map(name => ({ name, status: 'completed', conclusion: 'success' }));
const ok = body => new Response(JSON.stringify(body));

function fixture({ ciRuns = [mainRun], secretRuns = [secretRun], rows = jobs, head = commit, paths = [] } = {}) {
  return async url => {
    paths.push(url);
    if (url.endsWith('/branches/main')) return ok({ commit: { sha: head } });
    if (url.includes('/workflows/ci.yml/')) return ok({ workflow_runs: ciRuns });
    if (url.includes('/workflows/secret-scanning.yml/')) return ok({ workflow_runs: secretRuns });
    if (url.includes('/runs/42/jobs?')) return ok({ jobs: rows });
    throw new Error('Unexpected request: ' + url);
  };
}

test('all seven jobs and secret scanning must pass on the same main SHA', async () => {
  const paths = [];
  const evidence = await fetchReadinessCi(fixture({ paths }));
  assert.match(paths[0], /branches\/main$/);
  for (const path of paths.filter(p => p.includes('/workflows/'))) {
    assert.match(path, new RegExp('branch=main&event=push&head_sha=' + commit));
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
