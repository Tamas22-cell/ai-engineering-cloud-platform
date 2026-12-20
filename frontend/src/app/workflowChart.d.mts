export type WorkflowChartRun={id:string;created_at:string;status:string;step_timings:Record<string,number>};
export function workflowStagePoints(runs:readonly WorkflowChartRun[],limit:number,status?:string):{stages:string[];rows:{id:string;at:string;status:string;values:(number|null)[]}[]};
