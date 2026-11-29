"use strict";
(()=>{
  const $=id=>document.getElementById(id);
  const builtins=[["overwatch","Overwatch"],["outpost","Outpost"],["essential","Essential"],["fortress","Fortress"]];
  let admin=false, catalog=null;
  const message=value=>$("theme-message").textContent=value;
  async function request(path,body,raw=false){
    const r=await fetch(path,body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:raw?body:JSON.stringify(body)});
    const data=await r.json();if(!r.ok)throw Error(typeof data.detail==="string"?data.detail:"Request failed");return data;
  }
  function button(parent,label,fn){
    const b=document.createElement("button");b.type="button";b.textContent=label;
    b.addEventListener("click",async()=>{b.disabled=true;try{await fn();}catch(e){message(e.message);}finally{b.disabled=false;}});parent.append(b);
  }
  function download(pkg){
    const url=URL.createObjectURL(new Blob([JSON.stringify(pkg,null,2)],{type:"application/json"}));
    const a=document.createElement("a");a.href=url;a.download=pkg.theme.id+".json";a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);
  }
  async function refresh(){
    admin=false;$("theme-admin").hidden=true;$("theme-guest").hidden=false;
    const [status,data]=await Promise.all([request("/api/status"),request("/api/themes")]);
    admin=!!status.admin&&!status.recovery_core_only&&!status.recovery_offline&&!status.recovery_maintenance;
    catalog=data;const list=$("theme-list"),select=$("theme-default");list.replaceChildren();select.replaceChildren();
    const items=builtins.map(([id,name])=>({id,name,builtin:true})).concat(data.packages.map(p=>({id:p.theme.id,name:p.theme.name,p})));
    for(const item of items){
      const card=document.createElement("article"),h=document.createElement("h3"),p=document.createElement("p");
      h.textContent=item.name;p.textContent=(item.builtin?"Built-in":"Local package · "+item.p.version+" · "+item.p.author+" · "+item.p.license)+(data.default===item.id?" · Installation default":"");
      card.append(h,p);
      if(item.p){const d=document.createElement("p");d.textContent=item.p.theme.description;card.append(d);button(card,"Export JSON",()=>download(item.p));}
      else button(card,"Export starting palette",async()=>{const pkg=await request("/api/themes/template/"+item.id);download(pkg);});
      if(admin&&!item.builtin)button(card,"Remove theme",async()=>{if(!await confirmPortalAction("Remove this local theme? Browsers using it will fall back on their next refresh. No application data is removed."))return;await request("/api/admin/themes/remove",{theme:item.id});await refresh();message("Theme removed.");});
      list.append(card);const option=document.createElement("option");option.value=item.id;option.textContent=item.name;select.append(option);
    }
    select.value=data.default;$("theme-admin").hidden=!admin;$("theme-guest").hidden=!!status.admin;
    window.dispatchEvent(new Event("aftergrid-themes-changed"));
  }
  $("theme-refresh").addEventListener("click",()=>refresh().catch(e=>message(e.message)));
  $("theme-file").addEventListener("change",async()=>{
    const file=$("theme-file").files[0];if(!file)return;
    try{if(file.size>16384)throw Error("Theme exceeds 16 KiB");$("theme-package").value=await file.text();message("Review the package before installing.");}catch(e){message(e.message);}finally{$("theme-file").value="";}
  });
  $("theme-import-form").addEventListener("submit",async e=>{
    e.preventDefault();if(!admin)return;const b=e.currentTarget.querySelector("button");b.disabled=true;
    try{await request("/api/admin/themes/import",$("theme-package").value,true);$("theme-package").value="";await refresh();message("Theme installed. Select it from Appearance.");}catch(e){message(e.message);}finally{b.disabled=false;}
  });
  $("theme-default-form").addEventListener("submit",async e=>{
    e.preventDefault();if(!admin)return;const b=e.currentTarget.querySelector("button");b.disabled=true;
    try{await request("/api/admin/themes/default",{theme:$("theme-default").value});await refresh();message("Installation default saved.");}catch(e){message(e.message);}finally{b.disabled=false;}
  });
  refresh().catch(e=>message(e.message));
})();
