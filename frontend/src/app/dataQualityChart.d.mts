export type DataProfile={rows:number;duplicateRows:number;columns:readonly {name:string;missing:number;unique:number}[]};
export type DataMetric='missing'|'complete'|'unique';
export function columnQuality(profile:DataProfile,metric:DataMetric,order?:'worst'|'source'):{name:string;value:number|null;missing:number;unique:number}[];
export function qualitySummary(profile:DataProfile):{total:number;missing:number;completeness:number|null;duplicateRate:number|null};
