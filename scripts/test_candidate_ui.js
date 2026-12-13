'use strict';
// Evaluate the actual pure helper/import functions in an isolated context.
// No browser session, backend network, database, or live content is used.
const {readFileSync}=require('node:fs');
const vm=require('node:vm');
const assert=require('node:assert/strict');
const source=readFileSync(require('node:path').join(__dirname,'../static/app.js'),'utf8');
const block=source.slice(source.indexOf('function candidateRows('),source.indexOf('async function indexRag('));
const calls=[],alerts=[];
let files=[];
const button={disabled:false};
const ctx=vm.createContext({L:(en)=>en,alert:x=>alerts.push(x),render:()=>{},document:{getElementById:id=>id==='candidateUpload'?button:{files}},api:async(path,method,body)=>{assert.equal(path,'/admin/import/candidates');assert.equal(method,'POST');assert.ok(body.candidates.length<=50);calls.push(body.candidates.length);return {inserted:body.candidates.length};}});
vm.runInContext(block,ctx);
const plain=JSON.stringify;
assert.equal(plain(ctx.candidateStems({question:'Synthetic stem',raw_bilingual_question:'Synthetic stem\nचाचणी प्रश्न'})),plain({en:'Synthetic stem',mr:'चाचणी प्रश्न'}));
assert.equal(plain(ctx.candidateStems({question:'चाचणी प्रश्न'})),plain({en:'',mr:'चाचणी प्रश्न'}));
assert.equal(plain(ctx.candidateStems({question:'Synthetic stem',raw_bilingual_question:'unstructured text'})),plain({en:'Synthetic stem',mr:''}));
assert.equal(ctx.candidateRows([{question:'a'}]).length,1);
assert.equal(ctx.candidateRows({candidates:[{question:'a'}]}).length,1);
assert.throws(()=>ctx.candidateRows({other:[]}));
(async()=>{
 const file=x=>({size:100,text:async()=>JSON.stringify(x)});
 files=[file({candidates:Array.from({length:50},()=>({question:'synthetic'}))}),file([{question:'synthetic'}])];
 await ctx.uploadCandidates();assert.deepEqual(calls,[50,1]);assert.equal(button.disabled,false);
 files=[file([{question:'synthetic'}]),file({bad:[]})];
 await ctx.uploadCandidates();assert.deepEqual(calls,[50,1]);assert.equal(button.disabled,false);
 console.log('Candidate UI: bilingual fields, legacy arrays, wrapped batches, chunked import and pre-validation PASS');
})().catch(e=>{console.error(e);process.exitCode=1});
