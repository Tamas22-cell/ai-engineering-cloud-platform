export type DependencySample={at:string;ms:number;ok:boolean;redis?:string;langfuse?:string};
export function appendDependencySample(history:readonly DependencySample[],sample:DependencySample,limit?:number):DependencySample[];
export function dependencySummary(history:readonly DependencySample[]):{total:number;successful:number;failed:number;redisConnected:number;langfuseConfigured:number;p95:number|null};
export function parseIntegrationHealth(value:unknown):{redis:'connected'|'disconnected';langfuse:'configured'|'not_configured'};
