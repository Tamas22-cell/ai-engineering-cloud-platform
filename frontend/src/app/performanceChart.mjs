export const loadRuns = Object.freeze([
  Object.freeze({name:'Baseline',minutes:3,vus:50,requests:8244,throughput:45.56,p95:6.31,p99:171.28,p95Limit:500,p99Limit:1000,failures:0}),
  Object.freeze({name:'Stress',minutes:5,vus:200,requests:55785,throughput:185.45,p95:1150,p99:1380,p95Limit:1500,p99Limit:3000,failures:0}),
]);
export function loadComparison(runs,metric) {
  if (!['requests','throughput','p95','p99','vus'].includes(metric)) throw new Error('Unsupported metric');
  const limitKey=metric==='p95'?'p95Limit':metric==='p99'?'p99Limit':null;
  const max=Math.max(1,...runs.flatMap(run=>[run[metric],limitKey?run[limitKey]:0]));
  return runs.map(run=>({name:run.name,value:run[metric],percent:run[metric]/max*100,target:limitKey?run[limitKey]:null,targetPercent:limitKey?run[limitKey]/max*100:null}));
}
export function thresholdChecks(runs) {
  return runs.flatMap(r=>['p95','p99'].map(metric=>({name:r.name,metric,passed:r[metric]<=r[metric+'Limit']})));
}
