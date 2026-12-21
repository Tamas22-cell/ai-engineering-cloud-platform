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
