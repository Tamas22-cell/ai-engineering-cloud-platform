export type LoadRun={name:string;minutes:number;vus:number;requests:number;throughput:number;p95:number;p99:number;p95Limit:number;p99Limit:number;failures:number};
export type LoadMetric='requests'|'throughput'|'p95'|'p99'|'vus';
export const loadRuns: readonly Readonly<LoadRun>[];
export function loadComparison(runs: readonly LoadRun[],metric:LoadMetric):{name:string;value:number;percent:number;target:number|null;targetPercent:number|null}[];
export function thresholdChecks(runs:readonly LoadRun[]):{name:string;metric:string;passed:boolean}[];
