"use strict";
const $ = id => document.getElementById(id);
let status;
let pending=new Set(), jobSignature="",jobRenderSignature="",installationRenderSignature="";
let showingJobError=false;
function error(reason){
  showingJobError=reason?.jobFeedFailure===true;
  const message=reason?.message??reason;
  $("error").textContent=message;
  $("error").hidden=!message;
}
// Navigation changes presentation only. The server remains the authority for
// administrative access; the existing hidden attributes and handlers stay intact.
const portalSections=[
  ["home","Home","Household tools"],
  ["apps","Apps","Application catalog"],
  ["resources","Resources","Content, maps and households"],
  ["marketplace","Marketplace","Community marketplace"],
  ["system","System","Updates and backup"],
  ["activity","Activity","Installation and activity"],
  ["setup","Setup","Optional application setup"],
  ["all","All sections","Combined view"]
];
let portalSelection=null,portalRole=null,portalModules=[],resourceSelection=null;
const resourceSections=[["library","Library",true],["maps","Offline Maps",true],["routing","Routing",true],["downloads","Downloads",true],["directory","Households",false],["inventory","Live inventory",true],["connections","Connections",true],["all","All",false]];
function resourceTarget(target){
  if(!target)return null;
  return target.closest("[data-ag-household]")?.dataset.agHousehold|| (target.closest("[data-ag-resource]")?.dataset.agResource==="household"?"directory":target.closest("[data-ag-resource]")?.dataset.agResource)||null;
}
function syncResourceView(){
  const active=portalSelection==="resources",nav=$("ag-resource-tabs");
  const allowed=resourceSections.filter(([, ,adminOnly])=>!adminOnly||status?.admin);
  if(!allowed.some(([id])=>id===resourceSelection))resourceSelection=status?.admin?"library":"directory";
  nav.hidden=!active||!status?.admin;
  const signature=allowed.map(([id])=>id).join(",");
  if(nav.dataset.signature!==signature){
    nav.dataset.signature=signature;nav.replaceChildren();
    for(const [id,label] of allowed){
      const b=document.createElement("button");b.type="button";b.dataset.agResourceTab=id;b.textContent=label;
      b.addEventListener("click",()=>{selectResource(id);});nav.append(b);
    }
  }
  for(const b of nav.querySelectorAll("button"))b.setAttribute("aria-pressed",String(b.dataset.agResourceTab===resourceSelection));
  const selected=active?resourceSelection:"all",household=["directory","inventory","connections"].includes(selected);
  for(const node of $("dashboard").querySelectorAll("[data-ag-resource]"))node.toggleAttribute("data-ag-resource-hidden",selected!=="all"&&(node.dataset.agResource==="household"?!household:node.dataset.agResource!==selected));
  for(const node of $("households").querySelectorAll("[data-ag-household]"))node.toggleAttribute("data-ag-resource-hidden",selected!=="all"&&node.dataset.agHousehold!==selected);
  // Avoid a large empty administrative container in a household-only section.
  if(active)$("admin").toggleAttribute("data-ag-page-hidden",!status?.admin||household);
}
function selectResource(id){
  if(!resourceSections.some(([key,,adminOnly])=>key===id&&(!adminOnly||status?.admin)))return;
  resourceSelection=id;
  if(portalSelection!=="resources")selectPortalSection("resources");
  syncResourceView();
}
function revealResource(target){
  const id=resourceTarget(target);
  if(portalSelection==="resources"&&id)selectResource(id);
}
const systemSections=[["core","Updates"],["health","Backup health"],["coverage","Repository"],["policies","Retention"],["schedules","Schedules"],["recovery","Recovery"],["all","All"]];
const activitySections=[["install","Installation"],["jobs","Recent jobs"],["notifications","Notifications"],["all","All"]];
let systemSelection="core",activitySelection="jobs";
function syncMaintenanceViews(){
  const active=portalSelection==="system"&&!!status?.admin,activity=portalSelection==="activity"&&!!status?.admin;
  for(const [nav,visible,sections,selection,attr,select] of [
    [$("ag-system-tabs"),active,systemSections,systemSelection,"agSystemTab",selectSystem],
    [$("ag-activity-tabs"),activity,activitySections,activitySelection,"agActivityTab",selectActivity]
  ]){
    nav.hidden=!visible;
    if(!status?.admin){nav.replaceChildren();continue;}
    if(!nav.children.length)for(const [id,label] of sections){
      const b=document.createElement("button");b.type="button";b.dataset[attr]=id;b.textContent=label;b.addEventListener("click",()=>select(id));nav.append(b);
    }
    for(const b of nav.children)b.setAttribute("aria-pressed",String(b.dataset[attr]===selection));
  }
  updateNotificationLabels();
  const sys=active?systemSelection:"all",job=activity?activitySelection:"all",backup=["health","coverage","policies","schedules","recovery"].includes(sys);
  for(const node of $("dashboard").querySelectorAll("[data-ag-system]"))node.toggleAttribute("data-ag-maintenance-hidden",sys!=="all"&&(node.dataset.agSystem==="backup"?!backup:node.dataset.agSystem!==sys));
  for(const node of $("backup-manager").querySelectorAll("[data-ag-backup]"))node.toggleAttribute("data-ag-maintenance-hidden",sys!=="all"&&node.dataset.agBackup!==sys);
  for(const node of $("dashboard").querySelectorAll("[data-ag-activity]"))node.toggleAttribute("data-ag-maintenance-hidden",job!=="all"&&node.dataset.agActivity!==job);
}
function selectSystem(id){
  if(!status?.admin||!systemSections.some(([key])=>key===id))return;
  systemSelection=id;if(portalSelection!=="system")selectPortalSection("system");syncMaintenanceViews();maybeRefreshCoreUpdate(true);
}
function selectActivity(id){
  if(!status?.admin||!activitySections.some(([key])=>key===id))return;
  activitySelection=id;if(portalSelection!=="activity")selectPortalSection("activity");syncMaintenanceViews();maybeRefreshCoreUpdate(true);
}
function revealMaintenance(target){
  if(!target||!status?.admin)return;
  if(portalSelection==="system"){
    const id=target.closest("[data-ag-backup]")?.dataset.agBackup||target.closest("[data-ag-system]")?.dataset.agSystem;
    if(id)selectSystem(id==="backup"?"health":id);
  }
  if(portalSelection==="activity"){const id=target.closest("[data-ag-activity]")?.dataset.agActivity;if(id)selectActivity(id);}
}
let catalogLayout="grid",selectedApplication=null,applicationSection="service",credentialGeneration=0;
const applicationSections=[["service","Service"],["maintenance","Maintenance"],["advanced","Advanced"]];
function clearRevealedCredentials(){
  credentialGeneration++;
  for(const pre of $("catalog").querySelectorAll("[data-ag-credential]")){
    pre.textContent="";pre.hidden=true;
    const button=pre.previousElementSibling;if(button?.dataset.agReveal)button.textContent=button.dataset.agReveal;
  }
}
function syncApplicationView(){
  const detail=selectedApplication&&$("app-"+selectedApplication);
  if(!detail)selectedApplication=null;
  const active=portalSelection==="apps"&&!!selectedApplication;
  $("ag-app-detail-heading").hidden=!active;
  const empty=$("catalog").childElementCount===0;
  $("ag-catalog-heading").hidden=active;
  $("ag-applications").querySelector(".ag-catalog-filters").hidden=active||empty;
  $("ag-catalog-count").hidden=active;$("ag-catalog-refresh").hidden=active;
  $("catalog").dataset.agDetail=active?"true":"false";
  $("catalog").dataset.agBrowse=portalSelection==="apps"&&!active?"true":"false";
  if(active){
    $("ag-app-detail-name").textContent=detail.querySelector("h3").textContent;
    const available=applicationSections.filter(([id])=>detail.querySelector('[data-ag-app-section="'+id+'"]'));
    if(!available.some(([id])=>id===applicationSection))applicationSection="service";
    const tabs=$("ag-app-detail-tabs");const signature=available.map(([id])=>id).join(",");
    if(tabs.dataset.signature!==signature){tabs.dataset.signature=signature;tabs.replaceChildren();
    for(const [id,label] of available){
      const b=document.createElement("button");b.type="button";b.dataset.agAppTab=id;b.textContent=label;b.setAttribute("aria-pressed",String(id===applicationSection));
      b.addEventListener("click",()=>{clearRevealedCredentials();applicationSection=id;syncApplicationView();});tabs.append(b);
    }}
    for(const b of tabs.children)b.setAttribute("aria-pressed",String(b.dataset.agAppTab===applicationSection));
  }
  for(const card of $("catalog").children){
    card.toggleAttribute("data-ag-app-excluded",active&&card!==detail);
    for(const section of card.querySelectorAll("[data-ag-app-section]"))section.toggleAttribute("data-ag-app-hidden",active&&section.dataset.agAppSection!==applicationSection);
  }
}
function openApplication(id,focus=true){
  const card=$("app-"+id);if(!card)return;
  clearRevealedCredentials();selectedApplication=id;applicationSection="service";
  selectPortalSection("apps",false,true);
  syncApplicationView();
  if(focus){$("ag-app-detail-name").focus({preventScroll:true});window.scrollTo({top:0,behavior:"instant"});}
}
$("ag-app-back").addEventListener("click",()=>{
  const previous=selectedApplication;clearRevealedCredentials();selectedApplication=null;syncApplicationView();applyCatalogFilters();
  const button=previous&&$("app-"+previous)?.querySelector("[data-ag-open-app]");
  if(button&&!button.closest("[hidden]"))button.focus();else $("ag-catalog-query").focus();
});
try{if(localStorage.getItem("aftergrid-catalog-layout-v1")==="list")catalogLayout="list";}catch{}
function applyCatalogLayout(){
  $("catalog").dataset.agLayout=catalogLayout;
  for(const b of document.querySelectorAll("[data-ag-layout]"))b.setAttribute("aria-pressed",String(b.dataset.agLayout===catalogLayout));
}
function applyCatalogFilters(){
  const q=$("ag-catalog-query").value.trim().toLowerCase(),category=$("ag-catalog-category").value,state=$("ag-catalog-status").value;
  const cards=[...$("catalog").children];let visible=0;
  for(const card of cards){
    card.hidden=card.dataset.agModuleId===selectedApplication&&portalSelection==="apps"?false:!!((q&&!card.dataset.agSearch.includes(q))||(category&&card.dataset.agCategory!==category)||(state&&card.dataset.agStatus!==state));
    if(!card.hidden)visible++;
  }
  $("ag-catalog-count").textContent=!cards.length&&!status?.admin?"No accessible apps yet.":visible+" of "+cards.length+" apps"+(visible===0?". No matches.":"");
}
function clearCatalogFilters(){
  $("ag-catalog-query").value="";$("ag-catalog-category").value="";$("ag-catalog-status").value="";applyCatalogFilters();
}
function syncCatalogFilters(modules){
  for(const [id,key,label] of [["ag-catalog-category","category","All categories"],["ag-catalog-status","status","All statuses"]]){
    const select=$(id),previous=select.value,values=[...new Set(modules.map(m=>m[key]).filter(v=>typeof v==="string"&&v))].sort();
    select.replaceChildren();
    for(const value of ["",...values]){const option=document.createElement("option");option.value=value;option.textContent=value||label;select.append(option);}
    select.value=values.includes(previous)?previous:"";
  }
  applyCatalogFilters();applyCatalogLayout();
}
$("ag-catalog-query").addEventListener("input",applyCatalogFilters);
for(const id of ["ag-catalog-category","ag-catalog-status"])$(id).addEventListener("change",applyCatalogFilters);
$("ag-catalog-reset").addEventListener("click",()=>{clearCatalogFilters();$("ag-catalog-query").focus();});
for(const b of document.querySelectorAll("[data-ag-layout]"))b.addEventListener("click",()=>{
  catalogLayout=b.dataset.agLayout==="list"?"list":"grid";applyCatalogLayout();
  try{localStorage.setItem("aftergrid-catalog-layout-v1",catalogLayout);}catch{}
});
applyCatalogLayout();
const portalIcons={more:"M4 12h1m6 0h1m6 0h1",knowledge:"M12 6C9 3 5 3 3 4v15c3-1 6-1 9 2 3-3 6-3 9-2V4c-2-1-6-1-9 2v15",navigation:"M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2z M9 3v16 M15 5v16",communications:"M12 10v11 M8 21h8 M8 7a6 6 0 0 0 0 7 M16 7a6 6 0 0 1 0 7 M5 4a10 10 0 0 0 0 13 M19 4a10 10 0 0 1 0 13 M12 10h.01",learning:"M3 8l9-5 9 5-9 5z M6 10v7l6 4 6-4v-7 M21 8v7",account:"M20 21v-2a8 8 0 0 0-16 0v2 M12 3a4 4 0 1 0 0 8 4 4 0 1 0 0-8",home:"M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",apps:"M4 4h16v16H4z M4 12h16 M12 4v16",resources:"M3 6h7l2 2h9v12H3z",marketplace:"M4 9h16l1 12H3L4 9z M8 9V6a4 4 0 0 1 8 0v3",system:"M12 2l9 4v6c0 5-5 9-9 10-4-1-9-5-9-10V6z M8 12l3 3 5-6",activity:"M2 12h5l3-7 4 14 3-7h5",setup:"M4 5h16v14H4z M8 9h8 M8 13h8",all:"M4 6h16M4 12h16M4 18h16"};
function portalIcon(id){
  const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg"),path=document.createElementNS(ns,"path");
  for(const [key,value] of Object.entries({viewBox:"0 0 24 24",fill:"none",stroke:"currentColor","stroke-width":"1.7","stroke-linecap":"round","stroke-linejoin":"round","aria-hidden":"true"}))svg.setAttribute(key,value);
  path.setAttribute("d",portalIcons[id]);svg.append(path);return svg;
}
for(const card of document.querySelectorAll("[data-ag-tile]"))card.querySelector("h3").prepend(portalIcon(card.dataset.agTile));

// Personal layout is presentation only. Keep the six existing cards and their
// live rendering/permissions; persist only known tile IDs, never app data.
const dashboardLayoutKey="aftergrid-dashboard-layout-v1";
const dashboardCards=new Map([...$("preparedness-grid").querySelectorAll("[data-ag-tile]")].map(card=>[card.dataset.agTile,card]));
const dashboardTitles={knowledge:"Knowledge",navigation:"Maps",communications:"Communications",resources:"Supplies",learning:"Learning & notes",apps:"Applications"};
const dashboardDefault=[...dashboardCards.keys()];
let customLayout=false;
let dashboardOrder=[...dashboardDefault],dashboardHidden=new Set();
try{
  const saved=JSON.parse(localStorage.getItem(dashboardLayoutKey));
  if(saved&&Array.isArray(saved.order)&&Array.isArray(saved.hidden)){
    customLayout=saved.custom!==false;
    dashboardOrder=[...new Set(saved.order.filter(id=>dashboardCards.has(id))),...dashboardDefault.filter(id=>!saved.order.includes(id))];
    dashboardHidden=new Set(saved.hidden.filter(id=>dashboardCards.has(id)));
    if(dashboardHidden.size===dashboardCards.size)dashboardHidden.clear();
  }
}catch{}
const dashboardRows=new Map();
function applyDashboardLayout(){
  $("preparedness-grid").classList.toggle("ag-auto-layout",!customLayout);
  for(const id of dashboardOrder){
    const card=dashboardCards.get(id),row=dashboardRows.get(id);
    card.hidden=dashboardHidden.has(id);
    // DOM order matches keyboard and reading order, not just CSS order.
    $("preparedness-grid").append(card);
    $("ag-dashboard-options").append(row);
    const index=dashboardOrder.indexOf(id);
    row.querySelector("input").checked=!card.hidden;
    row.querySelector("input").disabled=!card.hidden&&dashboardHidden.size===dashboardCards.size-1;
    row.querySelector("[data-ag-move=up]").disabled=index===0;
    row.querySelector("[data-ag-move=down]").disabled=index===dashboardOrder.length-1;
  }
}
function saveDashboardLayout(message){
  try{
    localStorage.setItem(dashboardLayoutKey,JSON.stringify({order:dashboardOrder,hidden:[...dashboardHidden],custom:customLayout}));
    $("ag-dashboard-feedback").textContent=message;
  }catch{
    $("ag-dashboard-feedback").textContent=message+" Browser storage is unavailable; changes may not survive reload.";
  }
}
for(const id of dashboardDefault){
  const title=dashboardTitles[id],row=document.createElement("div"),label=document.createElement("label"),check=document.createElement("input"),actions=document.createElement("div");
  row.className="ag-dashboard-option";row.dataset.agDashboardOption=id;
  label.className="ag-check-row";check.type="checkbox";label.append(check,document.createTextNode(title));row.append(label);
  check.addEventListener("change",()=>{
    customLayout=true;
    if(check.checked)dashboardHidden.delete(id);
    else if(dashboardHidden.size<dashboardCards.size-1)dashboardHidden.add(id);
    applyDashboardLayout();
    if(check.disabled)row.querySelector("button:not(:disabled)")?.focus({preventScroll:true});
    else check.focus({preventScroll:true});
    saveDashboardLayout(title+(dashboardHidden.has(id)?" hidden.":" shown."));
  });
  actions.className="ag-dashboard-move";
  for(const [direction,delta] of [["up",-1],["down",1]]){
    const button=document.createElement("button");
    button.type="button";button.className="ag-action-secondary";button.dataset.agMove=direction;
    button.textContent=direction==="up"?"Up":"Down";button.setAttribute("aria-label","Move "+title+" "+direction);
    button.addEventListener("click",()=>{
      const index=dashboardOrder.indexOf(id),next=index+delta;
      if(next<0||next>=dashboardOrder.length)return;
      customLayout=true;
      [dashboardOrder[index],dashboardOrder[next]]=[dashboardOrder[next],dashboardOrder[index]];
      applyDashboardLayout();
      (button.disabled?row.querySelector("button:not(:disabled)"):button)?.focus({preventScroll:true});
      saveDashboardLayout(title+" moved to position "+(next+1)+".");
    });
    actions.append(button);
  }
  row.append(actions);dashboardRows.set(id,row);
}
applyDashboardLayout();
$("ag-dashboard-reset").addEventListener("click",()=>{
  customLayout=false;dashboardOrder=[...dashboardDefault];dashboardHidden.clear();applyDashboardLayout();
  saveDashboardLayout("Default layout restored.");
});
$("ag-dashboard-done").addEventListener("click",()=>{
  const details=$("ag-dashboard-customize");details.open=false;details.querySelector("summary").focus();
});

