export type Finding = {id:string;category:string};
export function scanPrompt(text:string): Finding[];
export const fixtures: {name:string;text:string;expected:string[]}[];
export function runFixtures(): {name:string;expected:string[];actual:string[];passed:boolean}[];
