/** Keep existing agent endpoints and payload contracts explicit. */
const endpoints = Object.freeze({
  demo: '/agents/chat', llm: '/agents/llm-chat', tools: '/agents/tool-chat',
  unified: '/agent/invoke', workflow: '/agents/workflow',
});
export function agentEndpoint(mode) {
  if (!Object.hasOwn(endpoints, mode)) throw new Error('Unsupported agent mode');
  return endpoints[mode];
}
export function agentPayload(path, message, threadId) {
  if (!Object.values(endpoints).includes(path)) throw new Error('Unsupported agent endpoint');
  const text = message.trim();
  return path === endpoints.workflow
    ? { task: text, ...(threadId ? { thread_id: threadId } : {}) }
    : { message: text };
}
export function agentReply(result) {
  const tools = Array.isArray(result.tools_used) ? result.tools_used.filter(t => typeof t === 'string' && t.trim()) : [];
  return (result.thread_id ? 'Workflow ID: ' + result.thread_id + '\n\n' : '')
    + (result.response || 'Empty response.')
    + (tools.length ? '\n\nTools used: ' + tools.join(', ') : '');
}
