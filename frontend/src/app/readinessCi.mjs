const root = 'https://api.github.com/repos/Tamas22-cell/ai-engineering-cloud-platform/actions';
const runLink = 'https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/runs/';

/** @param {string[]} required @param {{name: string, conclusion: string | null}[]} jobs */
function jobStatus(required, jobs) {
  const conclusions = required.map(name => jobs.find(job => job.name === name)?.conclusion);
  if (conclusions.includes('failure') || conclusions.includes('timed_out') || conclusions.includes('action_required')) return 'failed';
  if (conclusions.every(conclusion => conclusion === 'success')) return 'passed';
  return 'not-verified';
}

/** @param {typeof fetch} request */
export async function fetchReadinessCi(request) {
  const runs = await request(root + '/workflows/ci.yml/runs?branch=main&event=push&status=completed&per_page=1');
  if (!runs.ok) throw new Error('GitHub workflow unavailable');
  const run = (await runs.json()).workflow_runs?.[0];
  if (!run || !Number.isSafeInteger(run.id) || run.id < 1 || run.name !== 'CI' ||
      run.head_branch !== 'main' || run.event !== 'push' || run.status !== 'completed' ||
      typeof run.head_sha !== 'string' || !/^[a-f0-9]{40}$/i.test(run.head_sha) ||
      typeof run.updated_at !== 'string' || !Number.isFinite(Date.parse(run.updated_at))) {
    throw new Error('No completed main CI run available');
  }
  const response = await request(root + '/runs/' + run.id + '/jobs?per_page=100');
  if (!response.ok) throw new Error('GitHub jobs unavailable');
  const { jobs } = await response.json();
  if (!Array.isArray(jobs)) throw new Error('Invalid GitHub jobs response');
  return {
    ci: run.conclusion === 'success' ? 'passed' : run.conclusion === 'failure' || run.conclusion === 'timed_out' ? 'failed' : 'not-verified',
    infrastructure: jobStatus(['docker-compose-validation', 'kubernetes-validation'], jobs),
    audit: jobStatus(['security-audit'], jobs),
    commit: run.head_sha,
    completedAt: run.updated_at,
    url: runLink + run.id,
  };
}
