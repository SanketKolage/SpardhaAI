/* Live purchases are separate from test history. No client-side entitlement changes. */
function liveSubscription(b,h,r){
 const notice=b.checkout_available?L('Monthly subscription. It renews automatically until you cancel.','मासिक सदस्यता. तुम्ही रद्द करेपर्यंत आपोआप नूतनीकरण होईल.'):L('Live subscriptions are not available yet. Free study remains available.','प्रत्यक्ष सदस्यता अद्याप उपलब्ध नाही. मोफत अभ्यास उपलब्ध आहे.');
 const prices=[['Free',0,'free',20,2,5],['Premium',149,'premium',60,5,30],['Pro',299,'pro',100,15,80]];
 frame(`<h1>${L('Choose your learning plan','अभ्यास योजना निवडा')}</h1><p class="sub">${notice}</p><p><a href="/policies" target="_blank" rel="noopener">${L('Service, payment, refund and privacy policies','सेवा, देयक, परतावा व गोपनीयता धोरण')}</a></p>
 <div class="notice">${L('Your subscription renews monthly at the plan price until canceled. Cancel any time to stop future renewals; access remains through the paid period. Question availability depends on your selected exam and verified bank.','रद्द करेपर्यंत योजनेच्या किमतीत मासिक नूतनीकरण होईल. पुढील नूतनीकरण थांबवण्यासाठी कधीही रद्द करा; सशुल्क कालावधी संपेपर्यंत प्रवेश राहील. प्रश्नांची उपलब्धता परीक्षा व पडताळलेल्या प्रश्नसंचावर अवलंबून आहे.')}</div>
 ${!b.email_verified?`<p>${L('Verify your account email before purchasing.','खरेदीपूर्वी ईमेल पडताळा.')} <button class="btn ghost small" onclick="go('settings')">${L('Account settings','खाते सेटिंग्ज')}</button></p>`:''}
 <label class="task"><input type="checkbox" id="liveTerms" onchange="document.querySelectorAll('.liveBuy').forEach(x=>x.disabled=!this.checked || !${b.checkout_available})"> ${L('I accept the current service, payment, refund and privacy policies and authorize monthly automatic renewal until canceled.','मी सध्याची सेवा, देयक, परतावा व गोपनीयता धोरणे स्वीकारतो आणि रद्द करेपर्यंत मासिक स्वयंचलित नूतनीकरणास मान्यता देतो.')}</label>
 <div class="pricing">${prices.map(([name,price,slug,count,mocks,tutor])=>`<div class="card price-card"><h2>${name}</h2><div class="price">₹${price}<small> / ${L('month','महिना')}</small></div><ul><li>${L('Up to','कमाल')} ${count} ${L('questions per session','प्रति सत्र प्रश्न')}</li><li>${mocks} ${L('mocks per day','दररोज सराव परीक्षा')}</li><li>${tutor} ${L('tutor requests/day','दररोज शिक्षक प्रश्न')}</li></ul>${price?`<button class="btn liveBuy" disabled onclick="liveSubscribe('${slug}','${E(b.policy_version)}')">${L('Subscribe monthly','मासिक सदस्यता घ्या')}</button>`:`<button class="btn ghost" onclick="go('dashboard')">${L('Free access','मोफत प्रवेश')}</button>`}</div>`).join('')}</div>
 <p class="muted">${L('Current plan','सध्याची योजना')}: ${E(b.plan)} ${b.active?' · '+E(b.expires_at):''}</p><div class="card"><h2>${L('Monthly subscriptions','मासिक सदस्यता')}</h2>${(r.agreements||[]).map(x=>`<div class="task"><div><strong>${E(x.plan)} · ${E(x.status)}</strong><p class="muted">${x.access_until?L('Paid through','सशुल्क प्रवेश'):''} ${E(x.access_until||'')} ${x.cancel_at_period_end?'· '+L('Renewal canceled','नूतनीकरण रद्द केले'):''}</p></div>${!x.cancel_at_period_end&&!['cancelled','completed','expired'].includes(x.status)?`<button class="btn ghost small" onclick="cancelLiveRecurring('${E(x.id)}')">${L('Cancel renewal','नूतनीकरण रद्द करा')}</button>`:''}</div>`).join('')||L('No subscriptions yet.','अद्याप सदस्यता नाही.')}${(r.charges||[]).map(x=>`<p class="muted">${L('Charge','शुल्क')} ₹${x.amount/100} · ${E(x.payment_id)} · ${L('Paid through','सशुल्क प्रवेश')} ${E(x.access_until)}</p>`).join('')}</div>
${S.me?.is_admin?`<div class="card"><h2>${L('Test history (not real payments)','चाचणी इतिहास (वास्तविक देयक नाही)')}</h2>${h.filter(x=>x.mode==='test').map(x=>`<p>${E(x.plan)} · ₹${x.amount/100} · TEST ${E(x.state||(x.paid?'captured':'pending'))} <button class="btn ghost small" data-test-order="${E(x.order_id)}" onclick="refreshTestPayment(this.dataset.testOrder)">${L('Refresh test status','चाचणी स्थिती तपासा')}</button></p>`).join('')||L('No test payments.','चाचणी देयक नाही.')}${r.agreements.filter(x=>!['cancelled','expired','completed'].includes(x.status)).map(x=>`<p>${E(x.plan)} · TEST ${E(x.status)} <button class="btn ghost small" onclick="cancelRecurring('${E(x.id)}')">${L('Stop test renewal','चाचणी नूतनीकरण थांबवा')}</button></p>`).join('')}</div>`:''}
 <p id="livePaymentMessage" role="status" aria-live="polite"></p>`);
}
let liveBusy=false;
async function liveSubscribe(plan,policy){
 if(liveBusy||!document.getElementById('liveTerms')?.checked)return;
 const price=plan==='premium'?149:299;
 if(!confirm(L(`Subscribe for ₹${price} per month? Razorpay will automatically renew this subscription monthly until you cancel. This authorizes real recurring charges.`,`₹${price} प्रतिमहिना सदस्यता घ्यायची? रद्द करेपर्यंत Razorpay मासिक नूतनीकरण करेल. यामुळे वास्तविक आवर्ती शुल्कास मान्यता मिळते.`)))return;
 liveBusy=true;
 try{
  const o=await api('/billing/live/recurring','POST',{plan,accepted_terms:true,policy_version:policy});
  if(o.mode!=='live'||!o.key_id.startsWith('rzp_live_')||!o.subscription_id.startsWith('sub_'))throw Error('Live subscription configuration mismatch');
  if(!window.Razorpay)await new Promise((resolve,reject)=>{let x=document.createElement('script');x.src='https://checkout.razorpay.com/v1/checkout.js';x.onload=resolve;x.onerror=reject;document.head.appendChild(x)});
  const checkout=new Razorpay({key:o.key_id,subscription_id:o.subscription_id,name:'Mentrix',description:plan+' · monthly auto-renewal until canceled',handler:async function(r){
    try{const result=await api('/billing/live/recurring/verify','POST',{subscription_id:r.razorpay_subscription_id||o.subscription_id,payment_id:r.razorpay_payment_id,signature:r.razorpay_signature});
      S.me=await api('/me');
      alert(result.verified?L('Authorization verified. Access appears after Razorpay confirms the captured monthly charge. Check subscription status before retrying.','मान्यता पडताळली. Razorpay ने मासिक शुल्क जमा झाल्याचे पुष्टी केल्यावर प्रवेश सुरू होईल. पुन्हा प्रयत्न करण्यापूर्वी सदस्यता स्थिती तपासा.'):L('Subscription needs review.','सदस्यता तपासणे आवश्यक आहे.'));
    }catch(e){alert(L('Subscription not yet confirmed. Do not subscribe again; refresh this page or contact support. ','सदस्यता अद्याप पुष्टी नाही. पुन्हा सदस्यता घेऊ नका; पृष्ठ ताजे करा किंवा सहाय्याशी संपर्क साधा. ')+e.message)}
    finally{liveBusy=false;render();}
  },modal:{ondismiss:()=>{liveBusy=false;render()}}});
  checkout.on('payment.failed',()=>{alert(L('Authorization failed or was not confirmed. Check subscriptions before trying again.','मान्यता अयशस्वी किंवा अपुष्ट आहे. पुन्हा प्रयत्नापूर्वी सदस्यता तपासा.'));});
  checkout.open();
 }catch(e){liveBusy=false;alert(e.message);render();}
}
async function cancelLiveRecurring(id){
 if(!confirm(L('Cancel future monthly renewals? Your current paid access remains until its recorded expiry.','पुढील मासिक नूतनीकरण रद्द करायचे? सध्याचा सशुल्क प्रवेश नोंदवलेल्या समाप्तीपर्यंत राहील.')))return;
 try{const r=await api('/billing/live/recurring/'+encodeURIComponent(id)+'/cancel','POST',{});alert(r.notice||L('Renewal cancellation requested.','नूतनीकरण रद्द करण्याची विनंती पाठवली.'));render()}catch(e){alert(e.message)}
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
