export function monitoringCards(metrics: { total_runs: number; successful_runs: number; failed_runs: number; success_rate: number; average_duration_ms: number } | null): [string, string | number][];
