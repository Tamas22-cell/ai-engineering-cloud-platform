// Browser-local structural validation; does not attest judge execution.
const record = value => value !== null && typeof value === 'object' && !Array.isArray(value);
const nonblank = value => typeof value === 'string' && value.trim().length > 0;
export function parseEvaluationReport(value, engine, keys) {
  if (!record(value)) throw new Error('Invalid report');
  if (Object.hasOwn(value, 'status') && value.status !== 'COMPLETED') throw new Error('Evaluation not completed');
  if (value.engine !== engine || !nonblank(value.engine_version) || !nonblank(value.judge_model)) throw new Error('Missing evaluation metadata');
  if (Object.hasOwn(value, 'input_hash') && (typeof value.input_hash !== 'string' || !/^[a-f0-9]{64}$/.test(value.input_hash))) throw new Error('Invalid input hash');
  if (!Number.isInteger(value.sample_count) || value.sample_count < 1 || value.sample_count > 10000 || !Array.isArray(value.results) || value.results.length !== value.sample_count) throw new Error('Invalid sample count');
  function scores(metrics) {
    if (!record(metrics)) throw new Error('Missing metrics');
    for (const key of keys) {
      const v = metrics[key];
      if (typeof v !== 'number' || !Number.isFinite(v) || v < 0 || v > 1) throw new Error('Invalid metric: ' + key);
    }
  }
  scores(value.metrics);
  const seen = new Set();
  for (const row of value.results) {
    if (!record(row) || !nonblank(row.user_input)) throw new Error('Invalid question');
    if (seen.has(row.user_input)) throw new Error('Duplicate question');
    seen.add(row.user_input);
    scores(row.metrics);
  }
  for (const key of keys) {
    const mean = value.results.reduce((sum, row) => sum + row.metrics[key], 0) / value.sample_count;
    if (Math.abs(mean - value.metrics[key]) > 1e-6) throw new Error('Aggregate mismatch: ' + key);
  }
  return value;
}
