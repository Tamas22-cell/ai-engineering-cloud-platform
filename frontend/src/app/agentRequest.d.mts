export function agentEndpoint(mode: string): string;
export function agentPayload(path: string, message: string, threadId: string | null): { message: string } | { task: string; thread_id?: string };
export function agentReply(result: { response?: string; thread_id?: string; tools_used?: string[] }): string;
