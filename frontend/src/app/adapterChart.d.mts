export type AdapterChartReport={base_model_id:string;evaluation_dataset_id:string;evaluator_id:string;evaluation_performed_by_this_module:boolean;report_sha256:string;method:string;metrics:Record<string,number>};
export function adapterGroups<T extends AdapterChartReport>(reports:readonly T[]):{key:string;label:string;reports:T[]}[];
export function adapterPoints(reports:readonly AdapterChartReport[],metric:string):{id:string;method:string;value:number|null}[];
export function timingStats(values:readonly (number|null)[]):{count:number;missing:number;median:number|null;p95:number|null;max:number|null};