// Launcher shortcuts work on repeat visits even when the current fragment is unchanged.
for(const link of $("preparedness").querySelectorAll('a[href="#households"],a[href="#ag-applications"]')){
  link.addEventListener("click",event=>{
    if(event.button!==0||event.ctrlKey||event.metaKey||event.shiftKey||event.altKey)return;
    event.preventDefault();
    if(link.hash==="#households"){resourceSelection="directory";selectPortalSection("resources",true);}
    else{clearCatalogFilters();selectPortalSection("apps",true);}
  });
}
let compactRail=false;
try{compactRail=localStorage.getItem("aftergrid-portal-rail-v1")==="compact";}catch{}
function applyPortalRail(){
  document.documentElement.dataset.agRail=compactRail?"compact":"expanded";
  const b=$("ag-sidebar-toggle");b.setAttribute("aria-expanded",String(!compactRail));b.setAttribute("aria-label",compactRail?"Expand navigation":"Collapse navigation");
}
$("ag-sidebar-toggle").addEventListener("click",()=>{compactRail=!compactRail;applyPortalRail();try{localStorage.setItem("aftergrid-portal-rail-v1",compactRail?"compact":"expanded");}catch{}});
applyPortalRail();
const searchDialog=$("ag-search-dialog");
let searchReturn=null;
function portalSearchEntries(){
  const entries=portalAvailable(!!status?.admin,!!status?.selection_pending).map(([id,label,description])=>({label:label+" · "+description,group:id}));
  entries.push({label:"Offline help",keywords:"setup, apps, content, maps, networking, updates, backups and recovery",path:"/help"},{label:"Maps and route planner · Offline",path:"/maps"},{label:"Communications and PACE plans",path:"/communications"},{label:"Households and resource directory",group:"resources",target:"households"});
  if(status?.admin)entries.push(...[["Offline knowledge content","resources","content-manager"],["Download offline maps","resources","map-manager"],["Routing datasets","resources","routing-manager"],["Core updates","system","core-update-manager"],["Application updates","system","module-update-manager"],["Backup health","system","backup-manager","backup and recovery"],["Repository and backup coverage","system","kopia-status-check"],["Backup retention policies","system","backup-policy-sources"],["Managed snapshot schedules","system","backup-schedule-load"],["Recovery inventory","system","backup-manifest-generate"],["Installation summary","activity","installation-summary"],["Recent jobs","activity","jobs"]].map(([label,group,target,keywords])=>({label,group,target,keywords})));
  entries.push(...portalModules.filter(m=>status?.admin||m.accessible).map(m=>({label:m.name+" · "+m.status,group:"apps",target:"app-"+m.id})));
  return entries;
}
function renderPortalSearch(){
  const q=$("ag-search-query").value.trim().toLowerCase(),results=$("ag-search-results");
  results.replaceChildren();
  const matches=portalSearchEntries().filter(entry=>entry.label.toLowerCase().includes(q)||entry.keywords?.includes(q));
  if(q){
    const rank=entry=>{
      const title=entry.label.split(" · ")[0].toLowerCase();
      return title.startsWith(q)?0:title.includes(q)?1:2;
    };
    matches.sort((a,b)=>rank(a)-rank(b));
  }
  for(const entry of matches.slice(0,30)){
    const b=document.createElement("button");b.type="button";b.textContent=entry.label;
    b.addEventListener("click",()=>{
      searchReturn=null;searchDialog.close();
      if(entry.path){location.href=entry.path;return;}
      if(entry.group==="apps"&&entry.target){clearCatalogFilters();openApplication(entry.target.slice(4));return;}
      selectPortalSection(entry.group,true);
      const target=entry.target&&$(entry.target);
      if(target){revealResource(target);revealMaintenance(target);target.scrollIntoView({block:"start"});target.setAttribute("tabindex","-1");target.focus({preventScroll:true});}
    });results.append(b);
  }
  if(!matches.length){const p=document.createElement("p");p.textContent="No matching pages or apps.";results.append(p);}
}
function openPortalSearch(){
  if($("dashboard").hidden||searchDialog.open)return;
  searchReturn=document.activeElement;$("ag-search-query").value="";renderPortalSearch();searchDialog.showModal();$("ag-search-query").focus();
}
function closePortalSearch(restore=true){if(!restore)searchReturn=null;if(searchDialog.open)searchDialog.close();}
$("ag-search-open").addEventListener("click",openPortalSearch);
$("ag-search-close").addEventListener("click",()=>closePortalSearch());
$("ag-search-query").addEventListener("input",renderPortalSearch);
$("ag-search-query").addEventListener("keydown",e=>{
  if(e.key==="Enter"){e.preventDefault();$("ag-search-results").querySelector("button")?.click();}
  else if(e.key==="ArrowDown"){e.preventDefault();$("ag-search-results").querySelector("button")?.focus();}
});
searchDialog.addEventListener("cancel",e=>{e.preventDefault();closePortalSearch();});
searchDialog.addEventListener("keydown",e=>{if(e.key==="Escape"){e.preventDefault();e.stopPropagation();closePortalSearch();}});
searchDialog.addEventListener("close",()=>{if(searchReturn?.isConnected)searchReturn.focus();searchReturn=null;});
document.addEventListener("keydown",e=>{if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="k"&&!$("dashboard").hidden){e.preventDefault();openPortalSearch();}});
const portalAvailable=(admin,pending)=>portalSections.filter(([id])=>!["system","activity","setup","marketplace"].includes(id)||(admin&&(id!=="setup"||pending)));
function portalDefault(){
  return status?.admin&&status.selection_pending?"setup":"home";
}
$("ag-all-sections").addEventListener("click",()=>selectPortalSection("all",true));
function closeMore(){
  $("ag-more")?.setAttribute("aria-expanded","false");
}
$("ag-navigation").addEventListener("keydown",event=>{
  if(event.key==="Escape"&&$("ag-more")?.getAttribute("aria-expanded")==="true"){
    closeMore();
    $("ag-more").focus();
  }
});
document.addEventListener("click",event=>{
  if(!$("ag-navigation").contains(event.target))closeMore();
});
function selectPortalSection(id,moveFocus=false,keepApplication=false){
  closeMore();
  if(!keepApplication){clearRevealedCredentials();selectedApplication=null;}

  const allowed=portalAvailable(!!status?.admin,!!status?.selection_pending);
  if(!allowed.some(([key])=>key===id))id=portalDefault();
  if(id!==portalSelection)nextPanelCheck=0;
  portalSelection=id;
  $("ag-all-sections").setAttribute("aria-pressed",String(id==="all"));
  const adminOnly=new Set(["system","activity","setup","marketplace"]);
  for(const node of $("dashboard").querySelectorAll("[data-ag-group]")){
    const group=node.dataset.agGroup;
    node.toggleAttribute("data-ag-page-hidden",(adminOnly.has(group)&&!status?.admin)||(id!=="all"&&id!==group));
  }
  $("admin").toggleAttribute("data-ag-page-hidden",id!=="all"&&!["resources","system","activity","setup"].includes(id));
  for(const b of $("ag-navigation").querySelectorAll("button[data-ag-section]"))b.setAttribute("aria-pressed",String(b.dataset.agSection===id));
  $("ag-workspace").textContent=status?.admin?"Administrator":"Household";
  syncApplicationView();applyCatalogFilters();syncResourceView();syncMaintenanceViews();
  window.dispatchEvent(new CustomEvent("aftergrid-marketplace-view",{detail:{admin:!!status?.admin,active:!!status?.admin&&["marketplace","all"].includes(id),restricted:!!(status?.recovery_core_only||status?.recovery_offline||status?.recovery_maintenance),version:status?.version}}));
  if(moveFocus){$("portal-main").focus({preventScroll:true});window.scrollTo({top:0,behavior:"instant"});}
  if(["system","activity","all"].includes(id))maybeRefreshCoreUpdate(true);
}
function fragmentSection(){
  const hash=location.hash.slice(1);
  if(hash.startsWith("app-"))return "apps";
  if(hash==="households")return "resources";
  const target=document.getElementById(hash);
  return target?.closest("[data-ag-group]")?.dataset.agGroup||null;
}
function syncPortal(name){
  const nav=$("ag-navigation");nav.hidden=name!=="dashboard";$("ag-sidebar-toggle").hidden=nav.hidden;$("ag-search-open").hidden=nav.hidden;if(name!=="dashboard"){closePortalSearch(false);return;}
  const role=status?.admin?"admin":"household";
  if(portalRole!==role){portalRole=role;portalSelection=null;resourceSelection=null;systemSelection="core";activitySelection="jobs";wizardStep="select";wizardReview=[];$("wizard-options").replaceChildren();$("wizard-message").textContent="";portalModules=[];$("ag-favorites").replaceChildren();selectedApplication=null;clearRevealedCredentials();$("catalog").replaceChildren();clearCatalogFilters();closePortalSearch(false);}
  const allowed=portalAvailable(!!status?.admin,!!status?.selection_pending);
  const signature=allowed.map(([id])=>id).join(",");
  if(nav.dataset.signature!==signature){
    nav.dataset.signature=signature;nav.replaceChildren();
    for(const [id,label,description] of allowed){
      if(id==="all")continue;
      if(id==="marketplace"){
        const more=document.createElement("button");
        more.type="button";more.id="ag-more";
        more.setAttribute("aria-expanded","false");
        more.append(portalIcon("more"),"More");
        more.addEventListener("click",()=>more.setAttribute("aria-expanded",String(more.getAttribute("aria-expanded")!=="true")));
        nav.append(more);
      }
      const b=document.createElement("button");b.type="button";b.dataset.agSection=id;b.title=description;b.setAttribute("aria-label",label);b.setAttribute("aria-pressed","false");const span=document.createElement("span");span.className="ag-nav-label";span.textContent=label;b.append(portalIcon(id),span);
      b.addEventListener("click",()=>selectPortalSection(id,true));nav.append(b);
    }
  }
  if(!portalSelection&&status?.admin&&location.hash==="#map-manager")resourceSelection="maps";
  selectPortalSection(portalSelection||fragmentSection()||portalDefault(),false,true);
}
window.addEventListener("hashchange",()=>{if(!$("dashboard").hidden){const section=fragmentSection();if(section){if(section==="apps"){clearCatalogFilters();const id=location.hash.slice(5);if($("app-"+id)){openApplication(id);return;}}selectPortalSection(section);const target=document.getElementById(location.hash.slice(1));revealResource(target);revealMaintenance(target);target?.scrollIntoView();}}});
// The shell is responsive through CSS. Resizing must not reset the active page,
// resource tab, app details or unsaved form state.
function view(name){ if(name!=="dashboard"){clearRevealedCredentials();window.dispatchEvent(new CustomEvent("aftergrid-marketplace-view",{detail:{admin:false,active:false,restricted:true}}));}for(const id of ["setup","login","dashboard"]) $(id).hidden=id!==name; syncPortal(name); }
async function api(path,body){
  const response=await fetch(path,body===undefined?{}:{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(body)});
  if(body!==undefined)nextPanelCheck=0;
  const result=await response.json();
  if(!response.ok) throw Error(typeof result.detail==="string"?result.detail:"Request failed");
  return result;
}
async function refresh(){
  status=await api("/api/status");
  $("auth").hidden=status.setup_required;
  const auth=$("auth"),authLabel=status.admin?"Sign out":"Administrator login";const authText=document.createElement("span");authText.textContent=authLabel;auth.replaceChildren(portalIcon("account"),authText);auth.setAttribute("aria-label",authLabel);auth.title=authLabel;
  $("server-name").textContent=status.server_name;
  $("version").textContent=status.version;
  $("admin").hidden=!status.admin;
  $("wizard").hidden=!(status.admin && status.selection_pending);
  if(!status.admin){resetNotificationFeed();renderModuleUpdateDashboard([]);closeCoreUpdateChoice();reviewedUpdate=null;coreStatusWatch=false;coreStatusError=null;currentCoreLog=[];selectedCoreLog=null;$("core-update-log").open=false;renderCoreLog();pollStatus.hidden=true;pollStatus.textContent="";$("core-update-result").textContent="Not checked.";$("core-update-help").hidden=true;$("core-release-status").textContent="";$("core-release-notes").hidden=true;$("core-release-notes-text").textContent="";$("backup-health-result").replaceChildren();$("kopia-repository-result").textContent="";$("kopia-initialize").disabled=true;$("backup-policy-source").replaceChildren();$("backup-policy-source").disabled=true;$("backup-policy-check").disabled=true;$("backup-policy-result").replaceChildren();$("backup-retention-controls").replaceChildren();$("backup-schedule-source").replaceChildren();$("backup-schedule-source").disabled=true;$("backup-schedule-interval").disabled=true;$("backup-schedule-enable").disabled=true;$("backup-schedule-disable").disabled=true;$("backup-protected-create").disabled=true;$("backup-schedule-result").replaceChildren();$("backup-core-result").replaceChildren();pending.clear();jobSignature="";jobRenderSignature="";installationRenderSignature="";downloadRenderSignature="";$("jobs").replaceChildren();$("installation-summary").replaceChildren();$("local-inventory").replaceChildren();$("content-results").replaceChildren();$("downloads").replaceChildren();$("map-status").replaceChildren();$("map-download").hidden=true;$("routing-status").replaceChildren();$("routing-graph-controls").replaceChildren();$("routing-download").hidden=true;$("content-message").textContent="";}
  view(status.setup_required?"setup":"dashboard");
  if(!status.setup_required){
    if(status.admin){
      refreshCoreUpdate().catch(()=>{});
      try{await renderJobs();}catch(e){$("jobs").textContent="Job history unavailable: "+e.message;jobRenderSignature="";}
      await renderInstallationSummary();
      refreshLocalContent().catch(e=>{$("local-inventory").textContent=e.message;});
    }
    await renderModules();
    $("ag-catalog-heading").textContent=status.admin?"Applications":"Your apps";
    const deepLink=document.getElementById(location.hash.slice(1));if(deepLink&&fragmentSection()===portalSelection){if(location.hash.startsWith("#app-")&&!selectedApplication)openApplication(location.hash.slice(5),false);else{revealResource(deepLink);revealMaintenance(deepLink);deepLink.scrollIntoView();}}
    await refreshPreparedness();
    await refreshHouseholds();
  }
}
function chooseRoutingRegion(){
  selectResource("maps");
  window.dispatchEvent(new Event("aftergrid-choose-routing-region"));
}
async function routingNeedsRegion(){
  const data=await api("/api/admin/routing-data");
  return data.needs_region===true;
}
let moduleActionGeneration=0;
async function installApplication(id){
  if(id==="routing"&&await routingNeedsRegion()){
    chooseRoutingRegion();
    return false;
  }
  return queueModuleAction(id,"install");
}
async function queueModuleAction(id,action,body={},path="/api/admin/modules/"+id+"/"+action){
  await api(path,body);
  if(status?.admin){
    moduleActionGeneration++;
    pending.add(id);
    nextPanelCheck=0;
  }
  return true;
}
async function renderModules(){
    const roleAtRequest=!!status?.admin;
    const modules=await api("/api/modules");
    if(roleAtRequest!==!!status?.admin)return;
    portalModules=modules.map(m=>({id:m.id,name:m.name,status:m.status,admin_only:m.admin_only,accessible:launchable(m)}));
  renderModuleUpdateDashboard(modules);
    if(status.admin && status.selection_pending)renderWizard(modules);
    const openDetails=new Set([...$("catalog").querySelectorAll("article[id] details[open]")].map(d=>d.closest("article").id+"|"+d.querySelector("summary")?.textContent));
    const focusedFavorite=$("catalog").contains(document.activeElement)?document.activeElement.dataset.agFavorite:null;
    $("catalog").replaceChildren();
    renderPreparednessApps(modules);
    for(const mod of modules){
      if(!status?.admin&&!launchable(mod))continue;
      const card=document.createElement("article");card.id="app-"+mod.id;
      card.dataset.agModuleId=mod.id;card.dataset.agSearch=[mod.name,mod.description,mod.id,mod.category].join(" ").toLowerCase();card.dataset.agCategory=mod.category;card.dataset.agStatus=mod.status;
      for(const [tag,value] of [["small",mod.category],["h3",mod.name],["p",mod.description],["small",mod.status]]){
        const node=document.createElement(tag);node.textContent=value;node.className="ag-app-meta";if(tag==="h3"){node.prepend(portalIcon(moduleIcon(mod.id)));}card.append(node);
      }
      const open=document.createElement("button");open.type="button";open.dataset.agOpenApp=mod.id;open.textContent="View details";open.setAttribute("aria-label","View details for "+mod.name);open.addEventListener("click",()=>openApplication(mod.id));card.append(open);
      if(launchable(mod)){
        const favorite=document.createElement("button");
        favorite.type="button";
        favorite.dataset.agFavorite=mod.id;
        favorite.textContent="Favorite";
        favorite.setAttribute("aria-label","Favorite "+mod.name);
        favorite.setAttribute("aria-pressed",String(favoriteApps.has(mod.id)));
        favorite.addEventListener("click",()=>{
          if(favoriteApps.has(mod.id))favoriteApps.delete(mod.id);
          else favoriteApps.add(mod.id);
          try{localStorage.setItem(favoriteAppsKey,JSON.stringify([...favoriteApps]));}catch{}
          favorite.setAttribute("aria-pressed",String(favoriteApps.has(mod.id)));
          renderFavoriteApps(modules);
        });
        card.append(favorite);
      }
      const service=document.createElement("div");service.dataset.agAppSection="service";card.append(service);
      if(launchable(mod)){
        if(mod.id==="tak"){
          const host=mod.shared&&mod.lan_url?new URL(mod.lan_url).hostname:"127.0.0.1";
          const note=document.createElement("p");note.textContent="Native TAK client endpoints: "+host+":8446 (enrollment TLS), "+host+":8443 (Marti mTLS), "+host+":8089 (CoT mTLS). Import the trusted CA and enroll a client first.";service.append(note);
        }else{
          const link=document.createElement("a");
          const url=new URL(mod.shared&&mod.lan_url?mod.lan_url:location.href);if(mod.loopback_only)url.protocol="http:";url.port=mod.port;url.pathname="/";url.search="";url.hash="";
          link.href=mod.id==="routing"?"/maps":url.href;link.textContent=mod.id==="routing"?"Open route planner":mod.id==="maps"?"Open native tile viewer":"Open application";link.target="_blank";link.rel="noopener noreferrer";service.append(link);
        }
        if(mod.id==="maps"){const styled=document.createElement("a");styled.href="/maps";styled.textContent="Open styled offline map";service.append(styled);}
      }
      if(status.admin && mod.installable){
        const maintenance=document.createElement("div");maintenance.dataset.agAppSection="maintenance";card.append(maintenance);
        const advanced=document.createElement("div");advanced.dataset.agAppSection="advanced";card.append(advanced);
        if(mod.setup_note){const note=document.createElement("p");note.textContent=mod.id==="routing"?"Choose a region to download routes. Existing routing data is reused.":mod.setup_note;service.append(note);}
        if(["homebox","grocy","media","kolibri","notes"].includes(mod.id) && mod.status==="running" && !mod.shared){
          const setup=document.createElement("a");setup.href="/native-setup/"+mod.id;setup.textContent="Set up native account";service.append(setup);
        }
        if(mod.loopback_only && !mod.shared && !["homebox","grocy","media","kolibri","notes"].includes(mod.id) && !["127.0.0.1","localhost"].includes(location.hostname)){
          const note=document.createElement("small");note.textContent=mod.id==="meshmonitor"?"Save the generated credentials, select Share on LAN, then Open application and sign in. Native authentication remains required.":mod.id==="kopia"?"Save the generated backup credentials. If you need the native backup interface, select Share on LAN, then Open application and sign in.":mod.id==="tak"?"Local setup only. Use the native admin CLI over SSH forwards for 8446 and 8443, with the trusted CA.":mod.id==="kolibri"?"Local setup only. Forward both 8086 and 8087 over SSH; open http://127.0.0.1:8086.":mod.community_review?"Select Share on LAN to open this application from your device.":"Local setup only. SSH forward port "+mod.port+" and open http://127.0.0.1:"+mod.port;service.append(note);
        }
        if(mod.id==="tailscale" && mod.status==="running"){
          const reveal=document.createElement("button");reveal.type="button";reveal.textContent="Connect / check status";reveal.dataset.agReveal=reveal.textContent;
          const details=document.createElement("div");details.hidden=true;details.dataset.agCredential="";details.setAttribute("aria-live","polite");
          reveal.addEventListener("click",async()=>{
            if(!details.hidden){details.replaceChildren();details.hidden=true;reveal.textContent=reveal.dataset.agReveal;return;}
            if(location.protocol!=="https:"&&!["127.0.0.1","localhost"].includes(location.hostname)&&!await confirmPortalAction("The sign-in link travels over unencrypted HTTP. Continue only on your trusted LAN?"))return;
            reveal.disabled=true;
            const generation=credentialGeneration;
            try{
              const connection=await api("/api/admin/tailscale/status",{});
              if(generation!==credentialGeneration||!card.isConnected||!status?.admin||selectedApplication!==mod.id||portalSelection!=="apps")return;
              const labels={unavailable:"Connection status unavailable.",starting:"Tailscale is starting.",needs_login:"Sign in to your Tailscale account.",needs_approval:"Approve this device in your Tailscale account.",connected:"Signed in to Tailscale.",stopped:"Tailscale is stopped."};
              const message=document.createElement("p");message.textContent=connection.state==="connected"&&!connection.route?"Signed in to Tailscale. Remote access is not configured.":labels[connection.state]||labels.unavailable;details.replaceChildren(message);
              if(connection.state==="needs_login"&&typeof connection.login_url==="string"&&/^https:\/\/login\.tailscale\.com\/a\/[A-Za-z0-9]{1,128}$/.test(connection.login_url)){
                const login=document.createElement("a");login.href=connection.login_url;login.target="_blank";login.rel="noopener noreferrer";login.textContent="Sign in to Tailscale";details.append(login);
              }
              if(connection.state==="connected"&&connection.route){
                const routeNote=document.createElement("p");
                routeNote.textContent=connection.route==="advertised"?"Appliance route advertised. Approval and access are managed in Tailscale; connectivity is not verified.":connection.route==="disabled"?"Remote access is disabled.":"Route state needs review in Tailscale.";
                details.append(routeNote);
                const policy=document.createElement("a");policy.href="https://login.tailscale.com/admin/acls";policy.target="_blank";policy.rel="noopener noreferrer";policy.textContent="Manage Tailscale access controls";details.append(policy);
                const enabling=connection.route==="disabled";
                if(!enabling||typeof connection.appliance_route==="string"){
                  const routeButton=document.createElement("button");routeButton.type="button";routeButton.textContent=enabling?"Enable remote access":"Disable remote access";routeButton.disabled=pending.has(mod.id);
                  routeButton.addEventListener("click",async()=>{
                    const warning=enabling?"Confirm in Tailscale that only your intended users can reach the appliance's explicitly selected ports, no broad grant permits other services, and automatic route approval is disabled. AfterGrid will request the appliance route only. Approve it separately in Tailscale. Continue?":"Withdraw the appliance route? This may disconnect your current remote session.";
                    if(!await confirmPortalAction(warning)||generation!==credentialGeneration||!card.isConnected||!status?.admin)return;
                    routeButton.disabled=true;
                    try{await api("/api/admin/tailscale/route/"+(enabling?"enable":"disable"),{confirmed:true});details.replaceChildren();details.hidden=true;reveal.textContent=reveal.dataset.agReveal;await renderJobs();await renderModules();}
                    catch(e){if(card.isConnected&&status?.admin)error(e);routeButton.disabled=false;}
                  });
                  details.append(routeButton);
                }
              }
              details.hidden=false;reveal.textContent="Hide connection details";
            }catch(e){if(generation===credentialGeneration&&card.isConnected&&status?.admin)error(e);}
            finally{reveal.disabled=false;}
          });service.append(reveal,details);
        }
        if(mod.id==="meshmonitor" && mod.status==="running"){
          const reveal=document.createElement("button");reveal.textContent="Show initial MeshMonitor credentials";
          const credentials=document.createElement("pre");credentials.hidden=true;credentials.dataset.agCredential="";reveal.dataset.agReveal=reveal.textContent;
          reveal.addEventListener("click",async()=>{
            if(!credentials.hidden){credentials.textContent="";credentials.hidden=true;reveal.textContent="Show initial MeshMonitor credentials";return;}
            if(location.protocol!=="https:"&&!["127.0.0.1","localhost"].includes(location.hostname)&&!await confirmPortalAction("Initial credentials will travel over unencrypted HTTP. Continue only on a trusted LAN?"))return;
            try{const generation=credentialGeneration;const c=await api("/api/admin/meshmonitor/credentials",{});if(generation!==credentialGeneration||!card.isConnected||!status?.admin||selectedApplication&&selectedApplication!==mod.id)return;credentials.textContent="Username: "+c.username+"\nInitial password: "+c.initial_password+"\nIf changed in MeshMonitor, use your new password.";credentials.hidden=false;reveal.textContent="Hide credentials";}catch(e){error(e);}
          });service.append(reveal,credentials);
        }
        if(mod.id==="kopia" && mod.status==="running"){
          const reveal=document.createElement("button");reveal.textContent="Show backup credentials";
          const credentials=document.createElement("pre");credentials.hidden=true;credentials.dataset.agCredential="";reveal.dataset.agReveal=reveal.textContent;
          reveal.addEventListener("click",async()=>{
            if(!credentials.hidden){credentials.textContent="";credentials.hidden=true;reveal.textContent="Show backup credentials";return;}
            if(location.protocol!=="https:"&&!["127.0.0.1","localhost"].includes(location.hostname)&&!await confirmPortalAction("These backup credentials will travel over unencrypted HTTP. Continue only on your trusted LAN?"))return;
            try{const generation=credentialGeneration;const c=await api("/api/admin/kopia/credentials",{});if(generation!==credentialGeneration||!card.isConnected||!status?.admin||selectedApplication&&selectedApplication!==mod.id)return;credentials.textContent="Username: "+c.username+"\nUI password: "+c.ui_password+"\nRepository password: "+c.repository_password;credentials.hidden=false;reveal.textContent="Hide credentials";}
            catch(e){error(e);}
          });service.append(reveal,credentials);
        }
        const actionButtons=[];
        function lockActions(locked){
          for(const button of actionButtons)button.disabled=locked;
        }
        async function queueBackup(button,action,path){
          if(!button.isConnected||button.disabled||!status?.admin)return;
          lockActions(true);error("");
          try{
            await queueModuleAction(mod.id,action,{confirmed:true},path);
            button.textContent=action==="snapshot"?"Snapshot queued":"Verification queued";
          }catch(e){error(e);}finally{lockActions(pending.has(mod.id));}
        }
        const actions=mod.status==="not installed"?["install"]:mod.status==="running"?["stop","restart","uninstall"]:["start","install","stop","uninstall"];
        const backup=document.createElement("details"),backupTitle=document.createElement("summary");
        backupTitle.textContent="Backup source plan";
        const backupButton=document.createElement("button"),backupInfo=document.createElement("div");
        backupButton.type="button";backupButton.textContent="Read backup sources";
        backupButton.addEventListener("click",async()=>{
          backupButton.disabled=true;backupInfo.textContent="Reading reviewed Compose mounts…";
          try{
            const plan=await api("/api/admin/modules/"+mod.id+"/backup-plan");
            if(!status?.admin||!card.isConnected)return;
            backupInfo.replaceChildren();
            function line(value){const p=document.createElement("p");p.textContent=value;backupInfo.append(p);}
            line("Source plan only — no verified snapshot.");
            line(plan.guidance);
            for(const source of plan.sources)line(source.role+" · "+(source.kopia_path||"not included in native source plan")+" (container: "+source.container_path+")");
            if(plan.worker_secrets_required)line("Worker-generated secrets must be included separately for exact recovery; not visible in Kopia.");
          }catch(e){if(status?.admin&&card.isConnected)backupInfo.textContent=e.message;}
          finally{backupButton.disabled=false;}
        });
        backup.append(backupTitle,backupButton,backupInfo);
        if(["grocy","homebox","notes","meshmonitor","tak","kolibri","media"].includes(mod.id)&&["running","stopped"].includes(mod.status)){
          const snapshot=document.createElement("button");snapshot.type="button";snapshot.textContent="Create consistent snapshot";
          actionButtons.push(snapshot);snapshot.disabled=pending.has(mod.id);
          snapshot.addEventListener("click",async()=>{
            if(!await confirmPortalAction("Temporarily stop "+mod.name+" if running, create a Kopia snapshot, then restore its prior state. Confirm Kopia is connected, no other backups or native administration are active and no one is editing application files. This does not verify a restore or separate worker secrets. Continue?"))return;
            await queueBackup(snapshot,"snapshot");
          });backup.append(snapshot);
        }
        if(["grocy","homebox","notes","meshmonitor","tak","kolibri","media"].includes(mod.id)){
          const verify=document.createElement("button");verify.type="button";verify.textContent="Verify latest managed snapshot";
          actionButtons.push(verify);verify.disabled=pending.has(mod.id);
          verify.addEventListener("click",async()=>{
            if(!await confirmPortalAction("Restore the latest successful managed "+mod.name+" snapshot into a NEW private directory under /restore, then check application data. Live files are not replaced. Confirm space is available and no native backup administration is active. Restored files remain on disk for review. Continue?"))return;
            await queueBackup(verify,"verify-snapshot");
          });backup.append(verify);
        }
        if(["kiwix","maps","routing","media"].includes(mod.id)){
          for(const [action,label] of [["snapshot","Snapshot offline content"],["verify","Verify latest content snapshot"]]){
            const b=document.createElement("button");b.type="button";b.textContent=label;actionButtons.push(b);b.disabled=pending.has(mod.id);
            b.addEventListener("click",async()=>{
              const message=action==="snapshot"?"Finish all downloads, graph operations and external imports. AfterGrid pauses new managed content changes during snapshot, but external writes are not blocked. Large snapshots can take hours. Continue?":"Read every file from the latest managed content snapshot using Kopia. This may take hours and does not restore files or prove native startup. Continue?";
              if(!await confirmPortalAction(message))return;
              await queueBackup(b,action,"/api/admin/backups/content/"+mod.id+"/"+action);
            });backup.append(b);
          }
        }
        maintenance.append(backup);
        const versions=document.createElement("details");
        const summary=document.createElement("summary");summary.textContent="Image versions and update history";
        const info=document.createElement("div"),check=document.createElement("button");check.type="button";check.textContent="Read local versions";
        check.addEventListener("click",async()=>{
          check.disabled=true;info.textContent="Reading local Docker image information…";
          try{
            const result=await api("/api/admin/modules/"+mod.id+"/versions");
            if(!status?.admin||!card.isConnected)return;
            info.replaceChildren();
            for(const service of result.services){
              const section=document.createElement("div");
              for(const value of [service.service+" — "+service.comparison,"Reviewed target: "+service.configured_image,"Installed image IDs: "+(service.installed_image_ids.join(", ")||"none"),"Local target ID: "+(service.local_target_image_id||"not present or unknown")]){
                const p=document.createElement("p");p.textContent=value;section.append(p);
              }
              info.append(section);
            }
            const note=document.createElement("p");note.textContent="Local comparison only. No registry check. A matching image does not prove the latest upstream version.";info.append(note);
            if(!result.manual_update_supported){const n=document.createElement("p");n.textContent=mod.id==="routing"?"Routing image updates are deferred until graph compatibility and recovery are validated.":"Native image updates are not available for this application yet.";info.append(n);}
            for(const entry of result.history){const p=document.createElement("p");p.textContent="Update #"+entry.id+" · "+new Date(entry.created*1000).toLocaleString()+" · "+entry.state+" · "+entry.stage;info.append(p);}
          }catch(e){if(status?.admin&&card.isConnected)info.textContent=e.message;}
          finally{check.disabled=false;}
        });
        const registry=document.createElement("button");registry.type="button";registry.textContent="Check configured registry image (internet)";
        const registryInfo=document.createElement("div");
        registry.addEventListener("click",async()=>{
          if(!await confirmPortalAction("Contact the image registry for this reviewed reference? No image layers will be downloaded or containers changed."))return;
          registry.disabled=true;registryInfo.textContent="Reading registry metadata…";
          try{
            const result=await api("/api/admin/modules/"+mod.id+"/registry-check",{});
            if(!status?.admin||!card.isConnected)return;
            registryInfo.replaceChildren();
            for(const value of [result.comparison,"Configured reference: "+result.configured_image,
              "Docker platform: "+(result.platform||"unknown"),"Remote image config digest: "+(result.registry_config_digest||"unknown"),
              "Checked: "+new Date(result.checked_at*1000).toLocaleString(),
              result.digest_pinned?"Digest-pinned initial image; use the shared update action for a newer upstream version.":"Checks the configured tag only, not newer upstream release tags.",
              result.detail||"Different digests do not prove a newer or compatible release."]){
              const p=document.createElement("p");p.textContent=value;registryInfo.append(p);
            }
          }catch(e){if(status?.admin&&card.isConnected)registryInfo.textContent=e.message;}
          finally{registry.disabled=false;}
        });
        const upstream=document.createElement("button");upstream.type="button";upstream.textContent="Check for updates";
        const releaseInfo=document.createElement("div");
        upstream.addEventListener("click",()=>checkModuleRelease(mod.id,upstream,releaseInfo,card));
        const imageDetails=document.createElement("details"),imageHeading=document.createElement("summary");
        imageHeading.textContent="Advanced image information";imageDetails.append(imageHeading,check,info,registry,registryInfo);
        summary.textContent="Application updates";
        versions.append(summary,upstream,releaseInfo,imageDetails);
        maintenance.append(versions);
        if(mod.shared && mod.lan_url){
          const note=document.createElement("p");note.textContent="LAN URL: "+mod.lan_url+(mod.lan_dns?" — local DNS must point to the server.":" — reserve the server IP for stable links.")+(mod.id==="tak"?" TLS; enroll with the trusted CA.":" HTTP is unencrypted.");service.append(note);
        }else if(mod.share_available){
          const note=document.createElement("p");note.textContent=(mod.lan_dns?"Add a local DNS record for "+new URL(mod.lan_url).hostname+". ":"")+(["meshmonitor","kopia"].includes(mod.id)?"Save the generated credentials before sharing, then sign in to the native application. ":"Complete native account setup before sharing. ")+"LAN URL: "+mod.lan_url;service.append(note);
        }else if(["homebox","grocy","kopia","meshmonitor","tak","kolibri","media","notes"].includes(mod.id)){
          const note=document.createElement("small");note.textContent="LAN sharing needs a private LAN bind configured on the server; see the LAN setup guide.";service.append(note);
        }
        if(mod.shared && mod.status!=="not installed")actions.push("unshare");
        else if(mod.share_available&&mod.status==="running")actions.push("share");
        const controls=document.createElement("div");controls.className="controls";const removalControls=document.createElement("div");removalControls.className="controls";
        for(const action of actions){
          const b=document.createElement("button");b.textContent=action==="share"?"Share on LAN":action==="unshare"?"Return to local-only":action==="uninstall"?"Uninstall":action;b.addEventListener("click",async()=>{
            if(action==="share"){
              const warning=mod.id==="homebox"?"Confirm you created your Homebox account. Sharing closes public registration.":mod.id==="grocy"?"Confirm you changed Grocy's default administrator password.":mod.id==="meshmonitor"?"MeshMonitor has a generated administrator password and disables anonymous access. Save the initial credentials (or use your existing native password), then sign in after sharing. Review native users and permissions before adding radios.":mod.id==="tak"?"Confirm native administrator enrollment and secure storage of the CA and credentials. Only authenticated TLS endpoints will be shared.":mod.id==="kolibri"?"Confirm Kolibri facility and administrator setup is complete and learner permissions are configured.":mod.id==="media"?"Confirm Jellyfin setup is complete, administrator password is set, remote access is disabled and local library permissions are configured.":mod.id==="notes"?"Confirm DokuWiki native setup is complete, ACLs are enabled, Closed Wiki is selected, public registration is disabled and users have appropriate access.":mod.community_review?"This reviewed application has no native account. Anyone on the trusted LAN can open it.":"Kopia uses its generated native administrator password. Keep it private.";
              if(!await confirmPortalAction(warning+" "+(mod.lan_dns?"Confirm local DNS is configured. ":"")+(mod.id==="tak"?"Continue only on a trusted LAN?":"LAN HTTP is unencrypted. Continue only on a trusted LAN?")))return;
            }
            if(action==="unshare"&&!await confirmPortalAction("Restart "+mod.name+" for local access only? Other devices will lose access. App data will be kept.","Return to local-only",b))return;
            if(action==="uninstall"&&!await confirmPortalAction("Uninstall "+mod.name+"? Its data will stay on this server.","Uninstall",b))return;
            if(!b.isConnected||b.disabled||!status?.admin)return;
            lockActions(true);error("");
            try{
              const queued=action==="install"?await installApplication(mod.id):await queueModuleAction(mod.id,action);
              if(queued){
                const label={install:"Install",start:"Start",stop:"Stop",restart:"Restart",uninstall:"Uninstall",share:"LAN sharing",unshare:"Local access"}[action];
                b.textContent=label+" queued";
              }
            }catch(e){error(e);}finally{lockActions(pending.has(mod.id));}
          });
          actionButtons.push(b);
          b.disabled=pending.has(mod.id);
          (action==="uninstall"?removalControls:controls).append(b);
        }
        service.append(controls);
        if(pending.has(mod.id)){
          const note=document.createElement("p");note.textContent="Action in progress. See Recent jobs.";service.append(note);
        }
        if(removalControls.children.length){const warning=document.createElement("p");warning.textContent="Uninstalling keeps your app data on this server.";advanced.append(warning,removalControls);}else advanced.remove();
      }
      for(const details of card.querySelectorAll("details"))details.open=openDetails.has(card.id+"|"+details.querySelector("summary")?.textContent);
      $("catalog").append(card);
    }
    syncCatalogFilters(status?.admin?modules:modules.filter(launchable));syncApplicationView();applyCatalogFilters();
    if(focusedFavorite)$("app-"+focusedFavorite)?.querySelector("[data-ag-favorite]")?.focus({preventScroll:true});
}
const releaseModuleIds=new Set(["kiwix","homebox","grocy","media","kolibri","meshmonitor","tailscale","kopia","maps","routing","notes","tak"]);
let moduleUpdateSignature="",moduleUpdateGeneration=0;
function renderReleaseHistory(result,root,scope){
  const changes=Array.isArray(result.changes)?result.changes.filter(row=>row.version!==result.latest_version):[];
  if(!changes.length&&(!result.history_status||["not_needed","available"].includes(result.history_status)))return;
  const section=document.createElement("div"),heading=document.createElement("h4");
  heading.textContent="Earlier releases since "+scope;section.append(heading);
  if(result.history_status!=="available"){
    const note=document.createElement("p");
    note.textContent="Release history may be incomplete. See the upstream release page for more details.";
    section.append(note);
  }
  for(const change of changes){
    const title=document.createElement("h5"),body=document.createElement("div");
    title.textContent=change.version;
    body.className="ag-release-notes";
    body.textContent=change.notes||"No release notes were supplied.";
    if(change.truncated)body.textContent+="\nAdditional notes on GitHub.";
    section.append(title,body);
  }
  root.append(section);
}
function renderModuleRelease(result,root){
  root.replaceChildren();
  const line=value=>{const p=document.createElement("p");p.textContent=value;root.append(p);};
  line("Configured version: "+result.configured_version);
  line(result.installed_matches_reference?"Installed image matches the local configured reference.":"Installed version is not confirmed by the local image.");
  if(result.runtime_version?.status==="observed"){
    line("Running application version: "+result.runtime_version.version);
    if(result.runtime_version.matches_configured===false)line("Running version differs from the configured version. Review before updating.");
  }else if(result.runtime_version?.status==="unavailable")line("Running application version could not be verified.");
  line("Latest upstream release: "+result.latest_version);
  if(result.comparison==="newer"){
    const review=result.image_review;
    line(review?.update_available?"Update available from the application publisher.":review?.status==="available"?"Image available, but this application is not ready to update."
      :review?.status==="not_reviewed"?"This application's image naming convention is not yet reviewed."
      :"Image availability could not be confirmed. Your installed application is unchanged.");
  }else line(result.comparison==="current"?"Configured version matches the latest upstream release.":"Configured version is ahead of the latest upstream release.");
  const notes=document.createElement("details"),heading=document.createElement("summary"),body=document.createElement("div");
  heading.textContent="What's new";body.className="ag-release-notes";
  body.textContent=result.notes||"No release notes were supplied.";
  if(result.notes_truncated)body.textContent+="\n\nAdditional notes on GitHub.";
  const link=document.createElement("a");link.href=result.release_url;link.target="_blank";link.rel="noopener noreferrer";link.textContent="Full upstream release notes";
  notes.append(heading,body);
  renderReleaseHistory(result,notes,"configured version");
  notes.append(link);root.append(notes);
  if(result.comparison==="newer"&&result.image_review?.update_available){
    const update=document.createElement("button");update.type="button";update.textContent="Install update";
    update.addEventListener("click",()=>{
      const choice=document.createElement("div");choice.className="controls";
      const prompt=document.createElement("p");prompt.textContent="Back up before updating to "+result.latest_version+"? The application will restart. Other applications stay running. Follow the publisher’s upgrade instructions; database changes may not be reversible.";
      choice.append(prompt);update.hidden=true;
      const submit=async backup=>{
        for(const b of choice.querySelectorAll("button"))b.disabled=true;
        try{await api("/api/admin/modules/"+result.module+"/update",{version:result.latest_version,backup});choice.remove();line("Update queued. See Recent jobs.");nextPanelCheck=0;}
        catch(e){line(e.message);for(const b of choice.querySelectorAll("button"))b.disabled=false;}
      };
      if(result.image_review.backup_supported){const b=document.createElement("button");b.textContent="Back up and update";b.onclick=()=>submit(true);choice.append(b);}
      else {const p=document.createElement("p");p.textContent="Managed backup is unavailable for this application. Use its native backup instructions.";choice.append(p);}
      const skip=document.createElement("button");skip.textContent="Update without backup";skip.onclick=()=>submit(false);choice.append(skip);
      const cancel=document.createElement("button");cancel.textContent="Cancel";cancel.onclick=()=>{choice.remove();update.hidden=false;};choice.append(cancel);root.append(choice);
    });root.append(update);
  }
}
async function checkModuleRelease(id,button,root,owner){
  if(!status?.admin||button.disabled||!releaseModuleIds.has(id))return;
  button.disabled=true;root.textContent="Checking upstream releases…";
  try{
    const result=await api("/api/admin/modules/"+id+"/release-check",{});
    if(status?.admin&&owner.isConnected){
      renderModuleRelease(result,root);
      const name=owner.querySelector("h4")?.textContent||id;
      const notice=result.comparison==="newer"?result.image_review?.update_available
        ?"Update available: "+result.latest_version
        :"Newer release "+result.latest_version+"; update readiness not confirmed"
        :result.comparison==="current"?"Configured version matches latest release"
        :result.comparison==="ahead"?"Configured version ahead of latest release":"Release comparison unavailable";
      setUpdateNotice("modules",name+": "+notice,id);
    }
  }catch(e){if(status?.admin&&owner.isConnected){
    root.textContent="Unable to check upstream releases. Your installed application is unchanged.";
    setUpdateNotice("modules",id+": Release check unavailable",id);
  }}
  finally{button.disabled=false;}
}
function automaticUpdateControl(mod){
  const panel=document.createElement("details"),summary=document.createElement("summary"),label=document.createElement("label"),select=document.createElement("select"),save=document.createElement("button"),message=document.createElement("p"),notice=document.createElement("p");
  panel.dataset.autoUpdate=mod.id;summary.textContent="Automatic updates";label.textContent="Update policy";
  for(const [value,text] of [["off","Off"],["backup","Weekly — back up first"],["skip","Weekly — without backup"]]){
    const option=document.createElement("option");option.value=value;option.textContent=text;select.append(option);
  }
  label.append(select);save.type="button";save.textContent="Save";save.disabled=select.disabled=true;
  notice.textContent="Updates may briefly restart this app. Failed or uncertain updates pause the policy.";
  message.setAttribute("role","status");message.textContent="Open to view saved settings.";
  panel.append(summary,label,notice,save,message);
  const allowed=()=>status?.admin&&!status.recovery_core_only&&!status.recovery_offline&&!status.recovery_maintenance&&panel.isConnected;
  let loading=false;
  function show(row){
    select.value=row?.enabled?(row.backup?"backup":"skip"):"off";
    const state=row?.result||"not checked";
    message.textContent=(row?.enabled?"Enabled. ":"Off. ")+
      (state==="not checked"?"":state==="queued"||state==="running"?"Update "+state+".":state==="failed"||state==="interrupted"||state==="unknown"?"Update paused; review Activity.":"Last result: "+state+".");
    const active=["queued","running","dispatching"].includes(state);
    for(const option of select.options)option.disabled=option.value!=="off"&&(active||mod.status!=="running");
    select.disabled=save.disabled=!allowed();
  }
  panel.addEventListener("toggle",async()=>{
    if(!panel.open||loading||!allowed())return;
    loading=true;save.disabled=select.disabled=true;message.textContent="Loading saved settings…";
    try{
      const policy=await api("/api/admin/application-update-policy");
      if(!allowed()||!panel.open)return;
      if(!policy.execution_enabled||!policy.available?.includes(mod.id)){message.textContent="Automatic updates unavailable.";return;}
      show(policy.applications?.[mod.id]);
    }catch(e){if(allowed())message.textContent="Automatic update settings unavailable.";}
    finally{loading=false;}
  });
  save.addEventListener("click",async()=>{
    if(!allowed()||loading||save.disabled)return;
    const choice=select.value;loading=true;save.disabled=select.disabled=true;
    try{
      const row=await api("/api/admin/application-update-policy",{module:mod.id,enabled:choice!=="off",backup:choice==="backup",confirmed:true});
      if(allowed())show(row);
    }catch(e){if(allowed()){message.textContent=e.message;save.disabled=select.disabled=false;}}
    finally{loading=false;}
  });
  return panel;
}
function renderModuleUpdateDashboard(modules){
  const root=$("module-update-list"),all=$("module-update-check-all");
  const installed=status?.admin?modules.filter(m=>m.status!=="not installed"&&releaseModuleIds.has(m.id)):[];
  for(const id of updateNotices.modules.keys())if(!installed.some(m=>m.id===id))updateNotices.modules.delete(id);
  const restricted=!!(status?.recovery_core_only||status?.recovery_offline||status?.recovery_maintenance);
  const signature=JSON.stringify([restricted,installed.map(m=>[m.id,m.name,m.status])]);
  if(signature===moduleUpdateSignature&&status?.admin)return;
  moduleUpdateSignature=signature;moduleUpdateGeneration++;
  root.replaceChildren();all.disabled=!installed.length;
  $("module-update-message").textContent=installed.length?"":"No installed applications with reviewed release sources.";
  for(const mod of installed){
    const row=document.createElement("article"),name=document.createElement("h4"),controls=document.createElement("div"),
          check=document.createElement("button"),details=document.createElement("button"),info=document.createElement("div");
    row.dataset.releaseModule=mod.id;name.textContent=mod.name;controls.className="controls";
    check.type=details.type="button";check.textContent="Check for updates";check.dataset.releaseCheck=mod.id;
    details.textContent="Manage app";details.addEventListener("click",()=>openApplication(mod.id));
    check.addEventListener("click",()=>checkModuleRelease(mod.id,check,info,row));
    info.dataset.releaseInfo=mod.id;info.setAttribute("role","status");info.textContent="Not checked.";
    controls.append(check,details);row.append(name,controls,info);
    if(!restricted&&!['routing','tak'].includes(mod.id))row.append(automaticUpdateControl(mod));
    root.append(row);
  }
}
$("module-update-check-all").addEventListener("click",async()=>{
  const button=$("module-update-check-all"),root=$("module-update-list"),message=$("module-update-message");
  if(!status?.admin||button.disabled)return;
  const generation=moduleUpdateGeneration;
  const rows=[...root.querySelectorAll("[data-release-module]")];button.disabled=true;
  try{
    for(let i=0;i<rows.length;i++){
      if(!status?.admin||generation!==moduleUpdateGeneration)return;
      const row=rows[i];message.textContent="Checking applications "+(i+1)+" of "+rows.length+"…";
      await checkModuleRelease(row.dataset.releaseModule,row.querySelector("[data-release-check]"),row.querySelector("[data-release-info]"),row);
    }
    if(status?.admin&&generation===moduleUpdateGeneration)message.textContent="Release checks finished. Review each result.";
  }finally{if(generation===moduleUpdateGeneration)button.disabled=!rows.length;}
});
let reviewedUpdate=null,coreUpdateBusy=false,coreUpdateChoice=null;
let coreStatusRequest=null,coreStatusChecked=0,coreStatusWatch=false,coreStatusError=null;
const coreStableVersion=/^(?:0|[1-9][0-9]{0,5})\.(?:0|[1-9][0-9]{0,5})\.(?:0|[1-9][0-9]{0,5})$/;
const coreFailureMessages={
  approval_changed:"The reviewed release approval changed.",
  approval_unavailable:"The release approval could not be verified.",
  archive_invalid:"The release files failed integrity verification.",
  download_failed:"The release could not be downloaded.",
  storage_full:"The appliance ran out of storage space.",
  memory_exhausted:"The update process ran out of memory.",
  configuration_changed:"The installed configuration differs from the reviewed update requirements.",
  scope_incompatible:"This release changes files that the installed updater cannot upgrade. A reviewed upgrade path is needed.",
  staging_invalid:"The private update storage needs administrator inspection.",
  docker_failed:"A required container operation failed.",
  inspection_required:"Existing update or recovery state needs inspection."
};
function coreFailureMessage(r){
  const operation=r.apply_state==="failed"?"apply":r.prepare_state==="failed"?"prepare":null;
  if(!operation)return "";
  const code=r[operation+"_failure_reason"];
  return Object.hasOwn(coreFailureMessages,code)?coreFailureMessages[code]:"";
}
const coreLogLabels={
  checking_updater:"Checking updater compatibility",downloading_updater:"Downloading required updater",
  verifying_updater:"Verifying replacement updater",checking_release:"Checking release approval",downloading_release:"Downloading release archive",
  checking_archive:"Checking archive and source",building_images:"Preparing portal and worker",
  images_built:"Portal and worker ready for testing",retaining_previous:"Retaining previous images",
  prepared:"Update prepared",checking_installation:"Checking installation prerequisites",
  testing_candidate:"Testing candidate in isolation",candidate_tested:"Candidate test completed",
  installing_candidate:"Installing candidate",checkpointing:"Capturing rollback checkpoint",
  starting_candidate:"Starting candidate",verifying_candidate:"Verifying installed candidate",
  restoring_previous:"Restoring previous version",installed:"Update installed",
  rolled_back:"Previous version restored",failed:"Update failed"
};
let currentCoreLog=[],selectedCoreLog=null,selectedCoreLogTitle="";
function renderCoreLog(){
  const rows=selectedCoreLog===null?currentCoreLog:selectedCoreLog;
  const lines=(Array.isArray(rows)?rows:[]).filter(row=>row&&Number.isSafeInteger(row.time)&&row.time>0&&Object.hasOwn(coreLogLabels,row.step)).map(row=>
    new Date(row.time*1000).toLocaleString()+"  "+coreLogLabels[row.step]+(Object.hasOwn(coreFailureMessages,row.reason)?" — "+coreFailureMessages[row.reason]:""));
  const field=$("core-update-log-text"),value=lines.join("\n");
  if(field.value!==value){
    field.value=value;
    $("core-update-log-message").textContent="";
  }
  $("core-update-log-title").textContent=selectedCoreLog===null?"Current update":selectedCoreLogTitle;
  $("core-update-log-copy").disabled=!lines.length;
  $("core-update-log-current").hidden=selectedCoreLog===null;
  if(!lines.length)$("core-update-log-message").textContent="No recorded steps available. Older attempts may have incomplete logs.";
  else if($("core-update-log-message").textContent==="No recorded steps available. Older attempts may have incomplete logs.")$("core-update-log-message").textContent="";
}
function readCoreLog(r){
  if(Array.isArray(r.update_log))currentCoreLog=r.update_log;
  else if(r.status_available!==false)currentCoreLog=[];
  renderCoreLog();
}
function showCoreLog(item){
  selectedCoreLog=Array.isArray(item.log)?item.log:[];
  selectedCoreLogTitle=item.title;
  $("core-update-log-message").textContent="";
  selectSystem("core");
  $("core-update-log").open=true;
  renderCoreLog();
  $("core-update-log").scrollIntoView({block:"nearest"});
  $("core-update-log-text").focus({preventScroll:true});
}
$("core-update-log-current").addEventListener("click",()=>{
  selectedCoreLog=null;
  $("core-update-log-message").textContent="";
  renderCoreLog();
  $("core-update-log-text").focus();
});
$("core-update-log-copy").addEventListener("click",async()=>{
  const field=$("core-update-log-text");
  if(!status?.admin||!field.value)return;
  try{
    if(navigator.clipboard&&window.isSecureContext)await navigator.clipboard.writeText(field.value);
    else{field.focus();field.select();if(!document.execCommand("copy"))throw Error("Copy unavailable");}
    $("core-update-log-message").textContent="Log copied.";
  }catch{field.focus();field.select();$("core-update-log-message").textContent="Select and copy the log from the text field.";}
});
function coreUpdateStatusKey(r){
  return JSON.stringify([r.installed_version,r.prepare_state,r.apply_state,r.outcome,r.phase,r.candidate?.candidate_sha256,r.host_reconciliation_required,r.prepare_failure_reason,r.apply_failure_reason]);
}
function maybeRefreshCoreUpdate(force=false){
  if(!status?.admin||coreUpdateBusy||coreStatusRequest||$("dashboard").hidden)return;
  const visible=portalSelection==="activity"||portalSelection==="all"||(portalSelection==="system"&&["core","all"].includes(systemSelection));
  // Poll locally even on other pages, but less often when idle.
  if(document.hidden)return;
  if(!force&&Date.now()-coreStatusChecked<(visible||coreStatusWatch?10000:30000))return;
  refreshCoreUpdate(true).catch(()=>{});
}
function refreshCoreUpdate(automatic=false){
  if(coreStatusRequest)return coreStatusRequest;
  coreStatusChecked=Date.now();
  coreStatusRequest=readCoreUpdateStatus(automatic).finally(()=>{coreStatusRequest=null;});
  return coreStatusRequest;
}
async function readCoreUpdateStatus(automatic){
  const button=$("core-update-refresh"),result=$("core-update-result");
  button.disabled=true;
  try{
    const r=await api("/api/admin/core-update/status");
    if(!status?.admin)return;
    if(r.status_available===false)throw Error("Local update status unavailable");
    reviewedUpdate=r;
    readCoreLog(r);
    const key=coreUpdateStatusKey(r);
    if(coreStatusError&&automatic&&coreStatusError.key===null)coreStatusError.key=key;
    if(!automatic||coreStatusError?.key!==key)coreStatusError=null;
    const terminal=["promoted","rolled_back"].includes(r.outcome);
    const controls=$("core-update-controls"),select=$("core-update-release");
    controls.hidden=!r.activation_enabled&&!terminal;
    coreStatusWatch=!!coreStatusError||r.prepare_state==="running"||r.apply_state==="running"||r.phase==="updating";
    if(coreStableVersion.test(r.installed_version||"")){
      $("version").textContent=r.installed_version;
      status.version=r.installed_version;
    }
    const selected=select.value;
    const stableVersion=coreStableVersion;
    const releases=(r.releases||[]).filter(commit=>/^[a-f0-9]{40}$/.test(commit)&&stableVersion.test(r.release_versions?.[commit]||""));
    const options=JSON.stringify(releases.map(commit=>[commit,r.release_versions[commit]]));
    if(select.dataset.options!==options){
      select.replaceChildren();
      for(const commit of releases){
        const option=document.createElement("option");option.value=commit;option.textContent="AfterGrid "+r.release_versions[commit];select.append(option);
      }
      select.dataset.options=options;
    }
    if(releases.includes(selected))select.value=selected;
    $("core-update-installed").textContent=r.installed_version||"Unknown";
    const candidateVersion=r.candidate?.version;
    $("core-update-prepared").textContent=stableVersion.test(candidateVersion||"")?"Prepared update: AfterGrid "+candidateVersion:"";
    const readyToInstall=r.activation_enabled&&r.candidate&&r.prepare_state==="finished"&&!r.apply_state&&!r.outcome;
    const idle=!r.maintenance_active&&r.phase==="idle"&&!r.host_reconciliation_required;
    const fresh=r.activation_enabled&&idle&&!!select.value&&!r.prepare_state&&!r.candidate&&!r.apply_state&&!r.outcome;
    const canChoose=idle&&(fresh||readyToInstall);
    const backedUp=readyToInstall&&r.phase==="sealed"&&!!r.inventory_sha256;
    const choice=coreUpdateChoice;
    if(choice&&(!canChoose||choice.commit!==(r.candidate?.commit||select.value)||choice.digest!==(r.candidate?.candidate_sha256||null)))coreUpdateChoice=null;
    select.disabled=coreUpdateBusy||!!r.candidate||!!coreUpdateChoice;
    $("core-update-prepare").hidden=!canChoose||!!coreUpdateChoice;
    $("core-update-prepare").disabled=coreUpdateBusy||!canChoose;
    $("core-update-backup-choice").hidden=!canChoose||!coreUpdateChoice;
    for(const id of ["core-update-backup","core-update-skip-backup","core-update-cancel-choice"])$(id).disabled=coreUpdateBusy||!canChoose||!coreUpdateChoice;
    $("core-update-apply").hidden=!backedUp;
    $("core-update-apply").disabled=coreUpdateBusy||!backedUp;
    $("core-update-release-maintenance").disabled=coreUpdateBusy||!terminal||r.phase!=="sealed";
    const message=r.host_reconciliation_required
      ?"Update maintenance requires inspection. Do not retry or rebuild containers manually."
      :r.apply_state==="running"?"Installing reviewed update. The portal may reconnect; independent applications remain running."
      :r.outcome==="promoted"?"Reviewed update installed. Finish maintenance to resume administration."
      :r.outcome==="rolled_back"?"Previous version restored. Finish maintenance after reviewing the outcome."
      :r.prepare_state==="running"?"Preparing reviewed update… Status updates automatically."
      :r.prepare_state==="failed"?"Update preparation failed. Do not retry. Review the update log."
      :r.apply_state==="failed"?"Update installation failed. Do not retry. Review the update log."
      :r.outcome==="requires_inspection"?"Update outcome unknown. Do not retry. Review the update log."
      :r.phase==="sealed"&&r.candidate?"Protected recovery inventory sealed. Review and install the prepared update."
      :r.maintenance_active?"Recovery maintenance is active. Finish or inspect the current capture."
      :r.candidate?"Update ready. Select Install update to continue."
      :r.activation_enabled?(releases.length?"Choose a version to install.":"No versioned update is available from this installed updater."):"No approved core update is available. Your applications remain independently managed.";
    const reason=coreFailureMessage(r);
    const needsReview=r.host_reconciliation_required||r.prepare_state==="failed"||r.apply_state==="failed"||r.outcome==="requires_inspection";
    $("core-update-help").hidden=!needsReview;
    const shown=reason?message+" "+reason:coreStatusError?.message||message;
    if(result.textContent!==shown)result.textContent=shown;
    const changed=!updateNotices.core?.startsWith(shown+" · Checked ");
    setUpdateNotice("core",shown);
    if(changed&&(terminal||needsReview))$("ag-update-notices").open=true;
    setNotificationSource("updates",Array.isArray(r.notifications)?r.notifications:[]);
  }catch(e){reviewedUpdate=null;$("core-update-controls").hidden=true;if(status?.admin){coreStatusWatch=true;$("core-update-help").hidden=false;result.textContent="Core update status unavailable. Reconnecting automatically; do not retry a possibly submitted update.";if(!updateNotices.core)setUpdateNotice("core",result.textContent);}}
  finally{button.disabled=coreUpdateBusy;}
}
$("core-update-refresh").addEventListener("click",()=>refreshCoreUpdate());
$("core-update-discover").addEventListener("click",async()=>{
  const button=$("core-update-discover"),message=$("core-release-status"),details=$("core-release-notes");
  if(!status?.admin||button.disabled)return;
  button.disabled=true;details.hidden=true;details.open=false;message.textContent="Checking GitHub releases…";
  try{
    const r=await api("/api/admin/core-update/discover",{});
    if(!status?.admin)return;
    $("core-update-installed").textContent=r.installed_version;
    message.textContent=r.comparison==="newer"?"AfterGrid "+r.latest_version+" is published."
      :r.comparison==="current"?"You are on the latest published version."
      :"Your installed version is newer than the latest published release.";
    $("core-release-notes-text").textContent=r.notes+(r.notes_truncated?"\n\nAdditional notes on GitHub.":"");
    renderReleaseHistory(r,$("core-release-notes-text"),"installed version");
    $("core-release-link").href=r.release_url;
    details.hidden=false;
    await refreshCoreUpdate();
    if(r.approval_status==="unavailable")message.textContent+=" Update approval could not be checked.";
    else if(r.comparison==="newer"&&!Object.values(reviewedUpdate?.release_versions||{}).includes(r.latest_version))
      message.textContent+=" Not yet approved for installation through this updater.";
    setUpdateNotice("release",message.textContent);
  }catch(e){if(status?.admin){message.textContent="Unable to check GitHub releases. Your installed system is unchanged.";setUpdateNotice("release",message.textContent);}}
  finally{button.disabled=false;}
});
function confirmCoreUpdate(trigger,message){
  return coreUpdateBusy?false:confirmPortalAction(message,trigger.textContent,trigger);
}

