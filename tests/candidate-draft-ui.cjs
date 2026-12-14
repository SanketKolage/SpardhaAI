// Run: node tests/candidate-draft-ui.cjs
// Pure regression checks: no network, database, or real PYQ text.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(require('node:path').join(__dirname, '../static/app.js'), 'utf8');
const start = source.indexOf('function candidateExplanations(');
const end = source.indexOf('async function prepareCandidate(', start);
assert.ok(start >= 0 && end > start);
const sandbox={}; vm.createContext(sandbox); vm.runInContext(source.slice(start,end),sandbox);
const {candidateExam,candidateExplanations}=sandbox;
for (const [source, expected] of [
 ['MPSC Group B 2026 Prelim','Group B'],
 ['MPSC Group-C exam','Group C'],
 ['MPSC Group B and C combined','Group B/C'],
 ['MPSC Group B/C combined','Group B/C'],
 ['MPSC other unknown exam','All MPSC'],
 ['District Talathi paper','Talathi']
]) assert.equal(candidateExam({source}), expected);
assert.equal(candidateExam({source:'MPSC',evidence:{exam:'Talathi'}}),'Talathi');
const note='Mirror key; Original explanation draft (review needed): EN: Sample arithmetic reasoning. MR: नमुना गणिताचे स्पष्टीकरण.';
const v=candidateExplanations({note}); assert.equal(v.en,'Sample arithmetic reasoning.'); assert.equal(v.mr,'नमुना गणिताचे स्पष्टीकरण.');
for(const invalid of ['old OCR note','Original explanation draft (review needed): EN: Valid reason length. MR: No Marathi content','Original explanation draft (review needed): EN: 1 MR: नमुना गणिताचे स्पष्टीकरण.']){
 const v=candidateExplanations({note:invalid}); assert.equal(v.en,''); assert.equal(v.mr,'');
}
assert.ok(source.includes('f.elements.explanation_en.value=explanation.en'));
assert.ok(source.includes('f.elements.explanation_mr.value=explanation.mr'));
console.log('Candidate draft UI tests passed.');
