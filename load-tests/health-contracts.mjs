// Shared k6/Node health contract. HTTP 200 alone does not establish health.
export function healthMatches(response, probe) {
    if (!response || response.status !== 200) return false;
    try {
        const data = response.json();
        if (probe === 'live') return data?.status === 'ok';
        if (probe === 'ready') return data?.status === 'ready' && data?.database === 'connected';
        if (probe === 'redis') return data?.redis === 'connected';
        return false;
    } catch {
        return false;
    }
}
