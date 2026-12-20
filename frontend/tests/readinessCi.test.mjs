import test from 'node:test';
import assert from 'node:assert/strict';
import { fetchReadinessCi } from '../src/app/readinessCi.mjs';

const mainRun = { id: 42, name: 'CI', head_branch: 'main', event: 'push', status: 'completed',
  conclusion: 'success', head_sha: 'a'.repeat(40), updated_at: '2026-12-20T19:00:00Z' };
const jobs = ['docker-compose-validation', 'kubernetes-validation', 'security-audit']
  .map(name => ({ name, conclusion: 'success' }));
const ok = body => new Response(JSON.stringify(body));

test('queries only the main push CI workflow and returns independently verified checks', async () => {
  const paths = [];
  const evidence = await fetchReadinessCi(async url => {
    paths.push(url);
    return paths.length === 1 ? ok({ workflow_runs: [mainRun] }) : ok({ jobs });
  });
  assert.match(paths[0], /workflows\/ci\.yml\/runs\?branch=main&event=push&status=completed/);
  assert.match(paths[1], /runs\/42\/jobs/);
  assert.deepEqual([evidence.ci, evidence.infrastructure, evidence.audit], ['passed', 'passed', 'passed']);
  assert.match(evidence.url, /github\.com\/.+\/actions\/runs\/42$/);
});

test('presents failed infrastructure separately from a successful individual audit', async () => {
  const evidence = await fetchReadinessCi(async url => url.includes('/jobs?')
    ? ok({ jobs: [{ ...jobs[0], conclusion: 'failure' }, ...jobs.slice(1)] })
    : ok({ workflow_runs: [{ ...mainRun, conclusion: 'failure' }] }));
  assert.deepEqual([evidence.ci, evidence.infrastructure, evidence.audit], ['failed', 'failed', 'passed']);
});

test('missing or skipped jobs do not pass and unrelated workflow is rejected', async () => {
  const partial = await fetchReadinessCi(async url => url.includes('/jobs?')
    ? ok({ jobs: [jobs[0], { ...jobs[2], conclusion: 'skipped' }] })
    : ok({ workflow_runs: [mainRun] }));
  assert.deepEqual([partial.infrastructure, partial.audit], ['not-verified', 'not-verified']);
  await assert.rejects(fetchReadinessCi(async () => ok({ workflow_runs: [{ ...mainRun, name: 'Secret Scanning' }] })));
});

test('GitHub rate limits are not reported as passing evidence', async () => {
  await assert.rejects(fetchReadinessCi(async () => new Response(null, { status: 429 })));
});
