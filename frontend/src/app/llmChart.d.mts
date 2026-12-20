export type LlmMetric='throughput'|'p50'|'p95'|'p99'|'ttft'|'speedup'|'efficiency'|'errors';
export type LlmResult={concurrency:number;throughput_tokens_per_second:number;latency_p50:number|null;latency_p95:number|null;latency_p99:number|null;average_ttft_ms:number|null;error_rate_percent:number};
export const metrics: Readonly<Record<LlmMetric,string>>;
export function benchmarkPoints(results:readonly LlmResult[],metric:LlmMetric):{concurrency:number;value:number|null}[];
