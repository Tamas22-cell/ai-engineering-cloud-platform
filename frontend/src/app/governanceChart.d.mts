export function approvalBreakdown(records:readonly {status:string;expires_at:string;consumed_at?:string|null}[],now:number):{label:string;count:number}[];
export function fixtureBreakdown(results:readonly {passed:boolean}[]):{label:string;count:number}[];
export function promptVersionPoints(versions:readonly {version:number;template:string;is_active:boolean}[]):{version:number;characters:number;active:boolean}[];