async function coreUpdateAction(fn){
  if(coreUpdateBusy)return;
  coreUpdateBusy=true;
  for(const id of ["core-update-prepare","core-update-backup","core-update-skip-backup","core-update-cancel-choice","core-update-apply","core-update-release-maintenance","core-update-release","core-update-discover","core-update-refresh"])$(id).disabled=true;
  try{await fn();coreUpdateBusy=false;await refreshCoreUpdate();}
  catch(e){
    const message="Update step not confirmed: "+e.message+". Status will refresh automatically; do not retry.";
    coreStatusError={key:reviewedUpdate?coreUpdateStatusKey(reviewedUpdate):null,message};
    reviewedUpdate=null;coreStatusWatch=true;
    coreStatusError.key=null;
    $("core-update-result").textContent=message;setUpdateNotice("core",message);
  }
  finally{coreUpdateBusy=false;$("core-update-discover").disabled=false;$("core-update-refresh").disabled=false;}
}
function closeCoreUpdateChoice(){
  coreUpdateChoice=null;
  $("core-update-backup-choice").hidden=true;
}
$("core-update-prepare").addEventListener("click",()=>{
  const r=reviewedUpdate,commit=r?.candidate?.commit||$("core-update-release").value;
  const version=r?.candidate?.version||r?.release_versions?.[commit];
  if(coreUpdateBusy||!status?.admin||!r?.activation_enabled||r.maintenance_active||r.phase!=="idle"||
      r.apply_state||r.outcome||!(/^[a-f0-9]{40}$/).test(commit||"")||!coreStableVersion.test(version||""))return;
  if(r.candidate?r.prepare_state!=="finished":r.prepare_state||!r.releases?.includes(commit))return;
  coreUpdateChoice={commit,version,digest:r.candidate?.candidate_sha256||null};
  $("core-update-choice-text").textContent="Back up before installing AfterGrid "+version+"? Other applications will keep running.";
  $("core-update-release").disabled=true;
  $("core-update-prepare").hidden=true;
  $("core-update-backup-choice").hidden=false;
  for(const id of ["core-update-backup","core-update-skip-backup","core-update-cancel-choice"])$(id).disabled=false;
  $("core-update-backup").focus();
});
$("core-update-cancel-choice").addEventListener("click",async()=>{
  if(coreUpdateBusy)return;
  closeCoreUpdateChoice();
  await refreshCoreUpdate();
  if(!$("core-update-prepare").hidden)$("core-update-prepare").focus();
});
async function guidedCoreStatus(){
  if(!status?.admin)throw Error("Administrator session ended");
  const r=await api("/api/admin/core-update/status");
  if(status?.admin&&r.status_available!==false)readCoreLog(r);
  if(!status?.admin||!r.activation_enabled||r.host_reconciliation_required||r.apply_state||r.outcome)
    throw Error("Update is unavailable or needs inspection");
  return r;
}
function matchesGuidedCandidate(r,choice){
  return r.prepare_state==="finished"&&r.candidate?.commit===choice.commit&&
    r.candidate?.version===choice.version&&/^[a-f0-9]{64}$/.test(r.candidate?.candidate_sha256||"")&&
    (!choice.digest||r.candidate.candidate_sha256===choice.digest);
}
async function waitGuidedCandidate(choice){
  for(let i=0;i<360;i++){
    const r=await guidedCoreStatus();
    if(r.maintenance_active||r.phase!=="idle")throw Error("Maintenance changed during preparation");
    if(matchesGuidedCandidate(r,choice))return r;
    if(r.prepare_state==="failed"||r.prepare_state==="finished"||
       (r.candidate&&r.candidate.commit!==choice.commit))throw Error("Preparation did not confirm the selected release");
    $("core-update-result").textContent="Preparing AfterGrid "+choice.version+"…";
    await new Promise(resolve=>setTimeout(resolve,5000));
  }
  throw Error("Preparation is still pending; inspect status before continuing");
}
async function waitCoreBackup(id,label){
  if(!Number.isInteger(id)||id<=0)throw Error("Unexpected backup job");
  for(let i=0;i<180;i++){
    if(!status?.admin)throw Error("Administrator session ended");
    $("core-update-result").textContent=label+" — checking job "+id;
    const jobs=await api("/api/admin/jobs");
    const job=jobs.find(row=>row.id===id);
    if(!job)throw Error("Backup job evidence unavailable");
    if(job.state==="succeeded")return;
    if(["failed","interrupted"].includes(job.state))throw Error(label+" did not succeed");
    await new Promise(resolve=>setTimeout(resolve,2000));
  }
  throw Error(label+" still pending; inspect activity");
}
async function guidedCoreInstall(choice,skipBackup){
  await coreUpdateAction(async()=>{
    closeCoreUpdateChoice();
    let r=await guidedCoreStatus();
    if(r.maintenance_active||r.phase!=="idle")throw Error("Maintenance already active");
    if(choice.digest){
      if(!matchesGuidedCandidate(r,choice))throw Error("Prepared release changed");
    }else{
      if(r.candidate||r.prepare_state||!r.releases?.includes(choice.commit)||r.release_versions?.[choice.commit]!==choice.version)
        throw Error("Selected release is no longer available");
      $("core-update-result").textContent="Preparing AfterGrid "+choice.version+"…";
      await api("/api/admin/core-update/prepare",{commit:choice.commit,confirmed:true});
      r=await waitGuidedCandidate(choice);
    }
    const exact={...choice,digest:r.candidate.candidate_sha256};
    if(!skipBackup){
      $("core-update-result").textContent="Creating and verifying your backup…";
      await api("/api/admin/recovery-maintenance/begin",{modules:[],confirmed:true});
      for(const key of ["core","worker"]){
        let job=await api("/api/admin/backups/protected-snapshot",{key,confirmed:true});
        await waitCoreBackup(job.id,"Protected "+key+" snapshot");
        job=await api("/api/admin/backups/"+key+"/verify-snapshot",{confirmed:true});
        await waitCoreBackup(job.id,"Verify "+key+" snapshot");
      }
      const job=await api("/api/admin/backups/recovery-manifest",{confirmed:true});
      await waitCoreBackup(job.id,"Recovery inventory");
      await api("/api/admin/recovery-maintenance/seal",{confirmed:true});
    }
    r=await guidedCoreStatus();
    if(!matchesGuidedCandidate(r,exact)||(skipBackup?(r.phase!=="idle"||r.maintenance_active):
        (r.phase!=="sealed"||!r.maintenance_active||!(/^[a-f0-9]{64}$/).test(r.inventory_sha256||""))))
      throw Error("Prepared release or maintenance changed before installation");
    $("core-update-result").textContent="Submitting update. Status will refresh automatically after reconnecting; do not retry.";
    const payload={candidate_sha256:exact.digest,confirmed:true};
    if(skipBackup)payload.skip_backup=true;else payload.inventory_sha256=r.inventory_sha256;
    await api("/api/admin/core-update/apply",payload);
  });
}
for(const [id,skipBackup] of [["core-update-backup",false],["core-update-skip-backup",true]]){
  $(id).addEventListener("click",async event=>{
    const choice=coreUpdateChoice;
    if(!choice||!status?.admin||coreUpdateBusy)return;
    const message=skipBackup?
      "Install AfterGrid "+choice.version+" without a new backup? Local rollback is still available but does not protect against disk loss.":
      "Back up and install AfterGrid "+choice.version+"? Confirm Kopia is connected and its recovery password is saved off-server.";
    if(!await confirmCoreUpdate(event.currentTarget,message)||coreUpdateChoice!==choice)return;
    await guidedCoreInstall(choice,skipBackup);
  });
}
$("core-update-apply").addEventListener("click",async event=>{
  const r=reviewedUpdate;
  if(!r?.candidate||!r.inventory_sha256||!await confirmCoreUpdate(event.currentTarget,"Install the prepared reviewed update? The portal and application manager will restart. Do not retry if the browser disconnects."))return;
  await coreUpdateAction(async()=>{
    $("core-update-result").textContent="Submitting update. Status will refresh automatically after reconnecting; do not retry.";
    await api("/api/admin/core-update/apply",{candidate_sha256:r.candidate.candidate_sha256,inventory_sha256:r.inventory_sha256,confirmed:true});
  });
});
$("core-update-release-maintenance").addEventListener("click",async event=>{
  if(!["promoted","rolled_back"].includes(reviewedUpdate?.outcome)||!await confirmCoreUpdate(event.currentTarget,"Finish verified update maintenance?"))return;
  await coreUpdateAction(async()=>{
    await api("/api/admin/recovery-maintenance/release",{confirmed:true});
  });
});
$("backup-health-refresh").addEventListener("click",async()=>{
  const button=$("backup-health-refresh"),root=$("backup-health-result");
  button.disabled=true;root.textContent="Reading recorded backup health…";
  try{
    const report=await api("/api/admin/backups/health");
    if(!status?.admin)return;
    root.replaceChildren();
    const date=value=>Number.isFinite(value)?new Date(value*1000).toLocaleString():"not recorded";
    const line=(parent,text)=>{const p=document.createElement("p");p.textContent=text;parent.append(p);};
    const attempt=row=>row?row.state+" (job "+row.id+", submitted "+date(row.created)+")":"not recorded";
    line(root,"Repository connection: "+report.repository.connection+(report.repository.storage_type?" · "+report.repository.storage_type:""));
    line(root,"Inventory check: "+(report.inventory_job?"job "+report.inventory_job+" · "+date(report.inventory_checked_at):"not generated")+". Availability and pin observations are historical, not current.");
    const supported=report.sources.filter(s=>s.supported);
    const excluded=report.sources.length-supported.length;
    const attention=supported.filter(s=>["failed","interrupted","unknown","dispatching"].includes(s.schedule.result)||[s.latest_attempt,s.latest_verification_attempt].some(a=>a&&["failed","interrupted"].includes(a.state))||s.repository_at_inventory==="unavailable");
    const due=supported.filter(s=>s.schedule.enabled&&s.schedule.next_due<=report.observed_at);
    line(root,"Latest successful backup verified for "+supported.filter(s=>s.verified).length+" of "+supported.length+" sources. "+attention.length+" need review. "+due.length+" schedules due.");
    line(root,"Includes optional apps even if not installed."+(excluded?" "+excluded+" unsupported sources excluded.":""));
    if(report.maintenance_active||!report.managed_execution_enabled)line(root,"Managed scheduling deferred or disabled by recovery mode.");
    if(report.latest_retention_attempt)line(root,"Last retention operation: "+attempt(report.latest_retention_attempt));
    for(const s of report.sources){
      const details=document.createElement("details"),summary=document.createElement("summary");
      summary.textContent=s.key+" — "+(!s.supported?"excluded":attention.includes(s)?"review needed":s.verified?"verification recorded":s.snapshot_job?"not verified":"no recorded snapshot");
      details.append(summary);root.append(details);
      if(!s.supported){line(details,"MicroTAK data recovery excluded.");continue;}
      line(details,"Latest successful snapshot: "+(s.snapshot_job?"job "+s.snapshot_job+" · submitted "+date(s.captured_at):"none recorded"));
      line(details,"Latest snapshot attempt: "+attempt(s.latest_attempt));
      line(details,"Latest verification attempt: "+attempt(s.latest_verification_attempt));
      line(details,"Verification of latest successful snapshot: "+(s.verified?s.verification_kind+" · "+attempt(s.verified):"not recorded"));
      line(details,"Matching inventory: "+s.repository_at_inventory+"; pin "+(s.pin_at_inventory===true?"observed":s.pin_at_inventory===false?"not present":"not checked"));
      if(s.latest_protected_capture){const p=s.latest_protected_capture;line(details,"Latest protected capture: job "+p.job+" · "+date(p.created)+"; verification "+attempt(p.verification)+"; pin at inventory "+(p.pin_at_inventory===true?"observed":p.pin_at_inventory===false?"not present":"not checked"));}
      else line(details,"No successful protected capture recorded.");
      line(details,"Schedule: "+s.schedule.status+(s.schedule.enabled?" · "+s.schedule.interval+" · next eligible "+date(s.schedule.next_due):"")+(s.schedule.result?" · "+s.schedule.phase+" "+s.schedule.result:""));
    }
    line(root,"Generate a fresh recovery inventory to recheck the exact latest snapshot IDs in Kopia. Keep an independent portable package.");
    const recovery=document.createElement("button");recovery.type="button";recovery.textContent="Open recovery tools";recovery.addEventListener("click",()=>{selectSystem("recovery");$("backup-manifest-generate").focus();});root.append(recovery);
  }catch(e){if(status?.admin)root.textContent=e.message;}
  finally{button.disabled=false;}
});
$("kopia-status-check").addEventListener("click",async()=>{
  const button=$("kopia-status-check"),create=$("kopia-initialize"),root=$("kopia-repository-result");
  button.disabled=true;create.disabled=true;root.textContent="Checking native Kopia…";
  try{
    const result=await api("/api/admin/kopia/status");
    if(!status?.admin)return;
    root.textContent="Repository: "+result.connection+(result.storage_type?" · "+result.storage_type:"")+". Snapshot and restore verification pending.";
    create.disabled=result.connection!=="not connected";
  }catch(e){if(status?.admin)root.textContent=e.message;}
  finally{button.disabled=false;}
});
$("backup-policy-sources").addEventListener("click",async()=>{
  const select=$("backup-policy-source"),root=$("backup-policy-result"),button=$("backup-policy-sources");
  button.disabled=true;select.disabled=true;$("backup-policy-check").disabled=true;select.replaceChildren();
  try{
    const keys=await api("/api/admin/backups/policy-sources");
    if(!status?.admin)return;
    for(const key of keys){const option=document.createElement("option");option.value=key;option.textContent=key;select.append(option);}
    if(keys.includes("global"))select.value="global";
    select.disabled=!keys.length;$("backup-policy-check").disabled=!keys.length;
    root.textContent="Choose a backup source to see its policy.";
  }catch(e){if(status?.admin)root.textContent=e.message;}
  finally{button.disabled=false;}
});
async function showQueuedBackup(root,message){
  const jobs=document.createElement("button");
  jobs.type="button";
  jobs.className="ag-action-secondary";
  jobs.textContent="View recent jobs";
  jobs.addEventListener("click",()=>{
    selectActivity("jobs");
    $("portal-main").focus();
  });
  root.replaceChildren(message+" ",jobs);
  // A failed activity refresh does not undo an accepted request.
  try{await renderJobs();}catch{nextPanelCheck=0;}
}
$("backup-policy-source").addEventListener("change",()=>{$("backup-retention-controls").replaceChildren();$("backup-policy-result").textContent="Read effective policy for selected source.";});
$("backup-policy-check").addEventListener("click",async()=>{
  const root=$("backup-policy-result"),button=$("backup-policy-check"),select=$("backup-policy-source");
  button.disabled=true;select.disabled=true;$("backup-retention-controls").replaceChildren();root.textContent="Reading native effective policy…";
  try{
    const result=await api("/api/admin/backups/effective-policy/"+select.value.split("/").map(encodeURIComponent).join("/"));
    if(!status?.admin)return;
    root.replaceChildren();
    const line=text=>{const p=document.createElement("p");p.textContent=text;root.append(p);};
    const p=result.policy,s=p.schedule;
    line("Source: "+result.key+(result.source?" · "+result.source:""));
    line("Native scheduling policy: "+(s.manual?"manual only":s.automatic_policy?"automatic settings present":"no interval or time configured")+". Not proof that a native job is running or application-consistent.");
    if(s.interval_seconds)line("Interval: "+s.interval_seconds+" seconds");
    if(s.times_utc.length)line("Scheduled times (Kopia UTC): "+s.times_utc.join(", "));
    if(s.cron_count)line("Cron entries: "+s.cron_count+" (inspect native Kopia for expressions)");
    line("Retention: "+Object.entries(p.retention).map(([k,v])=>k.replace("keep","")+": "+(v===null?"not reported":v)).join(" · "));
    line("Use managed schedules separately. Retention affects unpinned backups; no global changes.");
    if(result.retention_changes_enabled && Object.values(p.retention).every(Number.isInteger)){
      const controls=$("backup-retention-controls"),fields={};
      for(const [key,value] of Object.entries(p.retention)){
        const label=document.createElement("label");label.textContent=key.replace("keep","")+" ";
        const input=document.createElement("input");input.type="number";input.min=key==="keepLatest"?"3":"0";input.max="3650";input.step="1";input.value=value;input.required=true;
        label.append(input);controls.append(label);fields[key]=input;
      }
      const apply=document.createElement("button");apply.type="button";apply.textContent="Queue retention change for "+result.key;controls.append(apply);
      apply.addEventListener("click",async()=>{
        if(select.value!==result.key){controls.replaceChildren();root.textContent="Reload policy for selected source.";return;}
        if(!Object.values(fields).every(input=>input.checkValidity())){root.textContent="Enter valid retention counts; keep at least three latest snapshots.";return;}
        if(!await confirmPortalAction("Change retention for "+result.key+"? Older unpinned snapshots may expire. Confirm a fresh verified protected snapshot and independent recovery package."))return;
        apply.disabled=true;
        try{
          const counts=Object.fromEntries(Object.entries(fields).map(([k,input])=>[k,input.valueAsNumber]));
          const job=await api("/api/admin/backups/retention",{key:result.key,expected:p.retention,counts,confirmed:true});
          if(status?.admin){controls.replaceChildren();await showQueuedBackup(root,"Retention job "+job.id+" queued. Reload the policy when it finishes.");}
        }catch(e){if(status?.admin)root.textContent=e.message;}
        finally{apply.disabled=false;}
      });
    }
  }catch(e){if(status?.admin)root.textContent=e.message;}
  finally{if(status?.admin){button.disabled=false;select.disabled=false;}}
});
async function loadBackupSchedules(){
  const root=$("backup-schedule-result"),select=$("backup-schedule-source");
  const previous=select.value;
  select.disabled=true;$("backup-schedule-interval").disabled=true;$("backup-schedule-enable").disabled=true;$("backup-schedule-disable").disabled=true;$("backup-protected-create").disabled=true;
  try{
    const result=await api("/api/admin/backups/schedules");
    if(!status?.admin)return;
    select.replaceChildren();root.replaceChildren();
    for(const key of result.available){
      const o=document.createElement("option");o.value=key;o.textContent=key;select.append(o);
    }
    if(result.available.includes(previous))select.value=previous;
    const line=text=>{const p=document.createElement("p");p.textContent=text;root.append(p);};
    for(const [key,row] of Object.entries(result.sources)){
      line(key+": "+(row.enabled?row.interval+" · next eligible "+new Date(row.next_due*1000).toLocaleString():"disabled")+" · "+row.phase+" "+row.result+(row.job?" (job "+row.job+")":"")+" · verification "+row.verification+(row.source_job?" (snapshot job "+row.source_job+")":""));
    }
    if(!Object.keys(result.sources).length)line("No schedules configured.");
    if(!result.execution_enabled)line("Managed schedules are disabled in recovery mode.");
    select.disabled=!result.execution_enabled;
    $("backup-schedule-interval").disabled=!result.execution_enabled;
    $("backup-schedule-enable").disabled=!result.execution_enabled;
    $("backup-schedule-disable").disabled=!result.execution_enabled;
    $("backup-protected-create").disabled=!result.execution_enabled;
  }catch(e){if(status?.admin)root.textContent=e.message;}
}
$("backup-schedule-load").addEventListener("click",loadBackupSchedules);
async function changeBackupSchedule(enabled){
  if(!await confirmPortalAction(enabled?"Enable this managed snapshot schedule? Application sources may be stopped and restarted. Confirm native raw scheduling is disabled and automatic verification can consume additional time and storage.":"Disable future scheduled snapshots? An existing job is not cancelled."))return;
  try{
    await api("/api/admin/backups/schedules",{key:$("backup-schedule-source").value,interval:$("backup-schedule-interval").value,enabled,confirmed:true});
    await loadBackupSchedules();
  }catch(e){if(status?.admin)$("backup-schedule-result").textContent=e.message;}
}
$("backup-schedule-enable").addEventListener("click",()=>changeBackupSchedule(true));
$("backup-schedule-disable").addEventListener("click",()=>changeBackupSchedule(false));
$("backup-protected-create").addEventListener("click",async()=>{
  if(!await confirmPortalAction("Create a NEW pinned snapshot? This may temporarily stop the application. The snapshot will not expire automatically and may consume storage. Verify it separately. Continue?"))return;
  const button=$("backup-protected-create");button.disabled=true;
  try{
    const result=await api("/api/admin/backups/protected-snapshot",{key:$("backup-schedule-source").value,confirmed:true});
    if(status?.admin){await showQueuedBackup($("backup-schedule-result"),"Protected snapshot queued (job "+result.id+"). Verify it separately.");}
  }catch(e){if(status?.admin)$("backup-schedule-result").textContent=e.message;}
  finally{if(status?.admin)button.disabled=false;}
});
$("kopia-initialize").addEventListener("click",async()=>{
  if(!await confirmPortalAction("Create a NEW encrypted repository in the configured empty /repository directory? Confirm the intended backup destination is mounted and the generated repository password is stored securely off-server. Do not use this to connect existing storage."))return;
  $("kopia-initialize").disabled=true;
  try{
    await api("/api/admin/kopia/initialize",{confirmed:true});
    if(!status?.admin)return;
    await showQueuedBackup($("kopia-repository-result"),"Repository setup queued. Check the connection when it finishes.");
  }catch(e){if(status?.admin)$("kopia-repository-result").textContent=e.message;}
});
$("backup-core-snapshot").addEventListener("click",async()=>{
  if(!await confirmPortalAction("Back up accounts, settings and download records to Kopia? Finish downloads and map operations first. The copy excludes login sessions and worker secrets. Full recovery requires additional backups."))return;
  const button=$("backup-core-snapshot"),root=$("backup-core-result");
  button.disabled=true;
  try{
    await api("/api/admin/backups/core/snapshot",{confirmed:true});
    if(status?.admin){await showQueuedBackup(root,"Core database snapshot queued.");}
  }catch(e){if(status?.admin)root.textContent=e.message;}
  finally{button.disabled=false;}
});
$("backup-core-verify").addEventListener("click",async()=>{
  if(!await confirmPortalAction("Test the latest core snapshot in a separate private folder? AfterGrid checks database integrity, the administrator account and removal of login sessions. Live data stays unchanged. The copy contains credentials. Secure it or delete it manually after review."))return;
  const button=$("backup-core-verify"),root=$("backup-core-result");
  button.disabled=true;
  try{
    await api("/api/admin/backups/core/verify-snapshot",{confirmed:true});
    if(status?.admin){await showQueuedBackup(root,"Core restore verification queued.");}
  }catch(e){if(status?.admin)root.textContent=e.message;}
  finally{button.disabled=false;}
});
$("backup-worker-snapshot").addEventListener("click",async()=>{
  if(!await confirmPortalAction("Back up the worker database and generated app credentials to encrypted Kopia storage? First save the repository password off this server and finish any Kopia maintenance. The copy marks unfinished jobs as interrupted. Verify the snapshot separately."))return;
  const button=$("backup-worker-snapshot"),root=$("backup-core-result");
  button.disabled=true;
  try{
    await api("/api/admin/backups/worker/snapshot",{confirmed:true});
    if(status?.admin){await showQueuedBackup(root,"Worker state snapshot queued.");}
  }catch(e){if(status?.admin)root.textContent=e.message;}
  finally{button.disabled=false;}
});
$("backup-worker-verify").addEventListener("click",async()=>{
  if(!await confirmPortalAction("Test the latest worker snapshot in a separate private folder? AfterGrid checks the export checksum, database and credentials. Live data stays unchanged. The copy contains plain-text credentials. Keep it private and delete it manually after review."))return;
  const button=$("backup-worker-verify"),root=$("backup-core-result");
  button.disabled=true;
  try{
    await api("/api/admin/backups/worker/verify-snapshot",{confirmed:true});
    if(status?.admin){await showQueuedBackup(root,"Worker restore verification queued.");}
  }catch(e){if(status?.admin)root.textContent=e.message;}
  finally{button.disabled=false;}
});
$("backup-manifest-generate").addEventListener("click",async()=>{
  if(!await confirmPortalAction("List the latest successful managed snapshots in Kopia? They may come from different times. This creates an inventory only. It won’t create or pin backups."))return;
  const button=$("backup-manifest-generate"),root=$("backup-core-result");
  button.disabled=true;
  try{
    await api("/api/admin/backups/recovery-manifest",{confirmed:true});
    if(status?.admin){await showQueuedBackup(root,"Recovery inventory queued. Download it when the job succeeds.");}
  }catch(e){if(status?.admin)root.textContent=e.message;}
  finally{button.disabled=false;}
});
$("backup-manifest-download").addEventListener("click",async()=>{
  const button=$("backup-manifest-download"),root=$("backup-core-result");
  button.disabled=true;
  try{
    const result=await api("/api/admin/backups/recovery-manifest");
    if(!status?.admin)return;
    const url=URL.createObjectURL(new Blob([JSON.stringify(result,null,2)],{type:"application/json"}));
    const link=document.createElement("a");link.href=url;link.download="aftergrid-recovery-inventory-"+result.manifest_job+".json";link.click();
    setTimeout(()=>URL.revokeObjectURL(url),1000);
    root.textContent="Inventory "+result.manifest_job+" listed "+result.records.filter(x=>x.repository_status==="present").length+" of "+result.records.length+" sources as present when generated. Save the file off this server. It contains records only.";
  }catch(e){if(status?.admin)root.textContent=e.message;}
  finally{button.disabled=false;}
});
$("backup-core-check").addEventListener("click",async()=>{
  const button=$("backup-core-check"),root=$("backup-core-result");
  button.disabled=true;root.textContent="Reading core backup requirements…";
  try{
    const plan=await api("/api/admin/backups/core");
    if(!status?.admin)return;
    root.replaceChildren();
    function line(value){const p=document.createElement("p");p.textContent=value;root.append(p);}
    line("Source plan only — no verified snapshot.");
    for(const source of plan.sources)line(source.path+" — "+source.guidance);
    for(const gap of plan.missing)line("Not covered: "+gap);
    line(plan.repository_guidance);
  }catch(e){if(status?.admin)root.textContent=e.message;}
  finally{button.disabled=false;}
});
function launchable(mod){
  return !!(mod?.installable&&Number.isInteger(mod.port)&&mod.port>0&&mod.status==="running"&&(!mod.admin_only||status?.admin)&&(!mod.loopback_only||(mod.shared&&mod.lan_url)||["127.0.0.1","localhost"].includes(location.hostname)));
}
function moduleIcon(id){
  return ({kiwix:"knowledge",maps:"navigation",routing:"navigation",meshmonitor:"communications",tailscale:"communications",tak:"communications",homebox:"resources",grocy:"resources",kolibri:"learning",media:"learning",notes:"learning",kopia:"system"})[id]||"apps";
}
const favoriteAppsKey="aftergrid-favorite-apps-v1";
const favoriteApps=new Set();
try{
  const saved=JSON.parse(localStorage.getItem(favoriteAppsKey));
  if(Array.isArray(saved)){
    for(const id of saved)if(typeof id==="string"&&/^[a-z][a-z0-9-]{0,39}$/.test(id))favoriteApps.add(id);
  }
}catch{}
function preparednessAppLink(mod){
  const link=document.createElement("a");
  link.className="ag-launch-link";link.textContent=mod.name;
  if(mod.id==="tak")link.href="/communications";
  else{
    const url=new URL(mod.shared&&mod.lan_url?mod.lan_url:location.href);
    if(mod.loopback_only)url.protocol="http:";
    url.port=mod.port;url.pathname="/";url.search="";url.hash="";
    link.href=url.href;link.target="_blank";link.rel="noopener noreferrer";
  }
  return link;
}
function renderFavoriteApps(modules){
  const links=modules.filter(mod=>favoriteApps.has(mod.id)&&launchable(mod)).map(preparednessAppLink);
  $("ag-favorites").replaceChildren(...links);
}
function renderPreparednessApps(modules){
  renderFavoriteApps(modules);
  const groups={knowledge:["kiwix"],navigation:[],communications:["meshmonitor","tak"],resources:["homebox","grocy"],learning:["kolibri","media","notes"]};
  for(const [group,ids] of Object.entries(groups)){
    const root=$("prep-"+group+"-apps");root.replaceChildren();
    for(const id of ids){
      const mod=modules.find(m=>m.id===id);
      if(!launchable(mod))continue;
      root.append(preparednessAppLink(mod));
    }
  }
  const count=modules.filter(launchable).length;
  const available=modules.some(m=>m.installable);
  $("ag-launch-summary").textContent=available?count+" accessible app"+(count===1?"":"s"):"App status unavailable";
  dashboardCards.get("learning").classList.toggle("ag-empty",!$("prep-learning-apps").childElementCount);
  $("ag-learning-state").textContent=!available?"App status unavailable":$("prep-learning-apps").children.length?$("prep-learning-apps").children.length+" accessible":"No accessible apps";
}
async function refreshPreparedness(){
  const button=$("preparedness-refresh");button.disabled=true;
  $("preparedness-message").textContent="Refreshing…";
  try{
    const data=await api("/api/preparedness");
    const k=data.knowledge,n=data.navigation,c=data.communications,r=data.resources;
    dashboardCards.get("knowledge").classList.toggle("ag-empty",!!k&&!k.indexed&&!k.unindexed);
    $("prep-knowledge").textContent=k?k.indexed+" indexed"+(k.unindexed?" · "+k.unindexed+" unindexed":""):"Library unavailable";
    $("prep-navigation").textContent=n?n.map_archives+(n.map_archives===1?" offline map":" offline maps")+" · "+(n.routing_graph_prepared?"Route data marked as prepared":"No prepared route data"):"Map status unavailable";
    $("prep-communications").textContent=c?c.pace_plans+" PACE plans · "+c.device_records+" devices":"Records unavailable";
    $("prep-resources").textContent=r?r.households+" households · "+r.mapped_locations+" locations":"Directory unavailable";
    $("preparedness-message").textContent="";
  }catch(e){
    dashboardCards.get("knowledge").classList.remove("ag-empty");
    for(const id of ["knowledge","navigation","communications","resources"])$("prep-"+id).textContent="Not checked.";
    $("preparedness-message").textContent=e.message;
  }finally{button.disabled=false;}
}
$("preparedness-refresh").addEventListener("click",async()=>{
  $("preparedness-refresh").disabled=true;
  try{await renderModules();await refreshPreparedness();}
  catch(e){$("preparedness-message").textContent=e.message;}
  finally{$("preparedness-refresh").disabled=false;}
});
let submittingWizard=false,wizardStep="select",wizardReview=[],wizardNames=new Map();
function wizardSaved(){return Array.isArray(status?.submitted_selection);}
function chosenWizardModules(){return [...$("wizard-options").querySelectorAll("input:checked")].map(i=>i.value);}
function syncWizardCount(){
  const count=chosenWizardModules().length;
  $("ag-wizard-count").textContent=count?count+" app"+(count===1?"":"s")+" selected":"Core only";
  const locked=wizardSaved()||submittingWizard, options=$("wizard-options").querySelectorAll("input");
  const review=$("wizard-form").querySelector('button[type="submit"]');
  for(const control of [$("essentials"),$("ag-wizard-clear"),review,$("ag-wizard-count")]){
    control.hidden=options.length===0;
  }
  $("essentials").disabled=locked||options.length===0;
  $("ag-wizard-clear").disabled=locked||count===0;
  review.disabled=locked||count===0;
}
function showWizardStep(step,focus=false){
  const saved=wizardSaved();wizardStep=saved?"review":step;
  const review=wizardStep==="review";
  $("ag-wizard-select").hidden=review;
  $("ag-wizard-review").hidden=!review;
  $("ag-wizard-step-select").removeAttribute("aria-current");
  $("ag-wizard-step-review").removeAttribute("aria-current");
  $(review?"ag-wizard-step-review":"ag-wizard-step-select").setAttribute("aria-current","step");
  $("ag-wizard-title").textContent=review?"Review installation":"Choose apps";
  if(review){
    for(const note of $("ag-wizard-review").querySelectorAll(".ag-wizard-app-note"))note.hidden=wizardReview.length===0;
    const list=$("ag-wizard-review-list");list.replaceChildren();
    for(const label of wizardReview.length?wizardReview.map(id=>wizardNames.get(id)||id):["Core only — no optional applications"]){
      const item=document.createElement("li");item.textContent=label;list.append(item);
    }
  }
  $("ag-wizard-back").disabled=saved||submittingWizard;
  $("ag-wizard-submit").textContent=saved?"Retry saved selection":wizardReview.length?"Confirm and install":"Confirm core-only setup";
  $("ag-wizard-submit").disabled=submittingWizard;
  for(const el of $("ag-wizard-select").querySelectorAll("button,input"))el.disabled=saved||submittingWizard;
  if(!review)syncWizardCount();
  if(focus)$("ag-wizard-title").focus({preventScroll:true});
}
function renderWizard(modules){
  const root=$("wizard-options");
  wizardNames=new Map(modules.map(m=>[m.id,m.name]));
  if(wizardSaved()){
    wizardReview=[...status.submitted_selection];root.replaceChildren();
    $("wizard-message").textContent="Setup is unconfirmed. Retry the saved selection. Queued apps won’t be added twice.";
    showWizardStep("review");return;
  }
  const checked=new Set(chosenWizardModules());
  root.replaceChildren();
  for(const mod of modules.filter(m=>m.installable&&m.status==="not installed"&&!pending.has(m.id))){
    const label=document.createElement("label");label.className="wizard-option";
    const input=document.createElement("input");input.type="checkbox";input.value=mod.id;input.checked=checked.has(mod.id);
    const description=document.createElement("span");
    const name=document.createElement("strong");name.textContent=mod.name;
    const detail=document.createElement("small");detail.textContent=mod.id==="routing"?"If you need routing data, choose a region after setup.":mod.description;
    description.append(name,detail);label.append(input,description);root.append(label);
  }
  const hasCatalog=modules.some(m=>m.installable);
  $("ag-wizard-refresh").hidden=hasCatalog;
  if(!root.children.length)root.textContent=hasCatalog?"No optional apps to install.":"App catalog unavailable.";
  if(wizardStep==="review"&&!submittingWizard){
    const available=new Set([...root.querySelectorAll("input")].map(i=>i.value));
    if(wizardReview.some(id=>!available.has(id))){
      wizardReview=[];wizardStep="select";
      $("wizard-message").textContent="The app list changed. Check your selection again.";
    }
  }
  syncWizardCount();showWizardStep(wizardStep);
}
function reviewWizard(modules){
  if(submittingWizard||wizardSaved())return;
  wizardReview=[...modules];$("wizard-message").textContent="";showWizardStep("review",true);
}
async function submitWizard(modules){
  if(submittingWizard||!status?.admin||!status.selection_pending)return;
  if(wizardSaved())modules=[...status.submitted_selection];
  let chooseRegion=false;
  submittingWizard=true;error("");showWizardStep("review");
  $("wizard-message").textContent="Saving your selection. Keep this page open.";
  try{
    // Never alter a saved batch on retry. A new route download needs its own storage confirmation.
    if(!wizardSaved()&&modules.includes("routing")&&await routingNeedsRegion()){
      chooseRegion=true;
      modules=modules.filter(id=>id!=="routing");
    }
    await api("/api/admin/first-run",{modules});
    await refresh();
    if(status?.admin&&!status.selection_pending){
      wizardStep="select";wizardReview=[];
      if(chooseRegion)chooseRoutingRegion();
      else if(modules.length){activitySelection="install";selectPortalSection("activity",true);}
      else selectPortalSection("home",true);
    }
  }catch(e){
    try{await refresh();}catch(_){/* preserve original submission error */}
    if(status?.admin&&!status.selection_pending){
      wizardStep="select";wizardReview=[];
      if(chooseRegion)chooseRoutingRegion();
      else if(modules.length){activitySelection="install";selectPortalSection("activity",true);}
      else selectPortalSection("home",true);
    }else $("wizard-message").textContent="Setup is unconfirmed. Reconnect and check your saved selection.";
    error(e);
  }finally{
    submittingWizard=false;
    if(status?.admin&&status.selection_pending)showWizardStep(wizardStep);
  }
}
$("wizard-options").addEventListener("change",syncWizardCount);
$("ag-wizard-refresh").addEventListener("click",async()=>{
  if(submittingWizard||wizardSaved())return;
  $("ag-wizard-refresh").disabled=true;
  try{await renderModules();}catch(e){$("wizard-message").textContent=e.message;}finally{if(!submittingWizard&&!wizardSaved())$("ag-wizard-refresh").disabled=false;}
});
$("essentials").addEventListener("click",()=>{
  for(const input of $("wizard-options").querySelectorAll("input"))input.checked=["kiwix","homebox","grocy","kopia"].includes(input.value);
  syncWizardCount();
});
$("ag-wizard-clear").addEventListener("click",()=>{
  for(const input of $("wizard-options").querySelectorAll("input"))input.checked=false;
  syncWizardCount();
});
$("wizard-form").addEventListener("submit",event=>{
  event.preventDefault();
  if(wizardStep==="select"&&chosenWizardModules().length)reviewWizard(chosenWizardModules());
});
$("skip-wizard").addEventListener("click",()=>reviewWizard([]));
$("ag-wizard-back").addEventListener("click",()=>{if(!wizardSaved()&&!submittingWizard){showWizardStep("select",true);}});
$("ag-wizard-submit").addEventListener("click",()=>submitWizard([...wizardReview]));


