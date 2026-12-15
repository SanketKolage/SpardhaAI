'use strict';
let spardhaInstallPrompt=null;
window.addEventListener('beforeinstallprompt',event=>{event.preventDefault();spardhaInstallPrompt=event;document.querySelectorAll('[data-install]').forEach(b=>b.hidden=false)});
window.addEventListener('appinstalled',()=>{spardhaInstallPrompt=null;document.querySelectorAll('[data-install]').forEach(b=>b.hidden=true)});
async function installSpardha(button){
 if(spardhaInstallPrompt){const p=spardhaInstallPrompt;spardhaInstallPrompt=null;try{await p.prompt();await p.userChoice}catch{}}
 else alert('To install, use your browser menu → Install app or Add to Home Screen. On iPhone use Safari Share → Add to Home Screen. / ब्राउझर मेनूमधून होम स्क्रीनवर जोडा.');
}
if('serviceWorker' in navigator)window.addEventListener('load',()=>navigator.serviceWorker.register('/sw.js').catch(()=>{}));
