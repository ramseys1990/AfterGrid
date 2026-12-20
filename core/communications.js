"use strict";
(()=>{
  const $=id=>document.getElementById(id);
  let canEdit=false;
  const mobileComms=matchMedia("(max-width: 850px)");
  function selectComms(id){
    if(!["plans","devices","services","all"].includes(id))return;
    for(const section of document.querySelectorAll("[data-ag-comms-section]"))section.toggleAttribute("data-ag-comms-hidden",id!=="all"&&section.dataset.agCommsSection!==id);
    for(const button of $("ag-comms-tabs").querySelectorAll("button"))button.setAttribute("aria-pressed",String(button.dataset.agCommsTab===id));
  }
  let selectedByUser=false;
  for(const button of $("ag-comms-tabs").querySelectorAll("button"))button.addEventListener("click",()=>{
    selectedByUser=true;selectComms(button.dataset.agCommsTab);
  });
  selectComms(mobileComms.matches?"plans":"all");
  // Responsive defaults apply until the user chooses a section.
  mobileComms.addEventListener("change",()=>{if(!selectedByUser)selectComms(mobileComms.matches?"plans":"all");});
  async function api(path,body){
    const r=await fetch(path,body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
    const data=await r.json();if(!r.ok)throw Error(typeof data.detail==="string"?data.detail:"Request failed");return data;
  }
  function add(root,tag,value){const n=document.createElement(tag);n.textContent=value;root.append(n);return n;}
  function button(root,label,fn,kind="secondary"){const b=add(root,"button",label);b.type="button";if(kind==="secondary")b.className="ag-action-secondary";if(kind==="danger")b.className="ag-action-danger";b.addEventListener("click",()=>Promise.resolve().then(fn).catch(e=>$("message").textContent=e.message));}
  function edit(kind,record){const f=$(kind);for(const [key,value] of Object.entries({...record,...(record.steps||{})})){if(f.elements.namedItem(key))f.elements.namedItem(key).value=value??"";}f.querySelector("input:not([type=hidden])").focus();}
  async function remove(kind,id){if(await confirmPortalAction("Delete this shared "+kind+"?")){await api("/api/admin/communications/delete",{kind,id});if($(kind).elements.id.value===String(id))$(kind).reset();await afterChange("Deleted.");}}
  async function refresh(){
    const status=await api("/api/status");
    canEdit=!!status.admin;
    $("comms-login").hidden=canEdit;$("plan").hidden=!canEdit;$("device").hidden=!canEdit;
    if(!canEdit){
      $("plan").reset();$("device").reset();
      for(const b of document.querySelectorAll("#plans button,#devices button"))b.remove();
    }
    if(status.setup_required){for(const id of ["services","devices","plans"])$(id).replaceChildren();$("message").textContent="Complete initial setup in the portal.";return;}
    const [modules,data]=await Promise.all([api("/api/modules"),api("/api/communications")]);
    for(const id of ["services","devices","plans"])$(id).replaceChildren();
    for(const id of ["meshmonitor","tak"]){
      const m=modules.find(x=>x.id===id),card=document.createElement("article");
      add(card,"h3",m?.name||id);add(card,"p","Server: "+(m?.status||"unavailable"));
      if(m?.status==="running"&&m.shared&&m.lan_url){
        if(id==="meshmonitor"){const link=add(card,"a","Open MeshMonitor");link.href=m.lan_url;link.rel="noopener noreferrer";}
        else{const host=new URL(m.lan_url).hostname;add(card,"p",host+":8446 enrollment TLS · :8443 Marti mTLS · :8089 CoT mTLS");}
      }else add(card,"p","Not shared on LAN or not running. Manage from the portal.");
      $("services").append(card);
    }
    for(const p of data.plans){
      const card=document.createElement("article");add(card,"h3",p.name);add(card,"p",p.scope||"Shared plan");
      const steps=document.createElement("div");steps.className="ag-pace-grid";
      for(const level of ["primary","alternate","contingency","emergency"]){
        const stage=document.createElement("div");stage.className="ag-pace-stage";
        add(stage,"h4",level.charAt(0).toUpperCase()+" · "+level.charAt(0).toUpperCase()+level.slice(1));add(stage,"p",p.steps[level]);steps.append(stage);
      }
      card.append(steps);
      add(card,"small","Updated "+new Date(p.updated*1000).toLocaleString());
      if(canEdit){button(card,"Edit",()=>edit("plan",p));button(card,"Delete",()=>remove("plan",p.id),"danger");}$("plans").append(card);
    }
    for(const d of data.devices){
      const card=document.createElement("article");add(card,"h3",d.label);add(card,"p",[d.method,d.assigned,d.callsign].filter(Boolean).join(" · "));add(card,"p",d.notes);
      add(card,"small",d.checked?"Manually checked "+new Date(d.checked*1000).toLocaleString():"Not manually checked");
      if(canEdit){button(card,"Edit",()=>edit("device",d));button(card,"Record manual check",async()=>{if(await confirmPortalAction("Have you checked this device? This saves the current time.")){await api("/api/admin/communications/checked",{id:d.id});await afterChange("Check recorded.");}});button(card,"Delete",()=>remove("device",d.id),"danger");}$("devices").append(card);
    }
    if(!data.plans.length)add($("plans"),"p","No shared PACE plans.");
    if(!data.devices.length)add($("devices"),"p","No registered devices.");
    $("message").textContent="";
  }
  async function afterChange(message){
    try{await refresh();}catch{message+=" Refresh to see changes.";}
    $("message").textContent=message;
  }
  for(const kind of ["plan","device"]){
    $(kind).addEventListener("reset",event=>{event.currentTarget.elements.id.value="";});
    $(kind).addEventListener("submit",async event=>{
      event.preventDefault();const f=event.currentTarget,data=Object.fromEntries(new FormData(f));
      if(data.id)data.id=Number(data.id);else delete data.id;
      const save=f.querySelector("button:not([type])");
      if(save.disabled)return;
      save.disabled=true;
      try{
        await api("/api/admin/communications/"+kind,data);
        f.reset();
        await afterChange(kind==="plan"?"Plan saved.":"Device saved.");
      }catch(e){$("message").textContent=e.message;}
      finally{save.disabled=false;}
    });
  }
  $("refresh").addEventListener("click",()=>refresh().then(()=>$("message").textContent="Refreshed.").catch(e=>$("message").textContent=e.message));
  refresh().catch(e=>$("message").textContent=e.message);
})();
