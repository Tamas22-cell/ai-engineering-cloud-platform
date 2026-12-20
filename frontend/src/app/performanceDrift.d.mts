export type PerformanceReport={model:string;engine:string;timestamp:string;results:{concurrency:number;requests:number;successful:number;failed:number;latency_ms:number|null;throughput:number|null}[]};
export function parsePerformanceReport(value:unknown):PerformanceReport;
export function comparePerformanceReports(baseline:PerformanceReport,current:PerformanceReport,concurrency:number):{metrics:{label:string;baseline:number;current:number;degradation:number;threshold:number;status:string}[];status:string;score:number};
