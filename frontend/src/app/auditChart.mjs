export function auditCounts(events){
 const counts=new Map();
 for(const event of events){const key=typeof event.event_type==='string'&&event.event_type.trim()?event.event_type:'Unknown';counts.set(key,(counts.get(key)??0)+1);}
 return [...counts].map(([label,count])=>({label,count})).sort((a,b)=>b.count-a.count||a.label.localeCompare(b.label));
}
export function auditFilter(events,category,query){
 const q=query.trim().toLowerCase();
 return events.filter(e=>(category==='all'||e.event_type===category)&&(!q||String(e.event_type??'').toLowerCase().includes(q)));
}