function bytes(value){
  if(value===null||value===undefined)return "Size unavailable";
  if(value<1024)return value+" B";
  const units=["KiB","MiB","GiB","TiB"];
  let n=value/1024,i=0;while(n>=1024&&i<units.length-1){n/=1024;i++;}
  return n.toFixed(1)+" "+units[i];
}
async function refreshLocalContent(){
  const info=await api("/api/admin/content/local");
  if(!status?.admin)return;
  const root=$("local-inventory");root.replaceChildren();
  const p=document.createElement("p");p.textContent=bytes(info.free_bytes)+" free on content storage";root.append(p);
  function control(parent,file,action,label,question){
    const b=document.createElement("button");b.textContent=label;
    b.addEventListener("click",async()=>{
      if(question&&!await confirmPortalAction(question))return;
      b.disabled=true;error("");
      try{await api("/api/admin/content/local",{name:file.name,action});await refreshLocalContent();await renderDownloads();}
      catch(e){error(e);}finally{b.disabled=false;}
    });parent.append(b);
  }
  for(const file of info.files){
    const row=document.createElement("article"),line=document.createElement("p");
    line.textContent=file.name+" — "+bytes(file.size_bytes)+(file.indexed?" · indexed":" · not indexed");
    row.append(line);
    if(!file.indexed)control(row,file,"index","Add to library");
    control(row,file,"remove","Remove","Remove "+file.name+" from the library? A recoverable copy will be kept.");
    root.append(row);
  }
  if(info.removed?.length){
    const h=document.createElement("h4");h.textContent="Removed archives (still use storage)";root.append(h);
    for(const file of info.removed){
      const row=document.createElement("article"),line=document.createElement("p");
      line.textContent=file.name+" — "+bytes(file.size_bytes);row.append(line);
      control(row,file,"restore","Restore");
      control(row,file,"purge","Delete permanently","Permanently delete "+file.name+" and reclaim its storage? This cannot be undone.");
      root.append(row);
    }
  }
  if(!info.files.length){const p=document.createElement("p");p.textContent="No local ZIM files found.";root.append(p);}
}
$("local-content").addEventListener("click",()=>refreshLocalContent().catch(e=>{$("local-inventory").textContent=e.message;}));
$("local-zim-import").addEventListener("submit",async event=>{
  event.preventDefault();
  const file=$("local-zim-file").files[0],button=$("local-zim-submit"),message=$("local-zim-message"),progress=$("local-zim-progress");
  if(!status?.admin||button.disabled||!file)return;
  button.disabled=true;$("local-zim-file").disabled=true;
  message.textContent="Uploading "+file.name+"…";progress.value=0;progress.hidden=false;
  try{
    await new Promise((resolve,reject)=>{
      const xhr=new XMLHttpRequest();
      xhr.open("POST","/api/admin/content/import?"+new URLSearchParams({name:file.name}));
      xhr.setRequestHeader("Content-Type","application/octet-stream");
      xhr.upload.onprogress=e=>{if(e.lengthComputable)progress.value=e.loaded/e.total*100;};
      xhr.upload.onload=()=>{message.textContent="Checking and adding to Library…";progress.removeAttribute("value");};
      xhr.onload=()=>{
        let response;try{response=JSON.parse(xhr.responseText);}catch{}
        if(xhr.status>=200&&xhr.status<300&&response?.name===file.name)resolve();
        else reject(Error(typeof response?.detail==="string"?response.detail:"Import did not complete"));
      };
      xhr.onerror=xhr.onabort=()=>reject(Error("Connection interrupted; refresh the Library before retrying."));
      xhr.send(file);
    });
    $("local-zim-file").value="";
    message.textContent="Imported "+file.name+". Open Kiwix to read it.";
    await refreshLocalContent().catch(()=>{message.textContent="Imported "+file.name+". Refresh local archives to see it.";});
  }catch(e){message.textContent=e.message;}
  finally{button.disabled=false;$("local-zim-file").disabled=false;progress.hidden=true;}
});
let contentQuery=null, contentOffset=0, contentBusy=false;
async function searchContent(offset){
  if(contentBusy||!contentQuery||!status?.admin)return;
  contentBusy=true;$("content-prev").disabled=true;$("content-next").disabled=true;
  $("content-message").textContent="Searching official Kiwix catalog…";
  try{
    const params=new URLSearchParams({...contentQuery,start:String(offset)});
    const data=await api("/api/admin/content/catalog?"+params);
    if(!status?.admin)return;
    contentOffset=offset;
    const root=$("content-results");root.replaceChildren();
    for(const entry of data.entries){
      const card=document.createElement("article");
      const h=document.createElement("h4");h.textContent=entry.title;
      const p=document.createElement("p");p.textContent=entry.description;
      const meta=document.createElement("small");meta.textContent=bytes(entry.size_bytes)+" · "+entry.language+" · "+entry.updated.slice(0,10);
      card.append(h,p,meta);
      if(entry.download_key){
        const b=document.createElement("button");b.textContent="Download to server";
        b.addEventListener("click",async()=>{if(!await confirmPortalAction("Download and verify "+entry.title+" ("+bytes(entry.size_bytes)+")?"))return;b.disabled=true;try{await api("/api/admin/content/downloads",{key:entry.download_key});await renderDownloads();}catch(e){error(e);}finally{b.disabled=false;}});
        card.append(b);
      }
      root.append(card);
    }
    $("content-message").textContent=data.entries.length?"Showing "+(offset+1)+"–"+(offset+data.entries.length)+(data.total!==null?" of "+data.total:""):"No catalog results.";
    $("content-prev").disabled=offset===0;
    $("content-next").disabled=data.entries.length<20||(data.total!==null&&offset+data.entries.length>=data.total);
  }catch(e){$("content-message").textContent=e.message;}
  finally{contentBusy=false;}
}
$("content-pack").addEventListener("change",event=>{
  if(event.target.value)$("content-search").elements.q.value=event.target.value;
});
$("content-search").addEventListener("submit",event=>{
  event.preventDefault();if(contentBusy)return;contentQuery=Object.fromEntries(new FormData(event.currentTarget));searchContent(0);
});
$("content-prev").addEventListener("click",()=>searchContent(Math.max(0,contentOffset-20)));
$("content-next").addEventListener("click",()=>searchContent(contentOffset+20));

