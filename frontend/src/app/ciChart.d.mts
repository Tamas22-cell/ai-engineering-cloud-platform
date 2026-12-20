export type CiChartRun={status:string;conclusion:string|null;event?:string;head_branch?:string};
export function ciSummary(runs:readonly CiChartRun[]):{success:number;failure:number;pending:number;other:number;total:number;completed:number;successRate:number|null};
export function ciFilter<T extends CiChartRun>(runs:readonly T[],event:string,branch:string):T[];
