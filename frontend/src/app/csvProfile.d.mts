export type CsvProfile = {name:string; rows:number; columns:{name:string; missing:number; unique:number; examples:string[]}[]; duplicateRows:number; error?:string};
export function parseCsv(input:string):string[][];
export function profileCsv(input:string,name:string):CsvProfile;