function restorePollFocus(root,previous){
  if(!previous)return;
  const replacement=[...root.querySelectorAll("[data-poll-focus]")].find(control=>control.dataset.pollFocus===previous&&!control.disabled);
  if(replacement)replacement.focus({preventScroll:true});
  else{
    root.tabIndex=-1;
    root.focus({preventScroll:true});
  }
}
function pollFocusKey(root){
  return root.contains(document.activeElement)?document.activeElement.dataset.pollFocus:null;
}
let downloadRenderSignature="";
async function renderDownloads(){
  let rows;
  try{rows=await api("/api/admin/content/downloads");}
  catch(e){setNotificationSource("downloads",null);throw e;}
  if(!status?.admin)return;
  setNotificationSource("downloads",rows);
  const root=$("downloads"),signature=JSON.stringify(rows);
  if(signature===downloadRenderSignature)return;
  const focused=pollFocusKey(root);
  root.replaceChildren();
  for(const d of rows){
    const card=document.createElement("article"),title=document.createElement("strong"),detail=document.createElement("p");
    title.textContent=d.name+" · "+d.state;detail.textContent=d.detail+" — "+bytes(d.bytes)+" / "+bytes(d.size);card.append(title,detail);
    if(d.size){const bar=document.createElement("progress");bar.max=d.size;bar.value=Math.min(d.bytes,d.size);card.append(bar);}
    if(d.state==="failed"){const retry=document.createElement("button");retry.type="button";retry.dataset.pollFocus="download-"+d.key;retry.textContent="Retry / resume";retry.addEventListener("click",async()=>{try{await api("/api/admin/content/downloads",{key:d.key});await renderDownloads();}catch(e){error(e);}});card.append(retry);}
    root.append(card);
  }
  if(!rows.length)root.textContent="No downloads queued.";
  downloadRenderSignature=signature;
  restorePollFocus(root,focused);
}

