export function proxyAgentMetrics(authorization: string | null, backend: string, request: typeof fetch): Promise<{status: number; body: unknown}>;
