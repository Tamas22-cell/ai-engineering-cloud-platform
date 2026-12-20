/** Informational rolling-window RAG budget, not a provider quota. */
export function budgetSummary(report, input, threshold) {
  const budget = typeof input === 'string' && input.trim() ? Number(input) : NaN;
  if (!Number.isFinite(budget) || budget < 0.01 || budget > 1000000 ||
      !Number.isInteger(threshold) || threshold < 1 || threshold > 100) {
    return { status: 'invalid', utilization: null, remaining: null };
  }
  const raw = report.estimated_cost_usd;
  const cost = typeof raw === 'string' && raw.trim() ? Number(raw) : NaN;
  if (!Number.isFinite(cost) || cost < 0 || !Number.isInteger(report.requests) ||
      report.requests < 0 || report.priced_requests !== report.requests ||
      (report.requests === 0 && cost !== 0)) {
    return { status: 'unavailable', utilization: null, remaining: null };
  }
  const utilization = cost / budget * 100;
  if (!Number.isFinite(utilization)) return { status: 'unavailable', utilization: null, remaining: null };
  return {
    status: cost >= budget ? 'exceeded' : utilization + 1e-10 >= threshold ? 'warning' : 'ok',
    utilization,
    remaining: Math.max(0, budget - cost),
  };
}
