export function auditCounts(events:readonly {event_type:string}[]):{label:string;count:number}[];
export function auditFilter<T extends {event_type:string}>(events:readonly T[],category:string,query:string):T[];
