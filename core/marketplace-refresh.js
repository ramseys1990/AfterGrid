"use strict";
(()=>{
  const control=document.getElementById("marketplace-auto-refresh"), note=document.getElementById("marketplace-auto-status");
  let active=false,restricted=true,generation=0,policy=null,busy=false,pending=null;
  function render(){
    control.checked=pending===null?policy?.enabled===true:pending;
    control.disabled=!active||restricted||busy||!policy;
    note.textContent=policy?.enabled?"Checks for catalog changes daily. Never installs packages automatically.":"Off by default. Never installs packages automatically.";
  }
  async function request(enabled){
    const response=await fetch("/api/admin/marketplace/refresh-policy",{cache:"no-store",...(enabled===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({enabled})})});
    if(!response.ok)throw Error("Refresh preference unavailable");
    return response.json();
  }
  async function load(enabled){
    const token=++generation;busy=true;pending=enabled??null;render();
    try{
      const result=await request(enabled);
      if(token!==generation||!active)return;
      policy=result;
    }catch{
      if(token===generation&&active){busy=false;pending=null;render();note.textContent="Could not "+(enabled===undefined?"read":"save")+" refresh preference.";return;}
    }finally{
      if(token===generation&&active&&busy){busy=false;pending=null;render();}
    }
  }
  control.addEventListener("change",()=>{
    const wanted=control.checked;
    if(active&&!restricted&&!busy&&policy)load(wanted);else render();
  });
  window.addEventListener("aftergrid-marketplace-view",e=>{
    const before=active;
    active=!!e.detail.admin&&!!e.detail.active;restricted=!!e.detail.restricted;
    if(!active){generation++;busy=false;pending=null;policy=null;render();}
    else if(!before)load();
    else render();
  });
})();