async function retryInstallation(button,id,name){
  if(!await confirmPortalAction("Retry installation of "+name+" using existing data?","Retry",button))return;
  button.disabled=true;
  error("");
  try{
    if(!await installApplication(id)){button.disabled=false;return;}
  }catch(e){error(e);button.disabled=false;return;}
  // Let the existing activity poll replace this row once fresh results arrive.
  button.textContent="Retry queued";
  nextPanelCheck=0;
}

async function renderInstallationSummary(poll=false){
  const root=$("installation-summary");
  try{
    const report=await api("/api/admin/installation-summary");
    if(!status?.admin)return;
    const rows=report.applications;
    const signature=JSON.stringify([rows,!!status.recovery_maintenance,!!status.recovery_core_only,!!status.recovery_offline]);
    if(signature===installationRenderSignature)return;
    const focused=pollFocusKey(root);
    installationRenderSignature=signature;root.replaceChildren();
    if(!rows.length){root.textContent="No apps selected.";restorePollFocus(root,focused);return;}
    const counts={queued:0,running:0,succeeded:0,failed:0,interrupted:0};
    for(const item of rows)if(Object.hasOwn(counts,item.state))counts[item.state]++;
    const total=document.createElement("p");
    total.textContent=counts.succeeded+" completed · "+counts.running+" installing · "+counts.queued+" queued · "+(counts.failed+counts.interrupted)+" need attention";
    root.append(total);
    for(const item of rows){
      const row=document.createElement("article"),title=document.createElement("strong"),stage=document.createElement("p");
      title.textContent=item.name+" · "+({succeeded:"Installation completed",running:"Installing",queued:"Queued",failed:"Installation failed",interrupted:"Interrupted"}[item.state]||"Unknown");
      stage.textContent=item.stage+" · Job #"+item.id;
      row.append(title,stage);
      if(item.total>0){const p=document.createElement("progress");p.max=item.total;p.value=item.completed;p.setAttribute("aria-label","Completed stages for "+item.name);row.append(p);}
      if(item.retry_available&&!status.recovery_maintenance&&!status.recovery_core_only&&!status.recovery_offline){
        const b=document.createElement("button");b.type="button";b.dataset.pollFocus="installation-"+item.module;b.textContent="Retry "+item.name;
        b.addEventListener("click",()=>retryInstallation(b,item.module,item.name));row.append(b);
      }
      root.append(row);
    }
    restorePollFocus(root,focused);
  }catch(e){if(poll)throw e;installationRenderSignature="";if(status?.admin){const focused=pollFocusKey(root);root.textContent="Installation summary unavailable: "+e.message;restorePollFocus(root,focused);}}
}
async function renderJobs(){
  const generation=moduleActionGeneration;
  let jobs;
  try{jobs=await api("/api/admin/jobs");}
  catch(e){setNotificationSource("jobs",null);e.jobFeedFailure=true;throw e;}
  if(!status?.admin||generation!==moduleActionGeneration)return false;
  if(showingJobError)error("");
  setNotificationSource("jobs",jobs);
  const parent=$("jobs");
  const signature=JSON.stringify(jobs.map(j=>[j.id,j.state]));
  const active=new Set(jobs.filter(j=>["queued","running"].includes(j.state)).map(j=>j.module));
  const changed=signature!==jobSignature||[...pending].some(id=>!active.has(id));
  jobSignature=signature;
  pending=active;
  const renderSignature=JSON.stringify([jobs,!!status.recovery_maintenance,!!status.recovery_core_only,!!status.recovery_offline]);
  if(renderSignature===jobRenderSignature)return changed;
  jobRenderSignature=renderSignature;
  const open=new Set([...parent.querySelectorAll("details[open]")].map(d=>d.dataset.job));
  const focused=pollFocusKey(parent);
  parent.replaceChildren();
  if(!jobs.length){parent.textContent="No installation activity yet.";restorePollFocus(parent,focused);return changed;}
  for(const job of jobs.slice(0,8)){
    const row=document.createElement("article");
    const title=document.createElement("strong");title.textContent=job.module+" · "+job.action+" · "+job.state;row.append(title);
    const stage=document.createElement("p");stage.textContent=job.stage;row.append(stage);
    if(job.action==="install"&&["failed","interrupted"].includes(job.state)&&!pending.has(job.module)&&jobs.find(j=>j.module===job.module)?.id===job.id&&!status.recovery_core_only&&!status.recovery_offline&&!status.recovery_maintenance){
      const retry=document.createElement("button");retry.type="button";retry.dataset.pollFocus="retry-"+job.id;retry.textContent="Retry this application";
      retry.addEventListener("click",()=>retryInstallation(retry,job.module,job.module));row.append(retry);
    }
    if(job.total){const progress=document.createElement("progress");progress.max=job.total;progress.value=job.completed;progress.setAttribute("aria-label","Completed installation stages");row.append(progress);}
    const details=document.createElement("details");details.dataset.job=String(job.id);details.open=open.has(String(job.id));const summary=document.createElement("summary");summary.dataset.pollFocus="output-"+job.id;summary.textContent="Docker output";const pre=document.createElement("pre");pre.textContent=job.log;details.append(summary,pre);row.append(details);parent.append(row);
  }
  restorePollFocus(parent,focused);
  return changed;
}

