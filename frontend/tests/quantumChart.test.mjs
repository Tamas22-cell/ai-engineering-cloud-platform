import test from 'node:test';
import assert from 'node:assert/strict';
import {quantumSeries} from '../src/app/quantumChart.mjs';
test('valid counts produce observed probabilities',()=>{const r=quantumSeries('simulate',{shots:100,counts:{'00':49,'11':51},correlation_rate:1});assert.equal(r[0].points[0].value,.49);assert.equal(r[0].points[1].value,.51);});
test('inconsistent counts do not fabricate probabilities',()=>{assert.equal(quantumSeries('simulate',{shots:100,counts:{'00':20}}).length,0);});
test('negative VQE energies remain signed',()=>{assert.deepEqual(quantumSeries('vqe',{ground_state_energy:-1.4,exact_energy:-1.42})[0].points.map(p=>p.value),[-1.4,-1.42]);});
test('invalid probabilities and missing metrics are omitted',()=>{assert.deepEqual(quantumSeries('teleportation',{fidelity:1.2}),[]);assert.deepEqual(quantumSeries('portfolio',{selection_probability:null}),[]);});
test('classical QAOA baseline and training loss use their own scales',()=>{assert.equal(quantumSeries('qaoa',{cut_value:2,classical_baseline:{cut_value:2}})[0].points.length,2);assert.equal(quantumSeries('qml',{initial_loss:2,final_loss:.1,test_accuracy:.75}).length,2);});

test('QAOA chart distinguishes statevector selection from hardware sampling',()=>{const groups=quantumSeries('qaoa',{cut_value:2,expected_cut:1.5,optimal_state_probability:.75});assert.equal(groups[0].points[0].label,'Most probable state cut');assert.equal(groups[1].points[0].value,.75);});
