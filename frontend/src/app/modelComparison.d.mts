export type ComparisonRun={id:string;datasetVersion:string;mae:number;rmse:number|null;r2:number|null};
export type ComparisonPoint={id:string;value:number|null};
export function comparisonPoints(runs:readonly ComparisonRun[],metric:string):ComparisonPoint[];
export function signedBarScale(points:readonly ComparisonPoint[]):{zero:number;bars:{id:string;value:number|null;left:number;width:number}[]};