// Derive recent notifications from already-polled durable records. Never persist
// labels, logs, paths or credentials in browser storage; only opaque read IDs.
const notificationReadKey="aftergrid-notification-read-v1";
const notificationSources={jobs:null,downloads:null,maps:null,routing:null,updates:null};
// Local core status refreshes automatically; publisher checks remain explicit.
const updateNotices={core:null,release:null,modules:new Map()};
function renderUpdateNotices(){
  if(!status?.admin)return;
  $("ag-update-notice-core").textContent=updateNotices.core||"Core update status not checked.";
  $("ag-update-notice-release").textContent=updateNotices.release||"Core release discovery not checked.";
  const root=$("ag-update-notice-modules"),lines=[...updateNotices.modules.values()].map(value=>{
    const line=document.createElement("p");line.textContent=value;return line;
  });
  if(!lines.length){const line=document.createElement("p");line.textContent="Application releases not checked in this session.";lines.push(line);}
  root.replaceChildren(...lines);
}
function setUpdateNotice(kind,value,id){
  if(!status?.admin)return;
  if(kind==="core"&&updateNotices.core?.startsWith(value+" · Checked "))return;
  const text=value+" · Checked "+new Date().toLocaleString();
  if(kind==="modules")updateNotices.modules.set(id,text);
  else updateNotices[kind]=text;
  renderUpdateNotices();
}
function clearUpdateNotices(){
  updateNotices.core=null;updateNotices.release=null;updateNotices.modules.clear();
  $("ag-update-notice-core").textContent="Core update status not checked.";
  $("ag-update-notice-release").textContent="Core release discovery not checked.";
  $("ag-update-notice-modules").replaceChildren();
  $("ag-update-notices").open=false;
}
$("ag-update-notice-open").addEventListener("click",()=>{if(status?.admin){selectSystem("core");$("portal-main").focus();}});

const notificationSourceLabels={jobs:"job history",downloads:"content downloads",maps:"map operations",routing:"routing data",updates:"core updates"};
const notificationId=/^[a-f0-9]{64}$/;
let notificationRead=new Set(),notificationSignature="";
try{
  const saved=JSON.parse(localStorage.getItem(notificationReadKey));
  if(Array.isArray(saved))notificationRead=new Set(saved.filter(x=>typeof x==="string"&&notificationId.test(x)).slice(-120));
}catch{}
function notificationItems(){
  if(!status?.admin)return [];
  const entries=new Map();
  for(const [source,rows] of Object.entries(notificationSources)){
    for(const row of (rows||[])){
      if(!row||!notificationId.test(row.notification_id||""))continue;
      if(source==="updates"){
        const labels={promoted:"AfterGrid update installed",rolled_back:"AfterGrid update rolled back",prepare_failed:"AfterGrid update preparation failed",apply_failed:"AfterGrid update installation failed"};
        if(!Object.hasOwn(labels,row.outcome)||!Number.isSafeInteger(row.notification_time)||row.notification_time<=0)continue;
        const reason=Object.hasOwn(coreFailureMessages,row.reason)?coreFailureMessages[row.reason]:"";
        const detail=row.outcome==="promoted"?"The reviewed update was installed.":row.outcome==="rolled_back"?"The previous version was restored. The update was not installed.":(reason?reason+" ":"")+"Do not retry until the failure has been reviewed.";
        entries.set(row.notification_id,{id:row.notification_id,source,stamp:row.notification_time,state:row.outcome==="promoted"?"succeeded":row.outcome==="rolled_back"?"rolled_back":"failed",title:labels[row.outcome],detail,log:Array.isArray(row.log)?row.log:[]});
        continue;
      }
      const states=source==="jobs"?["succeeded","failed","interrupted"]:["complete","pack-complete","failed"];
      if(!states.includes(row.state))continue;
      const stamp=source==="jobs"?row.created:source==="downloads"?row.updated:row.notification_time;
      if(!Number.isSafeInteger(stamp)||stamp<0)continue;
      entries.set(row.notification_id,{id:row.notification_id,source,stamp,state:row.state,
        title:source==="jobs"?String(row.module||"Application")+" · "+String(row.action||"Operation").replaceAll("-"," "):source==="maps"?"Map operation":source==="routing"?"Routing data":String(row.name||"Content archive"),
        detail:String((source==="jobs"?row.stage:row.detail)||"").slice(0,300)});
    }
  }
  return [...entries.values()].sort((a,b)=>b.stamp-a.stamp||a.id.localeCompare(b.id)).slice(0,60);
}
$("ag-review-alerts").addEventListener("click",()=>{
  if(!status?.admin)return;
  selectActivity("notifications");
  $("ag-notification-list").tabIndex=-1;
  $("ag-notification-list").focus();
});
function updateNotificationLabels(){
  const unread=notificationItems().filter(x=>!notificationRead.has(x.id));
  const count=unread.length;
  const alerts=unread.filter(item=>["failed","interrupted","rolled_back"].includes(item.state));
  $("ag-attention").hidden=!status?.admin||!alerts.length;
  $("ag-review-alerts").textContent=alerts.length===1?"Review "+alerts[0].title:"Review "+alerts.length+" alerts";
  const tab=$("ag-activity-tabs").querySelector('[data-ag-activity-tab="notifications"]');
  if(tab)tab.textContent=count?"Notifications ("+count+")":"Notifications";
  const nav=$("ag-navigation").querySelector('[data-ag-section="activity"]');
  if(nav){
    let marker=nav.querySelector(".ag-notification-count");
    if(!marker){marker=document.createElement("span");marker.className="ag-notification-count";nav.append(marker);}
    marker.hidden=!count;marker.textContent=String(count);
    nav.setAttribute("aria-label",count?"Activity, "+count+" unread notifications":"Activity");
  }
}
function setNotificationSource(source,rows){
  if(!status?.admin)return;
  notificationSources[source]=Array.isArray(rows)?rows:null;
  renderNotifications();
}
function resetNotificationFeed(){
  for(const source of Object.keys(notificationSources))notificationSources[source]=null;
  clearUpdateNotices();
  notificationSignature="";
  $("ag-notification-list").replaceChildren();
  $("ag-notification-status").textContent="";
  $("ag-notification-read-all").disabled=true;
  updateNotificationLabels();
}
function markNotificationRead(ids){
  for(const id of ids){notificationRead.delete(id);notificationRead.add(id);}
  notificationRead=new Set([...notificationRead].slice(-120));
  try{localStorage.setItem(notificationReadKey,JSON.stringify([...notificationRead]));}catch{}
  renderNotifications();
}
function renderNotifications(){
  if(!status?.admin){resetNotificationFeed();return;}
  renderUpdateNotices();
  const items=notificationItems(),unavailable=Object.entries(notificationSources).filter(([,rows])=>rows===null).map(([source])=>notificationSourceLabels[source]);
  const unread=items.filter(x=>!notificationRead.has(x.id));
  updateNotificationLabels();
  const message=(unavailable.length?"Unavailable or not checked: "+unavailable.join(", ")+". ":"")+(items.length?unread.length+" unread · "+items.length+" recent":unavailable.length?"No records available yet.":"No recent results.");
  $("ag-notification-status").textContent=message;
  const all=$("ag-notification-read-all");all.disabled=!unread.length;
  const signature=JSON.stringify([items,unread.map(x=>x.id)]);
  if(signature===notificationSignature)return;
  notificationSignature=signature;
  const root=$("ag-notification-list"),focus=root.contains(document.activeElement)?document.activeElement.dataset.notificationFocus:null;
  root.replaceChildren();
  for(const item of items){
    const row=document.createElement("article"),title=document.createElement("strong"),meta=document.createElement("p"),detail=document.createElement("p"),actions=document.createElement("div"),open=document.createElement("button");
    row.dataset.notificationId=item.id;row.dataset.unread=String(!notificationRead.has(item.id));
    title.textContent=item.title;
    const state={succeeded:"Completed",complete:item.source==="routing"?"Source staged":item.source==="maps"?"Operation completed":"Content ready","pack-complete":"Map pack completed",failed:"Failed",interrupted:"Interrupted",rolled_back:"Rolled back"}[item.state];
    meta.textContent=(notificationRead.has(item.id)?"Read":"Unread")+" · "+state+" · "+(item.source==="jobs"?"Started ":"Updated ")+new Date(item.stamp*1000).toLocaleString();
    if(["failed","interrupted","rolled_back"].includes(item.state))meta.className="ag-notification-error";
    detail.textContent=item.detail;actions.className="controls";
    open.type="button";open.className="ag-action-secondary";open.textContent={jobs:"View recent jobs",downloads:"View downloads",maps:"View map downloads",routing:"View routing data",updates:"View updates"}[item.source];
    open.dataset.notificationFocus=item.id+"-open";
    open.addEventListener("click",()=>{if(!status?.admin)return;markNotificationRead([item.id]);if(item.source==="updates")selectSystem("core");else if(item.source==="jobs")selectActivity("jobs");else selectResource(item.source==="routing"?"routing":item.source==="maps"?"maps":"downloads");$("portal-main").focus();});
    actions.append(open);
    if(item.source==="updates"){
      const log=document.createElement("button");log.type="button";log.className="ag-action-secondary";log.textContent="View log";
      log.dataset.notificationFocus=item.id+"-log";log.addEventListener("click",()=>{if(status?.admin)showCoreLog(item);});actions.append(log);
    }
    if(!notificationRead.has(item.id)){
      const read=document.createElement("button");read.type="button";read.className="ag-action-secondary";read.textContent="Mark read";read.dataset.notificationFocus=item.id+"-read";
      read.addEventListener("click",()=>{if(status?.admin)markNotificationRead([item.id]);});actions.append(read);
    }
    row.append(title,meta,detail,actions);root.append(row);
  }
  if(focus){
    const next=[...root.querySelectorAll("button")].find(b=>b.dataset.notificationFocus===focus)||[...root.querySelectorAll("button")].find(b=>b.dataset.notificationFocus===focus.replace(/-read$/,"-open"));
    next?.focus({preventScroll:true});
  }
}
$("ag-notification-read-all").addEventListener("click",()=>{if(status?.admin)markNotificationRead(notificationItems().map(x=>x.id));});

document.addEventListener("visibilitychange",()=>{
  if(!document.hidden){nextPanelCheck=0;maybeRefreshCoreUpdate(true);}
});
let polling=false,nextPanelCheck=0;
function needsFrequentChecks(){
  if(showingJobError||!pollStatus.hidden||coreStatusWatch||pending.size)return true;
  if(["activity","all"].includes(portalSelection))return true;
  return ["maps","routing","downloads"].some(source=>notificationSources[source]?.some(row=>
    ["running","queued","downloading","verifying","estimating","preparing","building"].includes(row?.state)));
}
const pollStatus=document.createElement("p");
pollStatus.id="ag-poll-status";
pollStatus.className="ag-refresh-notice";
pollStatus.setAttribute("role","status");
pollStatus.hidden=true;
$("error").after(pollStatus);
const refreshModules=document.createElement("button");refreshModules.id="ag-catalog-refresh";refreshModules.textContent="Refresh applications";refreshModules.addEventListener("click",()=>renderModules().catch(e=>error(e)));$("catalog").before(refreshModules);
setInterval(async()=>{
  if(document.hidden||polling||!status?.admin||$("dashboard").hidden||document.getElementById("ag-action-confirmation")?.open)return;
  maybeRefreshCoreUpdate();
  const now=Date.now();
  if(now<nextPanelCheck&&!needsFrequentChecks())return;
  nextPanelCheck=now+30000;
  polling=true;
  const failures=[];
  try{
    for(const [label,refreshPanel] of [
      ["activity",async()=>{
        if(await renderJobs()){
          try{await renderModules();}catch(e){jobSignature="";throw e;}
        }
      }],
      ["installation summary",()=>renderInstallationSummary(true)],
      ["content downloads",renderDownloads],
      ["regional maps",refreshMaps],
      ["routing data",refreshRoutingData]
    ]){
      if(document.hidden)return;
      if(!status?.admin)break;
      try{await refreshPanel();}catch(e){
        if(!showingJobError||!e?.jobFeedFailure)failures.push(label);
      }
    }
    if(!status?.admin)return;
    const message=failures.length?"Could not refresh "+failures.join(", ")+". Retrying automatically.":"";
    if(pollStatus.textContent!==message)pollStatus.textContent=message;
    pollStatus.hidden=!message;
  }finally{polling=false;}
},2000);

for(const [id,path] of [["setup-form","/api/setup"],["login-form","/api/login"]]){
  $(id).addEventListener("submit",async event=>{
    event.preventDefault();error("");
    const form=event.currentTarget,button=form.querySelector("button");button.disabled=true;
    try{await api(path,Object.fromEntries(new FormData(form)));form.reset();await refresh();}
    catch(e){error(e);}finally{button.disabled=false;}
  });
}
$("auth").addEventListener("click",async()=>{
  error("");
  try{if(status.admin){await api("/api/logout",{});await refresh();}else view("login");}
  catch(e){error(e);}
});
$("cancel").addEventListener("click",()=>{error("");view("dashboard");});


