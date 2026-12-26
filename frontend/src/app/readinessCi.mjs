const repository = 'https://api.github.com/repos/Tamas22-cell/ai-engineering-cloud-platform';
const root = repository + '/actions';
const runLink = 'https://github.com/Tamas22-cell/ai-engineering-cloud-platform/actions/runs/';
const requiredJobs = ['backend', 'frontend', 'ai-quality-validation', 'security-audit', 'docker-compose-validation', 'kubernetes-validation', 'terraform-validation'];
const failure = new Set(['failure', 'timed_out', 'action_required', 'startup_failure']);

function jobStatus(required, jobs) {
  const conclusions = required.map(name => {
    const matches = jobs.filter(job => job.name === name);
    return matches.length === 1 && matches[0].status === 'completed' ? matches[0].conclusion : null;
  });
  if (conclusions.some(conclusion => failure.has(conclusion))) return 'failed';
  if (conclusions.every(conclusion => conclusion === 'success')) return 'passed';
  return 'not-verified';
}

function workflowStatus(run) {
  if (!run) return 'not-verified';
  if (run.status !== 'completed') return 'pending';
  if (failure.has(run.conclusion)) return 'failed';
  return run.conclusion === 'success' ? 'passed' : 'not-verified';
}

/** @param {typeof fetch} request */
export async function fetchReadinessCi(request) {
  const head = await request(repository + '/branches/main');
  if (!head.ok) throw new Error('GitHub main branch unavailable');
  const commit = (await head.json()).commit?.sha;
  if (typeof commit !== 'string' || !/^[a-f0-9]{40}$/i.test(commit)) {
    throw new Error('Invalid main commit');
  }
  async function latest(file, name, event = 'push') {
    // Do not filter for completed runs: a pending rerun must not look green.
    const eventFilter = event === null ? '' : '&event=' + event;
    const response = await request(root + '/workflows/' + file + '/runs?branch=main' + eventFilter + '&head_sha=' + commit + '&per_page=1');
    if (!response.ok) throw new Error('GitHub workflow unavailable');
    const runs = (await response.json()).workflow_runs;
    if (!Array.isArray(runs)) throw new Error('Invalid GitHub workflow response');
    if (!runs.length) return null;
    const run = runs[0];
    if (!Number.isSafeInteger(run.id) || run.id < 1 || run.name !== name ||
        run.head_branch !== 'main' || (event === null ? !['push','schedule','workflow_dispatch'].includes(run.event) : run.event !== event) || run.head_sha !== commit ||
        typeof run.status !== 'string' ||
        typeof run.updated_at !== 'string' || !Number.isFinite(Date.parse(run.updated_at))) {
      throw new Error('Workflow does not match the main commit');
    }
    return run;
  }
  const [run, secretRun] = await Promise.all([
    latest('ci.yml', 'CI'),
    latest('secret-scanning.yml', 'Secret Scanning'),
  ]);
  let ci = workflowStatus(run);
  let infrastructure = 'not-verified';
  let audit = 'not-verified';
  if (run?.status === 'completed') {
    const response = await request(root + '/runs/' + run.id + '/jobs?per_page=100&filter=latest');
    if (!response.ok) throw new Error('GitHub jobs unavailable');
    const { jobs } = await response.json();
    if (!Array.isArray(jobs)) throw new Error('Invalid GitHub jobs response');
    const required = jobStatus(requiredJobs, jobs);
    if (required === 'failed') ci = 'failed';
    else if (ci === 'passed' && required !== 'passed') ci = 'not-verified';
    infrastructure = jobStatus(['docker-compose-validation', 'kubernetes-validation', 'terraform-validation'], jobs);
    audit = jobStatus(['security-audit'], jobs);
  }
  // Keep the basic CI report useful even if the optional evidence lookup fails.
  async function checkAdditional(file, name, event, jobName, stepName) {
    try {
      const current = await latest(file, name, event);
      let status = workflowStatus(current);
      if (status === 'passed') {
        if (!Number.isSafeInteger(current.run_attempt) || current.run_attempt < 1) throw new Error('Invalid run attempt');
        const response = await request(root + '/runs/' + current.id + '/attempts/' + current.run_attempt + '/jobs?per_page=100');
        if (!response.ok) throw new Error('GitHub jobs unavailable');
        const {jobs,total_count} = await response.json();
        if (!Array.isArray(jobs) || !Number.isSafeInteger(total_count) || total_count !== jobs.length) throw new Error('Incomplete jobs');
        status = jobStatus([jobName],jobs);
        if (status === 'passed') {
          const job = jobs.find(j=>j.name===jobName);
          const steps = Array.isArray(job.steps) ? job.steps.filter(s=>s.name===stepName) : [];
          if (steps.length !== 1 || steps[0].status !== 'completed' || steps[0].conclusion !== 'success') status='not-verified';
        }
      }
      return {status,url:current?runLink+current.id:null,completedAt:current?.status==='completed'?current.updated_at:null};
    } catch {
      return {status:'not-verified',url:null,completedAt:null};
    }
  }
  const [runtime, gate] = await Promise.all([
    checkAdditional('kubernetes-runtime.yml','Kubernetes Runtime Validation',null,'kubernetes-runtime','Exercise actual CPU and memory HPA scaling and PDB eviction protection'),
    checkAdditional('release-gate.yml','Release Gate','workflow_dispatch','verify-release','Verify required workflows and jobs'),
  ]);
  const secretScanning = workflowStatus(secretRun);
  const releaseChecks = [ci, secretScanning].includes('failed') ? 'failed'
    : ci === 'passed' && secretScanning === 'passed' ? 'passed'
    : [ci, secretScanning].includes('pending') ? 'pending' : 'not-verified';
  return {
    ci, infrastructure, audit, secretScanning, releaseChecks, commit, runtime, gate,
    completedAt: run?.status === 'completed' ? run.updated_at : null,
    checkedAt: new Date().toISOString(),
    url: run ? runLink + run.id : root.replace('api.github.com/repos', 'github.com'),
    secretUrl: secretRun ? runLink + secretRun.id : null,
  };
}
