export type EvaluationReport<K extends string> = {
  engine: string;
  engine_version: string;
  judge_model: string;
  sample_count: number;
  metrics: Record<K, number>;
  results: { user_input: string; metrics: Record<K, number> }[];
};
export function parseEvaluationReport<K extends string>(value: unknown, engine: string, keys: readonly K[]): EvaluationReport<K>;
