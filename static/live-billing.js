/* Live purchases are separate from test history. No client-side entitlement changes. */
function liveSubscription(b,h,r){
 const notice=b.checkout_available?L('Choose a prepaid 30-day pass. No automatic renewal.','३० दिवसांचा सशुल्क प्रवेश निवडा. स्वयंचलित नूतनीकरण नाही.'):L('Live checkout is not available yet. Free study remains available.','प्रत्यक्ष देयक अद्याप उपलब्ध नाही. मोफत अभ्यास उपलब्ध आहे.');
 const prices=[['Free',0,'free',20,2,5],['Premium',149,'premium',60,5,30],['Pro',299,'pro',100,15,80]];
 frame(`<h1>${L('Choose your learning plan','अभ्यास योजना निवडा')}</h1><p class="sub">${notice}</p><p><a href="/policies" target="_blank" rel="noopener">${L('Service, payment, refund and privacy policies','सेवा, देयक, परतावा व गोपनीयता धोरण')}</a></p>
 <div class="notice">${L('A new paid period starts after existing paid access. Question availability depends on your selected exam and verified bank.','नवीन सशुल्क कालावधी चालू सशुल्क प्रवेश संपल्यानंतर सुरू होतो. प्रश्नांची उपलब्धता परीक्षा व पडताळलेल्या प्रश्नसंचावर अवलंबून आहे.')}</div>
 ${!b.email_verified?`<p>${L('Verify your account email before purchasing.','खरेदीपूर्वी ईमेल पडताळा.')} <button class="btn ghost small" onclick="go('settings')">${L('Account settings','खाते सेटिंग्ज')}</button></p>`:''}
 <label class="task"><input type="checkbox" id="liveTerms" onchange="document.querySelectorAll('.liveBuy').forEach(x=>x.disabled=!this.checked || !${b.checkout_available})"> ${L('I accept the current service, payment, refund and privacy policies.','मी सध्याची सेवा, देयक, परतावा व गोपनीयता धोरणे स्वीकारतो.')}</label>
 <div class="pricing">${prices.map(([name,price,slug,count,mocks,tutor])=>`<div class="card price-card"><h2>${name}</h2><div class="price">₹${price}<small> / ${L('30 days','३० दिवस')}</small></div><ul><li>${L('Up to','कमाल')} ${count} ${L('questions per session','प्रति सत्र प्रश्न')}</li><li>${mocks} ${L('mocks per day','दररोज सराव परीक्षा')}</li><li>${tutor} ${L('tutor requests/day','दररोज शिक्षक प्रश्न')}</li></ul>${price?`<button class="btn liveBuy" disabled onclick="liveCheckout('${slug}','${E(b.policy_version)}')">${L('Buy 30-day access','३० दिवसांचा प्रवेश खरेदी करा')}</button>`:`<button class="btn ghost" onclick="go('dashboard')">${L('Free access','मोफत प्रवेश')}</button>`}</div>`).join('')}</div>
 <p class="muted">${L('Current plan','सध्याची योजना')}: ${E(b.plan)} ${b.active?' · '+E(b.expires_at):''}</p><div class="card"><h2>${L('Live payment history','प्रत्यक्ष देयक इतिहास')}</h2>${h.filter(x=>x.mode==='live').map(x=>`<div class="task"><div><strong>${E(x.plan)} · ₹${x.amount/100} · ${E(x.state)}</strong><p class="muted">${E(x.order_id)}${x.payment_id?' · '+E(x.payment_id):''}</p>${x.access_from?`<p>${L('Access','प्रवेश')}: ${E(x.access_from)} — ${E(x.expires_at)}</p>`:''}${x.amount_refunded?`<p>${L('Refund recorded','परतावा नोंद')}: ₹${x.amount_refunded/100}</p>`:''}</div><button class="btn ghost small" onclick="refreshLivePayment('${E(x.order_id)}')">${L('Refresh payment status','देयक स्थिती तपासा')}</button></div>`).join('')||L('No live payments yet.','अद्याप प्रत्यक्ष देयक नाही.')}</div>
${S.me?.is_admin?`<div class="card"><h2>${L('Test history (not real payments)','चाचणी इतिहास (वास्तविक देयक नाही)')}</h2>${h.filter(x=>x.mode==='test').map(x=>`<p>${E(x.plan)} · ₹${x.amount/100} · TEST ${E(x.state||(x.paid?'captured':'pending'))} <button class="btn ghost small" data-test-order="${E(x.order_id)}" onclick="refreshTestPayment(this.dataset.testOrder)">${L('Refresh test status','चाचणी स्थिती तपासा')}</button></p>`).join('')||L('No test payments.','चाचणी देयक नाही.')}${r.agreements.filter(x=>!['cancelled','expired','completed'].includes(x.status)).map(x=>`<p>${E(x.plan)} · TEST ${E(x.status)} <button class="btn ghost small" onclick="cancelRecurring('${E(x.id)}')">${L('Stop test renewal','चाचणी नूतनीकरण थांबवा')}</button></p>`).join('')}</div>`:''}
 <p id="livePaymentMessage" role="status" aria-live="polite"></p>`);
}
let liveBusy=false;
async function liveCheckout(plan,policy){
 if(liveBusy||!document.getElementById('liveTerms')?.checked)return;
 const price=plan==='premium'?149:299;
 if(!confirm(L(`Pay ₹${price} for 30 days of access? This is a REAL payment, not auto-renewing.`,`३० दिवसांच्या प्रवेशासाठी ₹${price} भरायचे? हे वास्तविक देयक आहे; स्वयंचलित नूतनीकरण नाही.`)))return;
 liveBusy=true;
 try{
  const o=await api('/billing/live/order','POST',{plan,accepted_terms:true,policy_version:policy});
  if(o.mode!=='live'||!o.key_id.startsWith('rzp_live_'))throw Error('Live checkout configuration mismatch');
  if(!window.Razorpay)await new Promise((resolve,reject)=>{let x=document.createElement('script');x.src='https://checkout.razorpay.com/v1/checkout.js';x.onload=resolve;x.onerror=reject;document.head.appendChild(x)});
  const checkout=new Razorpay({key:o.key_id,order_id:o.order_id,amount:o.amount,currency:'INR',name:'SpardhaAI',description:plan+' · 30 days · no automatic renewal',handler:async function(r){
    try{const result=await api('/billing/live/verify','POST',{order_id:o.order_id,payment_id:r.razorpay_payment_id,signature:r.razorpay_signature});
      S.me=await api('/me');
      alert(result.paid?L('Payment recorded. See access dates in history.','देयक नोंदले. प्रवेशाच्या तारखा इतिहासात पहा.'):L('Payment requires support review. Check history.','देयक तपासणी आवश्यक. इतिहास पहा.'));
    }catch(e){alert(L('Payment not yet confirmed. Do not pay again; refresh payment status in history. ','देयक अद्याप पडताळलेले नाही. पुन्हा पैसे भरू नका; इतिहासातील स्थिती तपासा. ')+e.message)}
    finally{liveBusy=false;render();}
  },modal:{ondismiss:()=>{liveBusy=false;render()}}});
  checkout.on('payment.failed',()=>{alert(L('Payment failed or was not confirmed. Check payment history before trying again.','देयक अयशस्वी किंवा अपुष्ट आहे. पुन्हा प्रयत्न करण्यापूर्वी इतिहास तपासा.'));});
  checkout.open();
 }catch(e){liveBusy=false;alert(e.message);render();}
}
async function refreshLivePayment(id){
 try{const r=await api('/billing/live/reconcile','POST',{order_id:id});S.me=await api('/me');alert(L('Recorded payment status: ','नोंदवलेली देयक स्थिती: ')+r.state);render()}catch(e){alert(e.message)}
}
async function refreshTestPayment(id){
 try{const r=await api('/billing/test/reconcile','POST',{order_id:id});S.me=await api('/me');alert(L('Confirmed test status: ','पडताळलेली चाचणी स्थिती: ')+r.state);render()}catch(e){alert(e.message)}
}
function billingLaunchPanel(){
 return `<section class="card" id="billingLaunchPanel"><h2>${L('Live payment launch readiness','प्रत्यक्ष देयक प्रारंभ तयारी')}</h2><p class="muted">${L('Checkout is separate from test billing. Merchant credentials and approval flags are set privately on the server.','प्रत्यक्ष देयक चाचणीपासून स्वतंत्र आहे. व्यापारी की व मंजुरी सर्व्हरवर खाजगीरित्या सेट करा.')}</p><button class="btn small" onclick="loadBillingLaunch()">${L('Check live payment readiness','प्रत्यक्ष देयक तयारी तपासा')}</button><button class="btn ghost small" onclick="probeLiveCredentials(this)">${L('Test live credentials (no charge)','प्रत्यक्ष की तपासा (शुल्क नाही)')}</button><p id="liveProbeResult" aria-live="polite"></p><div id="billingLaunchStats" aria-live="polite"></div><p><a href="/policies" target="_blank" rel="noopener">${L('Review public policies','सार्वजनिक धोरणे पहा')}</a></p></section>`;
}
async function probeLiveCredentials(button){
 const host=document.getElementById('liveProbeResult');button.disabled=true;host.textContent=L('Checking credentials without creating an order…','ऑर्डर न बनवता की तपासत आहे…');
 try{const r=await api('/admin/billing/live-credentials-probe','POST',{});host.textContent=r.verified?L('Live API credentials verified. No order or payment created.','प्रत्यक्ष API की पडताळल्या. ऑर्डर किंवा देयक तयार केले नाही.') : r.category;await loadBillingLaunch()}catch(e){host.textContent=e.message}finally{button.disabled=false}
}
async function loadBillingLaunch(){
 const host=document.getElementById('billingLaunchStats');host.textContent=L('Checking…','तपासत आहे…');
 try{const [r,o]=await Promise.all([api('/admin/billing/readiness'),api('/admin/billing/live-orders')]);if(!document.getElementById('billingLaunchStats'))return;
 const labels={live_mode_selected:'Live mode selected',checkout_switch:'Live checkout switch',live_credentials:'Live Razorpay credentials',test_credentials_separated:'Canonical test credentials separated',live_api_probe_verified:'Live API credential probe (read-only)',live_webhook_owner_configured:'Live webhook configured by owner',owner_launch_approved:'Owner launch approval',policies_approved:'Owner policy approval',merchant_details:'Public merchant & support details',email_delivery_configured:'Account email configuration',test_flow_owner_confirmed:'Actual Razorpay test flow confirmed',production_backup_confirmed:'Production backup/restore confirmed',persistent_database:'Persistent PostgreSQL',reviewed_content_minimum:'Reviewed bank: '+r.reviewed_questions+'/'+r.minimum_reviewed_questions};
 host.innerHTML=`<p><strong>${r.ready?L('Ready to accept live payments','प्रत्यक्ष देयकासाठी तयार'):L('Live checkout closed','प्रत्यक्ष देयक बंद')}</strong></p><p>${r.reviewed_shortfall??Math.max(0,r.minimum_reviewed_questions-r.reviewed_questions)} ${L('additional reviewed questions needed for minimum launch gate.','प्रारंभासाठी आणखी पडताळलेले प्रश्न आवश्यक.')}</p>${Object.entries(r.checks).map(([k,v])=>`<div class="task"><span>${E(labels[k]||k)}</span><strong>${v?'✓':'Pending'}</strong></div>`).join('')}<p>${L('Read-only credential check','केवळ वाचन की तपासणी')}: ${E(r.credential_probe?.category||'not_checked')} ${E(r.credential_probe?.checked_at||'')}</p><p>Webhook URL: <code>${E(r.webhook_url)}</code></p><p>Live orders: ${r.orders} · Captured: ${r.captured} · Support review: ${r.support_review}</p>${o.map(x=>`<p>${E(x.order_id)} · account ${x.user_id} · ${E(x.plan)} · ₹${x.amount/100} · ${E(x.state)}${x.payment_id?' · '+E(x.payment_id):''}</p>`).join('')}`;
 }catch(e){host.textContent=e.message;}
}
