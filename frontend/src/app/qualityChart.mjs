export const thresholds = Object.freeze({recall_at_k: .80, mrr_at_k: .70, faithfulness: .85, context_precision: .75, context_recall: .80});
export function qualityRows(report) {
  if (!report || typeof report !== 'object' || !Array.isArray(report.metrics)) throw new Error('Expected a quality-gate JSON report with a metrics array.');
  const seen = new Map();
  for (const row of report.metrics) {
    if (!row || typeof row.metric !== 'string' || !Object.hasOwn(thresholds, row.metric) || seen.has(row.metric)) throw new Error('Unknown or duplicate metric.');
    if (row.value !== null && (typeof row.value !== 'number' || !Number.isFinite(row.value) || row.value < 0 || row.value > 1)) throw new Error('Metric value must be null or a number between 0 and 1.');
    seen.set(row.metric, row.value);
  }
  return Object.entries(thresholds).map(([metric, threshold]) => {
    const value = seen.get(metric) ?? null;
    return {metric, threshold, value, status: value === null ? 'missing' : value >= threshold ? 'pass' : 'fail'};
  });
}
