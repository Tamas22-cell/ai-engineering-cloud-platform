export const thresholds: Readonly<Record<string, number>>;
export type QualityRow = {metric: string; threshold: number; value: number | null; status: 'missing' | 'pass' | 'fail'};
export function qualityRows(report: unknown): QualityRow[];
