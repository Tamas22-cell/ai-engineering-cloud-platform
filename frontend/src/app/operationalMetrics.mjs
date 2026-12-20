/** Browser probe summary. P95 uses nearest rank; failures remain in latency samples. */
export function summarizeSamples(samples) {
  const count = samples.length;
  const failures = samples.filter(sample => !sample.ok).length;
  if (!count) return { count, failures, average: null, p95: null, errorRate: null };
  const sorted = samples.map(sample => sample.ms).sort((a, b) => a - b);
  return {
    count, failures,
    average: Math.round(sorted.reduce((sum, value) => sum + value, 0) / count),
    p95: sorted[Math.ceil(0.95 * count) - 1],
    errorRate: failures / count * 100,
  };
}

/** Relative to measured concurrency-one throughput, not GPU utilization. */
export function scalingMetrics(throughput, baseline, concurrency) {
  if (![throughput, baseline, concurrency].every(Number.isFinite) || throughput < 0 || baseline <= 0 || concurrency < 1) {
    return { speedup: null, efficiency: null };
  }
  const speedup = throughput / baseline;
  return { speedup, efficiency: speedup / concurrency * 100 };
}
