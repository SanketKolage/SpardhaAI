(() => {
  const root = document.getElementById('app');
  if (!root || window.mentrixBack) return;
  const phone = matchMedia('(max-width:720px)');
  function alignHeader() {
    const head=root.querySelector('.mobilehead'), bar=root.querySelector('.topbar');
    if (!head || !bar) return;
    const controls = root.querySelector('.topright'), menu = root.querySelector('.mobilehead select,.topbar select');
    if (!controls || !menu) return;
    if (phone.matches && menu.parentElement===head) {
      bar.append(menu);
      head.append(controls);
    } else if (!phone.matches && menu.parentElement===bar) {
      head.append(menu);
      bar.append(controls);
    }
  }
  new MutationObserver(alignHeader).observe(root,{childList:true});
  phone.addListener(alignHeader);
  alignHeader();
  window.mentrixBack = () => {
    const modal=root.querySelector('dialog[open]');
    if(modal){modal.close();return true}
    const menu=root.querySelector('.mobilehead select,.topbar select');
    if(!menu || menu.value==='dashboard')return false;
    menu.value='dashboard';
    menu.dispatchEvent(new Event('change',{bubbles:true}));
    window.scrollTo(0,0);
    return true;
  };
})();