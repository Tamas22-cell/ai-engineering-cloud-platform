export function summarizeSamples(samples: readonly { ms: number; ok: boolean }[]): { count: number; failures: number; average: number | null; p95: number | null; errorRate: number | null };
export function scalingMetrics(throughput: number, baseline: number, concurrency: number): { speedup: number | null; efficiency: number | null };
