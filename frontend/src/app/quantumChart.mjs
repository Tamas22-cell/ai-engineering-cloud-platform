export function quantumSeries(id,result){
 const finite=(v)=>typeof v==='number'&&Number.isFinite(v);
 const group=(title,unit,entries,kind='value')=>({title,unit,kind,points:entries.filter(([,v])=>finite(v)&&(kind!=='probability'||v>=0&&v<=1)).map(([label,value])=>({label,value}))});
 if(!result||typeof result!=='object')return [];
 let groups=[];
 if(id==='simulate'||id==='noise'){
  const counts=result.counts;
  if(counts&&typeof counts==='object'&&!Array.isArray(counts)){
   const entries=Object.entries(counts).filter(([state,n])=>/^[01]+$/.test(state)&&Number.isSafeInteger(n)&&n>=0);
   const total=entries.reduce((s,[,n])=>s+n,0);
   if(total>0&&entries.length===Object.keys(counts).length&&total===result.shots)groups.push(group('Measured state probability','%',entries.sort().map(([s,n])=>['|'+s+'⟩',n/total]),'probability'));
  }
  groups.push(group('Correlation and error','%',[['Correlation',result.correlation_rate],['Observed error',result.observed_error_rate],['Ideal correlation',result.ideal_correlation_rate]],'probability'));
 }else if(id==='portfolio'){
  groups.push(group('Selection probabilities','%',[['Selected state',result.selection_probability],['Feasible states',result.feasible_probability]],'probability'));
 }else if(id==='qaoa'){
  groups.push(group('Cut objective','edges',[['Most probable state cut',result.cut_value],['Expected cut',result.expected_cut],['Classical optimum',result.classical_baseline?.cut_value]]));
  groups.push(group('Optimal-state probability','%',[['Optimal states',result.optimal_state_probability]],'probability'));
 }else if(id==='vqe'){
  groups.push(group('Energy comparison','energy units',[['VQE estimate',result.ground_state_energy],['Exact ground state',result.exact_energy]]));
 }else if(id==='qml'){
  groups.push(group('Training loss','MSE',[['Initial loss',result.initial_loss],['Final loss',result.final_loss]]),group('Synthetic test accuracy','%',[['Accuracy',result.test_accuracy]],'probability'));
 }else if(id==='teleportation'){
  groups.push(group('State fidelity','%',[['Receiver fidelity',result.fidelity]],'probability'));
 }
 return groups.filter(g=>g.points.length);
}
