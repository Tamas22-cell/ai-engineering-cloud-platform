export function ragStageSummary(timings?:Record<string,number>):{rows:{label:string;ms:number|null;share:number|null}[];total:number|null;measured:number;slowest:string[]};
export function tokenBreakdown(usage?:{input_tokens?:number;output_tokens?:number;total_tokens?:number}):{input:number|null;output:number|null;total:number|null;consistent:boolean|null};
