const root = 'https://api.github.com/repos/Tamas22-cell/ai-engineering-cloud-platform/actions';
const web = 'https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions';
const history = web + '/workflows/production-smoke.yml';
const allowedEvents = new Set(['schedule', 'workflow_dispatch', 'push']);
const failures = new Set(['failure', 'timed_out', 'cancelled', 'action_required', 'startup_failure']);
const validDate = value => typeof value === 'string' && Number.isFinite(Date.parse(value));

/** @param {typeof fetch} request */
export async function fetchProductionSmokeEvidence(request, now = Date.now()) {
  const response = await request(root + '/workflows/production-smoke.yml/runs?branch=main&per_page=1');
  if (!response.ok) throw new Error('Production smoke workflow unavailable');
  const runs = (await response.json()).workflow_runs;
  if (!Array.isArray(runs)) throw new Error('Invalid production smoke response');
  const checkedAt = new Date(now).toISOString();
  if (!runs.length) return {
    state: 'not-verified', commit: null, event: null, runAt: null, stale: false, checkedAt, url: history,
  };
  const run = runs[0];
  if (!Number.isSafeInteger(run.id) || run.id < 1 ||
      run.name !== 'Production smoke (read-only)' || run.head_branch !== 'main' ||
      !allowedEvents.has(run.event) || typeof run.head_sha !== 'string' ||
      !/^[a-f0-9]{40}$/i.test(run.head_sha) || typeof run.status !== 'string' ||
      !validDate(run.updated_at) || Date.parse(run.updated_at) > now + 5 * 60_000) {
    throw new Error('Invalid production smoke run');
  }
  let state = 'not-verified';
  if (run.status !== 'completed') state = 'pending';
  else if (failures.has(run.conclusion)) state = 'failed';
  else if (run.conclusion === 'success') {
    // A successful overall workflow can contain skipped jobs. Verify the actual check.
    const result = await request(root + '/runs/' + run.id + '/jobs?filter=latest&per_page=100');
    if (!result.ok) throw new Error('Production smoke job unavailable');
    const jobs = (await result.json()).jobs;
    if (!Array.isArray(jobs)) throw new Error('Invalid production smoke jobs');
    const matches = jobs.filter(job => job.name === 'public-contracts');
    if (matches.length === 1 && matches[0].status === 'completed') {
      const job = matches[0];
      if (failures.has(job.conclusion)) state = 'failed';
      else if (job.conclusion === 'success' && Array.isArray(job.steps)) {
        const steps = job.steps.filter(step => step.name === 'Check public production endpoints');
        if (steps.length === 1 && steps[0].status === 'completed') {
          if (failures.has(steps[0].conclusion)) state = 'failed';
          else if (steps[0].conclusion === 'success') state = 'passed';
        }
      }
    }
  }
  return {
    state, commit: run.head_sha, event: run.event, runAt: run.updated_at,
    stale: now - Date.parse(run.updated_at) > 48 * 60 * 60_000,
    checkedAt, url: web + '/runs/' + run.id,
  };
}