let directory={households:[],locations:[]};
let overviewGeneration=0,overviewOffset=0,overviewNext=null;
function option(select,value,label){
  const node=document.createElement("option");node.value=value;node.textContent=label;select.append(node);
}
function householdOptions(select,first,previous){
  select.replaceChildren();option(select,"",first);
  for(const h of directory.households)option(select,String(h.id),h.name);
  select.value=[...select.options].some(o=>o.value===previous)?previous:"";
}
function directoryButton(parent,label,handler){
  const button=document.createElement("button");button.type="button";button.textContent=label;
  button.addEventListener("click",async()=>{try{await handler();}catch(e){$("household-message").textContent=e.message;}});
  parent.append(button);
}
async function changeDirectory(path,payload){
  await api("/api/admin/households"+path,payload);
  $("household-message").textContent="Saved.";
  await refreshHouseholds();
}
function renderDirectory(){
  const filter=$("household-filter").value;
  const admin=!!status?.admin;
  $("household-editor").hidden=!admin;
  if(!admin)clearOverview();
  if(!admin){$("household-form").reset();$("location-form").reset();$("inventory-connect").reset();$("inventory-connections").replaceChildren();$("native-locations").replaceChildren();$("household-message").textContent="";}
  const root=$("household-list");root.replaceChildren();
  for(const h of directory.households){
    if(filter&&String(h.id)!==filter)continue;
    const card=document.createElement("article"),title=document.createElement("strong"),summary=document.createElement("p");
    title.textContent=h.name;
    const owned=directory.locations.filter(l=>l.owner_id===h.id).length;
    const stored=directory.locations.filter(l=>l.storage_id===h.id).length;
    summary.textContent="Locations owned: "+owned+" · Storage sites: "+stored;
    card.append(title,summary);
    if(admin){
      directoryButton(card,"Edit",()=>{const form=$("household-form");form.elements.id.value=h.id;form.elements.name.value=h.name;form.elements.name.focus();});
      directoryButton(card,"Delete",async()=>{if(await confirmPortalAction("Delete this household? Remove or reassign its location references first."))await changeDirectory("/delete",{id:h.id});});
    }
    root.append(card);
  }
  if(!directory.households.length)root.textContent="No households configured yet.";
  const locations=$("location-list");locations.replaceChildren();
  for(const l of directory.locations){
    if(filter&&String(l.owner_id)!==filter&&String(l.storage_id)!==filter)continue;
    const card=document.createElement("article"),title=document.createElement("strong"),detail=document.createElement("p"),ref=document.createElement("small");
    title.textContent=l.label+" · "+l.module;
    detail.textContent="Ownership: "+(l.owner_name||"Shared / unassigned")+" · Stored at: "+(l.storage_name||"Shared / unassigned");
    ref.textContent="Location ID: "+l.native_id;card.append(title,detail,ref);
    if(admin){
      directoryButton(card,"Edit reference",()=>{const form=$("location-form");for(const key of ["id","module","native_id","label","owner_id","storage_id"])form.elements[key].value=l[key]??"";form.elements.label.focus();});
      const report=document.createElement("div");
      directoryButton(card,"Live inventory",async()=>{
        report.textContent="Checking inventory…";
        try{
          const r=await api("/api/admin/inventory/report/"+l.id);
          report.replaceChildren();
          if(r.module==="homebox"){report.textContent=r.item_records+" item records in "+r.location+" (not unit quantity; excludes child locations).";}
          else if(!r.products.length){report.textContent="No stock entries in "+r.location+".";}
          else for(const p of r.products){const line=document.createElement("p");line.textContent=p.product+": "+p.amount+" "+p.unit;report.append(line);}
        }catch(e){report.textContent=e.message;}
      });
      card.append(report);
      directoryButton(card,"Remove reference",async()=>{if(await confirmPortalAction("Remove this AfterGrid reference only? Items in the inventory app will stay in place."))await changeDirectory("/locations/delete",{id:l.id});});
    }
    locations.append(card);
  }
  if(!locations.children.length)locations.textContent="No mapped locations for this view.";
}
async function refreshHouseholds(){
  directory=await api("/api/households");
  const filter=$("household-filter");
  householdOptions(filter,"All households",filter.value);
  for(const key of ["owner_id","storage_id"]){
    const select=$("location-form").elements[key];householdOptions(select,"Shared / unassigned",select.value);
  }
  const overviewHousehold=$("inventory-overview-household");
  const previous=overviewHousehold.value;
  householdOptions(overviewHousehold,"All households",previous);
  option(overviewHousehold,"0","Shared / unassigned");
  if(previous==="0")overviewHousehold.value="0";
  clearOverview();
  renderDirectory();
  if(status?.admin)await refreshInventoryConnections();
}
function clearOverview(){
  overviewGeneration++;
  overviewOffset=0;overviewNext=null;
  $("inventory-overview-results").replaceChildren();
  $("inventory-overview-pages").hidden=true;
  $("inventory-overview-status").hidden=true;
  $("inventory-overview-prev").disabled=true;
  $("inventory-overview-next").disabled=true;
  $("inventory-overview-form").querySelector("button").disabled=false;
}
async function loadOverview(offset){
  const generation=++overviewGeneration;
  const root=$("inventory-overview-results");
  const form=$("inventory-overview-form");
  const household=$("inventory-overview-household").value;
  const q=new URLSearchParams({basis:$("inventory-overview-basis").value,offset:String(offset)});
  if(household!=="")q.set("household",household);
  const notice=$("inventory-overview-status");
  notice.hidden=false;
  notice.textContent="Checking inventory…";
  form.querySelector("button").disabled=true;
  $("inventory-overview-prev").disabled=true;$("inventory-overview-next").disabled=true;
  try{
    const result=await api("/api/admin/inventory/overview?"+q);
    if(generation!==overviewGeneration||!status?.admin)return;
    notice.hidden=true;
    overviewOffset=result.offset;overviewNext=result.next_offset;
    $("inventory-overview-pages").hidden=overviewOffset===0&&overviewNext===null;
    root.replaceChildren();
    const summary=document.createElement("p");
    summary.textContent=result.locations.length?
      "Locations "+(result.offset+1)+"–"+(result.offset+result.locations.length)+" of "+result.total_locations+" · "+result.available_locations+" available · "+result.unavailable_locations+" unavailable. Homebox item records on this page: "+(result.homebox_item_records??"not available")+". Not unit quantities.":
      "No mapped locations match this filter.";
    root.append(summary);
    for(const item of result.locations){
      const card=document.createElement("article"),title=document.createElement("strong"),detail=document.createElement("p");
      title.textContent=item.label+" · "+item.module;
      detail.textContent="Owner: "+(item.owner_name||"Shared / unassigned")+" · Storage: "+(item.storage_name||"Shared / unassigned");
      card.append(title,detail);
      const line=document.createElement("p");
      if(item.state!=="available"){line.textContent="Unavailable: "+item.error;card.append(line);}
      else if(item.module==="homebox"){line.textContent=item.item_records+" direct item records in "+item.native_label;card.append(line);}
      else{
        line.textContent=item.products.length?"Stock in "+item.native_label:"No stock entries in "+item.native_label;
        card.append(line);
        if(item.products.length){
          const list=document.createElement("ul");
          for(const product of item.products){const li=document.createElement("li");li.textContent=product.product+": "+product.amount+" "+product.unit;list.append(li);}
          card.append(list);
        }
      }
      root.append(card);
    }
    $("inventory-overview-prev").disabled=offset===0;
    $("inventory-overview-next").disabled=overviewNext===null;
  }catch(e){
    if(generation!==overviewGeneration||!status?.admin)return;
    notice.hidden=false;
    notice.textContent=(root.childElementCount?"Showing previous results. ":"")+e.message;
    $("inventory-overview-prev").disabled=overviewOffset===0;
    $("inventory-overview-next").disabled=overviewNext===null;
  }
  finally{if(generation===overviewGeneration)form.querySelector("button").disabled=false;}
}
$("inventory-overview-form").addEventListener("submit",event=>{event.preventDefault();loadOverview(0);});
$("inventory-overview-household").addEventListener("change",clearOverview);
$("inventory-overview-basis").addEventListener("change",clearOverview);
$("inventory-overview-prev").addEventListener("click",()=>loadOverview(Math.max(0,overviewOffset-8)));
$("inventory-overview-next").addEventListener("click",()=>{if(overviewNext!==null)loadOverview(overviewNext);});
$("household-filter").addEventListener("change",renderDirectory);
$("household-refresh").addEventListener("click",()=>refreshHouseholds().catch(e=>{$("household-message").textContent=e.message;}));
// Hidden inputs retain their last assigned value across a native form reset.
for(const id of ["household-form","location-form"]){
  $(id).addEventListener("reset",event=>{event.currentTarget.elements.id.value="";});
}
$("household-reset").addEventListener("click",()=>$("household-form").reset());
$("location-reset").addEventListener("click",()=>$("location-form").reset());
$("household-form").addEventListener("submit",async event=>{
  event.preventDefault();const form=event.currentTarget;const v=Object.fromEntries(new FormData(form));
  try{await changeDirectory("",{id:v.id?Number(v.id):null,name:v.name});form.reset();}catch(e){$("household-message").textContent=e.message;}
});
$("location-form").addEventListener("submit",async event=>{
  event.preventDefault();const form=event.currentTarget;const v=Object.fromEntries(new FormData(form));
  for(const key of ["id","owner_id","storage_id"])v[key]=v[key]?Number(v[key]):null;
  try{await changeDirectory("/locations",v);form.reset();}catch(e){$("household-message").textContent=e.message;}
});

async function refreshInventoryConnections(){
  const result=await api("/api/admin/inventory/connections");
  if(!status?.admin)return;
  const root=$("inventory-connections");root.replaceChildren();
  for(const [module,connected] of Object.entries(result)){
    const row=document.createElement("article"),p=document.createElement("p");
    p.textContent=module+" — "+(connected?"Key saved":"Not connected");row.append(p);
    if(connected){
      directoryButton(row,"Discover locations",async()=>showNativeLocations(module,(await api("/api/admin/inventory/locations/"+module)).locations));
      directoryButton(row,"Disconnect",async()=>{
        if(!await confirmPortalAction("Forget the saved API key? Your inventory and linked locations will stay in place."))return;
        await api("/api/admin/inventory/disconnect",{module});clearOverview();$("native-locations").replaceChildren();await refreshInventoryConnections();
      });
    }
    root.append(row);
  }
}
function showNativeLocations(module,locations){
  if(!status?.admin)return;
  const root=$("native-locations");root.replaceChildren();
  if(!locations.length){root.textContent="No locations found in "+module+".";return;}
  for(const l of locations){
    const row=document.createElement("article"),p=document.createElement("p");p.textContent=l.label;row.append(p);
    directoryButton(row,"Use location",()=>{
      const existing=directory.locations.find(x=>x.module===module&&x.native_id===l.native_id);
      const form=$("location-form");form.reset();
      form.elements.module.value=module;form.elements.native_id.value=l.native_id;form.elements.label.value=l.label;
      if(existing)for(const key of ["id","owner_id","storage_id"])form.elements[key].value=existing[key]??"";
      revealResource(form);form.elements.label.focus();
    });
    root.append(row);
  }
}
$("inventory-connect").addEventListener("submit",async event=>{
  event.preventDefault();const form=event.currentTarget,button=form.querySelector("button");button.disabled=true;
  const data=Object.fromEntries(new FormData(form));form.elements.key.value="";
  try{const r=await api("/api/admin/inventory/connect",data);clearOverview();await refreshInventoryConnections();showNativeLocations(data.module,r.locations);$("household-message").textContent=r.locations.length?"Connected. Choose a location.":"Connected.";}
  catch(e){$("household-message").textContent=e.message;}
  finally{button.disabled=false;}
});
async function refreshMaps(){
  let result;
  try{result=await api("/api/admin/maps");}
  catch(e){setNotificationSource("maps",null);throw e;}
  if(!status?.admin)return;
  setNotificationSource("maps",[result]);
  const root=$("map-status");root.replaceChildren();
  const state=document.createElement("p");state.textContent="Map operation: "+result.state+" — "+(result.detail||"");root.append(state);
  if(result.estimate_bytes!==undefined){
    if(Array.isArray(result.bbox)&&result.bbox.length===4){
      const selected=document.createElement("p");
      selected.textContent="Estimated "+(result.archive||"region.pmtiles")+": "+result.bbox.map(v=>Number(v).toFixed(3)).join(", ")+" · build "+result.build+" · zoom "+result.zoom;
      root.append(selected);
    }
    const p=document.createElement("p");p.textContent="Estimated archive: "+bytes(result.estimate_bytes)+" (approximate; extra space required)";root.append(p);
  }
  const free=document.createElement("p");free.textContent="Available storage: "+bytes(result.free_bytes);root.append(free);
  for(const file of result.files){const p=document.createElement("p");p.textContent=file.name+" — "+bytes(file.size_bytes);root.append(p);}
  for(const item of result.archives||[]){if(item.name==="region.pmtiles")continue;const p=document.createElement("p");p.textContent=item.name+" — "+bytes(item.size_bytes)+" · "+item.coverage.state;root.append(p);}
  if(result.output){const pre=document.createElement("pre");pre.textContent=result.output;root.append(pre);}
  if(result.storage_estimate){
    const e=result.storage_estimate;
    const p=document.createElement("p");
    p.textContent="Required free space: "+bytes(e.required_free_bytes)+" (includes reserve). "+(!e.within_limit?"Choose a smaller area or lower zoom.":!e.fits?"Free more storage or choose a smaller area.":"Enough space for estimated archive.");
    root.append(p);
  }
  if(result.pack_storage_estimate){
    const e=result.pack_storage_estimate;
    for(const item of result.pack_items){const p=document.createElement("p");p.textContent=item.name+" — "+bytes(item.estimate_bytes);root.append(p);}
    const p=document.createElement("p");p.textContent="Estimated retained archives: "+bytes(e.archive_bytes)+". Temporary and retained storage: "+bytes(e.peak_additional_bytes)+". Required free space including reserve: "+bytes(e.required_free_bytes)+". "+(!e.within_limit?"Choose smaller regions or lower zoom.":e.fits?"Estimated space available.":"Reduce scope or free storage.")+(e.overlapping_bounds.length?" Some bounds overlap; estimate includes all archive bytes.":"");root.append(p);
  }
  if(result.storage_estimate||result.pack_storage_estimate){
    const p=document.createElement("p");p.textContent="Check backup storage separately; Kopia repository growth is not estimated.";root.append(p);
  }
  if(Array.isArray(result.completed)&&Array.isArray(result.pack_items)){
    const progress=document.createElement("p");progress.textContent=result.completed.length+" of "+result.pack_items.length+" regions verified"+(result.current_region?" · "+result.current_region:"");root.append(progress);
  }
  const packButton=$("map-pack-download");
  packButton.hidden=result.state!=="pack-estimated";
  packButton.disabled=!result.pack_storage_estimate?.fits||!!(status.recovery_core_only||status.recovery_offline||status.recovery_maintenance);
  packButton.dataset.token=result.pack_token||"";
  $("map-download").hidden=result.state!=="estimated";
  $("map-download").disabled=result.storage_estimate?.fits===false;
  window.dispatchEvent(new CustomEvent("aftergrid-map-coverage",{detail:{...result,restricted:!!(status.recovery_core_only||status.recovery_offline||status.recovery_maintenance)}}));
}
$("map-estimate").addEventListener("submit",async event=>{
  event.preventDefault();
  const v=Object.fromEntries(new FormData(event.currentTarget));
  try{await api("/api/admin/maps/estimate",{build:v.build||null,bbox:[v.west,v.south,v.east,v.north].map(Number),zoom:Number(v.zoom),...(v.archive_slug?{archive:"region-"+v.archive_slug+".pmtiles"}:{})});await refreshMaps();}
  catch(e){error(e);}
});
$("region-verify").addEventListener("click",async()=>{
  if(!await confirmPortalAction("Verify the existing local map archive? This is a read-only native structure check."))return;
  try{await api("/api/admin/maps/verify-local",{});await refreshMaps();}catch(e){error(e);}
});
$("map-pack-download").addEventListener("click",async()=>{
  const button=$("map-pack-download"),token=button.dataset.token;
  if(button.disabled||!token)return;
  if(!await confirmPortalAction("Download the reviewed map pack? Internet and free storage are required. Completed maps will be kept if a later region fails."))return;
  button.disabled=true;
  try{await api("/api/admin/maps/pack-download",{token});await refreshMaps();}
  catch(e){error(e);await refreshMaps();}
});
$("map-download").addEventListener("click",async()=>{
  if(!await confirmPortalAction("Download this regional archive? Internet and free storage are required."))return;
  try{await api("/api/admin/maps/download",{});await refreshMaps();}catch(e){error(e);}
});
async function refreshRoutingData(){
  let r;
  try{r=await api("/api/admin/routing-data");}
  catch(e){setNotificationSource("routing",null);throw e;}
  if(!status?.admin)return;
  setNotificationSource("routing",[r]);
  const select=$("routing-estimate").elements.region;
  if(!select.options.length)for(const item of r.regions)option(select,item.id,item.name);
  const root=$("routing-status");root.replaceChildren();
  function line(value){const p=document.createElement("p");p.textContent=value;root.append(p);}
  line("Routing data: "+r.state+" — "+(r.detail||""));
  line("Available storage: "+bytes(r.free_bytes));
  if(r.size_bytes!==undefined){
    const region=r.regions?.find(item=>item.id===r.region);
    if(r.catalog?.name)line("Selected dataset: "+r.catalog.name);else if(region)line("Selected dataset: "+region.name);
    line("PBF size: "+bytes(r.size_bytes)+" (graph requires additional space)");
  }
  for(const file of r.files)line(file.name+" — "+bytes(file.size_bytes));
  if(r.state==="downloading"&&r.size_bytes){const p=document.createElement("progress");p.max=r.size_bytes;p.value=r.bytes||0;root.append(p);line(bytes(r.bytes||0)+" downloaded");}
  line("Selected on disk: "+r.selected_slot+" · "+(r.graph_ready?"prepared":"not prepared")+" (see application status for actual availability)");
  line("Slot A: "+(r.original_ready?"ready":"not prepared")+" · Slot B: "+(r.candidate_ready?"ready":"not prepared"));
  for(const archived of r.archives||[])line("Retained archive: "+archived.name+(archived.complete?"":" (incomplete; inspect storage)"));
  const controls=$("routing-graph-controls");
  const focused=pollFocusKey(controls);
  controls.replaceChildren();
  const busy=pending.has("routing")||["estimating","downloading","verifying"].includes(r.state);
  function graphButton(label,action,question){
    const b=document.createElement("button");b.type="button";b.dataset.pollFocus="routing-"+action;b.textContent=label;b.disabled=busy;
    b.addEventListener("click",async()=>{if(!await confirmPortalAction(question))return;b.disabled=true;try{await api("/api/admin/modules/routing/"+action,{});await renderJobs();await renderModules();await refreshRoutingData();}catch(e){error(e);b.disabled=false;}});controls.append(b);
  }
  const a=r.selected_slot==="tiles", b=r.selected_slot==="tiles-next";
  if((a&&r.original_ready&&!r.candidate_occupied&&r.files.some(f=>f.name==="incoming.osm.pbf"))||(b&&r.candidate_ready&&!r.original_occupied&&r.files.some(f=>f.name==="region.osm.pbf")))
    graphButton("Prepare inactive graph slot","prepare-graph","Build a separate graph? This uses substantial CPU, RAM and disk. Existing routing remains selected.");
  if(r.original_ready&&r.candidate_ready&&a){
    graphButton("Switch to slot B","activate-graph","Switch routing to slot B? Routing briefly stops. Slot A is retained.");
    graphButton("Archive inactive slot B","archive-replacement","Move inactive slot B and its source into retained archives? This frees the slot, not disk space. Slot B will no longer be available for immediate rollback.");
  }
  if(r.original_ready&&r.candidate_ready&&b){
    graphButton("Switch to slot A","rollback-graph","Switch routing to slot A? Routing briefly stops. Slot B is retained.");
    graphButton("Archive inactive slot A","archive-original","Move inactive slot A and its source into retained archives? This frees the slot, not disk space. Slot A will no longer be available for immediate rollback.");
  }
  restorePollFocus(controls,focused);
  if(r.storage_estimate){
    const e=r.storage_estimate;
    line("Required free space for download: "+bytes(e.required_free_bytes)+" (includes reserve). "+(!e.within_limit?"Choose a smaller dataset.":!e.fits?"Free more storage or choose a smaller dataset.":"Enough space for PBF download."));
    if(e.graph_min_free_now_bytes!==undefined)line("Minimum free space for download and graph preparation: "+bytes(e.graph_min_free_now_bytes)+". "+(e.graph_min_fits?"Minimum met; actual build may need more.":"Graph preparation may need more storage."));
    line("Actual graph size and RAM vary. Check available backup storage separately; Kopia repository growth is not estimated.");
  }
  if(r.pack_storage_estimate?.prebuilt){
    const e=r.pack_storage_estimate;
    line("Prebuilt Carolinas and Georgia routes · "+bytes(e.transfer_bytes)+" download · "+bytes(e.required_free_bytes)+" free space required.");
  }else if(r.pack_storage_estimate){
    const e=r.pack_storage_estimate;
    for(const item of r.pack_items)line(item.name+" — "+bytes(item.size_bytes));
    line("Total source transfer: "+bytes(e.transfer_bytes)+" · Temporary and merged source storage allowance: "+bytes(e.peak_additional_bytes)+" · Required free space including reserve: "+bytes(e.required_free_bytes)+".");
    line(e.same_dated_snapshot_candidate?"Matching dated filenames; snapshot consistency still needs verification.":"Matching dated snapshots not established.");
    line(!e.within_limit?"Reduce selected routing regions to stay within the 2 GiB total source cap.":!e.fits?"Insufficient space for bounded merge.":"Estimated merge storage floor met.");
    line(e.pilot_fits?"Small merge pilot available. Exact source replication timestamps must match after download.":e.transfer_bytes>e.pilot_input_limit_bytes?"Choose smaller regions or one provider extract. Multi-source routing is limited to 32 MiB total source data.":!e.within_limit?"Choose fewer or smaller routing regions.":"Free more storage or choose smaller regions before confirming the merge.");
    if(e.graph_min_free_now_bytes!==undefined&&e.within_limit&&e.transfer_bytes<=e.pilot_input_limit_bytes){
      line("Conservative minimum free space for merge and graph preparation: "+bytes(e.graph_min_free_now_bytes)+". "+(e.graph_min_fits?"Minimum met; actual graph build may need more.":"Graph preparation may need more storage."));
    }
    line("Actual graph size and RAM vary. Check available backup storage separately; Kopia repository growth is not estimated.");
  }
  const packButton=$("routing-pack-download");
  packButton.hidden=r.state!=="pack-estimated";
  packButton.disabled=!r.pack_storage_estimate?.pilot_fits||!!(status.recovery_core_only||status.recovery_offline||status.recovery_maintenance);
  packButton.dataset.token=r.pack_token||"";
  $("routing-download").hidden=r.state!=="estimated";
  $("routing-download").disabled=r.storage_estimate?.fits===false;
  window.dispatchEvent(new CustomEvent("aftergrid-routing-coverage",{detail:{...r,restricted:!!(status.recovery_core_only||status.recovery_offline||status.recovery_maintenance)}}));
}
$("routing-estimate").addEventListener("submit",async event=>{
  event.preventDefault();try{await api("/api/admin/routing-data/estimate",{region:event.currentTarget.elements.region.value});await refreshRoutingData();}catch(e){error(e);}
});
$("routing-pack-download").addEventListener("click",async()=>{
  const button=$("routing-pack-download"),token=button.dataset.token;
  if(button.disabled||!token)return;
  if(!await confirmPortalAction("Download and merge this small routing pack? The active graph is retained. Graph preparation is a separate step."))return;
  button.disabled=true;
  try{await api("/api/admin/routing-data/pack-download",{token});await refreshRoutingData();}
  catch(e){error(e);await refreshRoutingData();}
});
$("routing-download").addEventListener("click",async()=>{
  if(!await confirmPortalAction("Download selected PBF? Existing routing graph will not be replaced."))return;
  try{await api("/api/admin/routing-data/download",{});await refreshRoutingData();}catch(e){error(e);}
});
refresh().catch(e=>error(e));
