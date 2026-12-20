export type DriftField='faithfulness'|'answer_relevancy'|'hallucination_rate'|'latency_ms'|'throughput';
export const driftFields:DriftField[];
export function parseDriftMetrics(values:Partial<Record<DriftField,string>>):Record<DriftField,number>;
