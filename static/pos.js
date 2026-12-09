(()=>{
  const dialog=document.querySelector('#pos-checkout');
  if(!dialog)return;
  const steps=[...dialog.querySelectorAll('[data-checkout-step]')];
  const next=dialog.querySelector('#next-checkout');
  const confirm=dialog.querySelector('#confirm-checkout');
  let step=0;
  function show(){steps.forEach((el,i)=>el.hidden=i!==step);next.hidden=step===steps.length-1;confirm.hidden=!next.hidden;steps[step].querySelector('input,select')?.focus();}
  document.querySelector('#start-checkout').addEventListener('click',()=>{step=0;dialog.showModal();show();});
  document.querySelector('#cancel-checkout').addEventListener('click',()=>dialog.close());
  next.addEventListener('click',()=>{for(const input of steps[step].querySelectorAll('input')){if(!input.reportValidity())return;}step++;show();});
  dialog.querySelector('form').addEventListener('submit',event=>{if(step<steps.length-1){event.preventDefault();next.click();}else{confirm.disabled=true;}});
})();
