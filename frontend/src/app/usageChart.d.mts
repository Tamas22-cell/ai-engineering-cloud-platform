export type UsageDay = {date:string; requests:number; tokens:number; priced_requests:number; estimated_cost_usd:string};
export type UsageMetric = 'requests'|'tokens'|'cost'|'coverage';
export function dailyUsagePoints(rows: readonly UsageDay[], metric: UsageMetric): {date:string;value:number|null}[];
