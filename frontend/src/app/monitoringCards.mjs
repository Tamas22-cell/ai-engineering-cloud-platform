/** Unavailable is distinct from a measured zero. */
export function monitoringCards(metrics) {
  return [
    ['Total runs', metrics?.total_runs ?? '—'],
    ['Successful', metrics?.successful_runs ?? '—'],
    ['Failed', metrics?.failed_runs ?? '—'],
    ['Success rate', metrics ? metrics.total_runs > 0 ? metrics.success_rate + '%' : '—' : '—'],
    ['Average latency', metrics ? metrics.total_runs > 0 ? metrics.average_duration_ms + ' ms' : '—' : '—'],
  ];
}


/** Reject malformed or inconsistent telemetry instead of displaying invented health. */
export function parseMonitoringMetrics(value) {
  const count = n => Number.isSafeInteger(n) && n >= 0;
  const nonnegative = n => typeof n === 'number' && Number.isFinite(n) && n >= 0;
  if (!value || typeof value !== 'object' ||
      !count(value.total_runs) || value.total_runs > 1000 ||
      !count(value.successful_runs) || !count(value.failed_runs) ||
      value.successful_runs + value.failed_runs !== value.total_runs ||
      !nonnegative(value.success_rate) || value.success_rate > 100 ||
      !nonnegative(value.average_duration_ms) ||
      !Array.isArray(value.recent_runs) ||
      value.recent_runs.length !== Math.min(value.total_runs, 20)) {
    throw new Error('Invalid agent monitoring evidence');
  }
  const expectedRate = value.total_runs ? 100 * value.successful_runs / value.total_runs : 0;
  if (Math.abs(value.success_rate - expectedRate) > 0.005000001 ||
      (!value.total_runs && value.average_duration_ms !== 0)) {
    throw new Error('Inconsistent agent monitoring summary');
  }
  for (const run of value.recent_runs) {
    if (!run || !nonnegative(run.timestamp) || run.timestamp > 8.64e12 ||
        !nonnegative(run.duration_ms) || typeof run.success !== 'boolean' ||
        !Array.isArray(run.tools_used) ||
        run.tools_used.some(name => typeof name !== 'string' || !name.trim())) {
      throw new Error('Invalid recent agent run');
    }
  }
  const recentSuccess = value.recent_runs.filter(run => run.success).length;
  if (recentSuccess > value.successful_runs ||
      value.recent_runs.length - recentSuccess > value.failed_runs) {
    throw new Error('Inconsistent recent agent outcomes');
  }
  return value;
}
