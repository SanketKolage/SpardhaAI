'use strict';
// A DOM-free round trip through presentation helpers, using synthetic data only.
const fs=require('node:fs'), vm=require('node:vm'), assert=require('node:assert/strict');
const calls=[];
const context={console,Intl,Date,Math,document:{addEventListener(){},getElementById(){return {}}},app:{innerHTML:''},
 S:{page:'dashboard',lang:'en',me:{name:'<Student>',is_admin:false},error:''},NATIVE_STUDY:false,
 L:(en,mr)=>context.S.lang==='mr'?mr:en,t:(k)=>k,T:{en:{}},E:(x)=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;').replaceAll("'","&#39;"),langBtns:()=>'<button class="lang">EN</button>',
 frame:(html)=>{context.app.innerHTML=html},loadStudyHome:()=>calls.push('home'),coachSubjectLabel:x=>x,
 api:async path=>({'/analytics':{attempted:15,correct:12,accuracy:80,mock_completed:1,daily:{},subjects:{Polity:{attempted:15,correct:12}}},'/plan':[{id:1,title:'History',done:false,minutes:30}],'/content/status':{source_matched_questions:110}})[path]};
vm.createContext(context);vm.runInContext(fs.readFileSync('static/studio.js','utf8'),context);
(async()=>{
 await context.studioDashboard(); assert(context.app.innerHTML.includes('&lt;Student&gt;'));assert(context.app.innerHTML.includes('80%'));assert(context.app.innerHTML.includes('110'));assert(context.app.innerHTML.includes('History'));assert.deepEqual(calls,['home']);
 assert.equal(typeof context.studioOwnerSetup().catch,'function');
 context.studioFrame('<h1>Student page</h1>');assert(!context.app.innerHTML.includes('Beta'));assert(!context.app.innerHTML.includes("go('admin')"));assert(context.app.innerHTML.includes('workspaceSearch'));
 context.S.me.is_admin=true;context.studioFrame('Admin page');assert(context.app.innerHTML.includes("go('admin')"));
 context.S.me.is_admin=false;context.studioStudentPlans({plan:'free'});assert(context.app.innerHTML.includes('Coming soon'));assert(!context.app.innerHTML.includes('startCheckout'));assert(!context.app.innerHTML.includes('startRecurring'));
 context.studioAuthShell('<form>Sign in</form>');assert(!context.app.innerHTML.includes('class="lang"'));assert(!context.app.innerHTML.includes('Free beta.'));
 context.S.lang='mr';context.studioAuthShell('<form>प्रवेश करा</form>');assert(context.app.innerHTML.includes('तुमचे ध्येय'));
 console.log('Studio UI helpers: dashboard data, escaped profile, role-based navigation, student plans and bilingual auth PASS');
})().catch(e=>{console.error(e);process.exitCode=1});
