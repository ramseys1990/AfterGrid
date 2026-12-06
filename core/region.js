"use strict";
(()=>{
  const canvas=document.getElementById("region-canvas");
  const form=document.getElementById("map-estimate");
  const preset=document.getElementById("region-preset"),view=document.getElementById("region-view");
  const ctx=canvas.getContext("2d");
  if(!ctx)return;
  const extents={world:[-180,-85,180,85],us:[-130,20,-60,55],southeast:[-91,24,-73,39],europe:[-15,30,45,72]};
  const presets={sc:[-83.4,31.9,-78.4,35.3],nc:[-84.4,33.7,-75.3,36.7],ga:[-85.7,30.3,-80.7,35.1],tn:[-90.4,34.9,-81.6,36.7],va:[-83.7,36.5,-75.1,39.5],fl:[-87.7,24.3,-79.8,31.1],liechtenstein:[9.45,47.04,9.63,47.28],southeast:[-89,29,-75,37]};
  const fields=["west","south","east","north"];
  let land=[],box=null,anchor=null,coverage=null,requested=null,retained=[];
  function projection(lon,lat){const [w,s,e,n]=extents[view.value];return [(lon-w)/(e-w)*canvas.width,(n-lat)/(n-s)*canvas.height];}
  function coordinate(event){
    const r=canvas.getBoundingClientRect(),[w,s,e,n]=extents[view.value];
    const x=Math.min(1,Math.max(0,(event.clientX-r.left)/r.width));
    const y=Math.min(1,Math.max(0,(event.clientY-r.top)/r.height));
    return [w+x*(e-w),n-y*(n-s)];
  }
  function draw(){
    ctx.fillStyle="#bdd7e5";ctx.fillRect(0,0,canvas.width,canvas.height);
    ctx.fillStyle="#dce3cc";ctx.strokeStyle="#839181";ctx.lineWidth=.6;
    for(const feature of land){
      const g=feature.geometry;if(!g)continue;
      const polygons=g.type==="Polygon"?[g.coordinates]:g.type==="MultiPolygon"?g.coordinates:[];
      for(const polygon of polygons){
        ctx.beginPath();
        for(const ring of polygon){for(let i=0;i<ring.length;i++){const [x,y]=projection(...ring[i]);if(i)ctx.lineTo(x,y);else ctx.moveTo(x,y);}ctx.closePath();}
        ctx.fill("evenodd");ctx.stroke();
        ctx.save();ctx.clip("evenodd");ctx.strokeStyle="#aa682d99";ctx.lineWidth=1;
        for(let x=-canvas.height;x<canvas.width;x+=9){ctx.beginPath();ctx.moveTo(x,canvas.height);ctx.lineTo(x+canvas.height,0);ctx.stroke();}
        ctx.restore();
      }
    }
    // Draw every independently verified archive extent. Never fill a
    // combined bounding box (which would falsely mark intervening gaps).
    for(const item of retained){
      const [w,s,e,n]=item.bbox,[x,y]=projection(w,n),[x2,y2]=projection(e,s);
      ctx.fillStyle="#427e4b99";ctx.fillRect(x,y,x2-x,y2-y);
      ctx.strokeStyle="#2e6738";ctx.lineWidth=2;ctx.strokeRect(x,y,x2-x,y2-y);
    }
    if(requested){
      ctx.strokeStyle="#123e61";ctx.lineWidth=2;ctx.fillStyle="#184d6933";
      for(const polygon of requested.polygons){
        ctx.beginPath();
        for(const ring of polygon){ring.forEach((point,i)=>{const [x,y]=projection(...point);if(i)ctx.lineTo(x,y);else ctx.moveTo(x,y);});ctx.closePath();}
        ctx.fill("evenodd");ctx.stroke();
      }
    }
    if(box){const [x,y]=projection(box[0],box[3]),[x2,y2]=projection(box[2],box[1]);ctx.fillStyle="#184d6955";ctx.fillRect(x,y,x2-x,y2-y);ctx.strokeStyle="#123e61";ctx.lineWidth=2;ctx.strokeRect(x,y,x2-x,y2-y);}
  }
  function setBox(next){box=next;fields.forEach((field,i)=>form.elements[field].value=next[i].toFixed(4));draw();}
  function fromInputs(){const next=fields.map(f=>form.elements[f].value===""?NaN:Number(form.elements[f].value));box=next.every(Number.isFinite)&&next[0]<next[2]&&next[1]<next[3]?next:null;draw();}
  function selection(a,b){return [Math.min(a[0],b[0]),Math.min(a[1],b[1]),Math.max(a[0],b[0]),Math.max(a[1],b[1])];}
  canvas.addEventListener("pointerdown",event=>{if(event.button!==0)return;selectionGeneration++;requested=null;anchor=coordinate(event);canvas.setPointerCapture(event.pointerId);preset.value="";});
  canvas.addEventListener("pointermove",event=>{if(anchor){box=selection(anchor,coordinate(event));draw();}});
  canvas.addEventListener("pointerup",event=>{if(!anchor)return;const next=selection(anchor,coordinate(event));anchor=null;if(next[2]-next[0]>.0001&&next[3]-next[1]>.0001)setBox(next);else fromInputs();});
  canvas.addEventListener("pointercancel",()=>{anchor=null;fromInputs();});
  preset.addEventListener("change",()=>{if(presets[preset.value]){selectionGeneration++;requested=null;view.value=preset.value==="liechtenstein"?"europe":"southeast";setBox(presets[preset.value]);}});
  view.addEventListener("change",draw);
  for(const field of fields)form.elements[field].addEventListener("input",()=>{selectionGeneration++;requested=null;preset.value="";fromInputs();});
  window.addEventListener("aftergrid-map-coverage",event=>{
    coverage=event.detail.coverage;
    const archives=event.detail.archives;
    retained=(Array.isArray(archives)?archives.map(a=>a.coverage):[coverage]).filter(c=>c?.state==="verified"&&Array.isArray(c.bbox)&&c.bbox.length===4&&c.bbox.every(Number.isFinite));
    canvas.dataset.verifiedExtents=String(retained.length);
    const note=document.getElementById("region-coverage");
    const verified=coverage?.state==="verified";
    const extent=coverage?.bbox?.map(v=>v.toFixed(3)).join(", ");
    note.textContent=verified?"Verified local map extent: "+extent+" · zoom "+coverage.min_zoom+"–"+coverage.max_zoom+"."
      :coverage?.state==="declared"?"Local archive declares bounds "+extent+"; verify before marking coverage."
      :coverage?.state==="unverified"?"Local archive could not be verified.":"No local PMTiles archive.";
    if(Array.isArray(archives)&&archives.some(a=>a.name!=="region.pmtiles")){
      const declared=archives.filter(a=>a.coverage?.state!=="verified").length;
      note.textContent=retained.length+" verified local map extent"+(retained.length===1?"":"s")+". "+(declared?declared+" archive"+(declared===1?" needs":"s need")+" verification. ":"")+"Extents do not guarantee every tile is present.";
    }
    const verify=document.getElementById("region-verify");
    verify.hidden=coverage?.state!=="declared";verify.disabled=event.detail.restricted||["estimating","downloading","verifying"].includes(event.detail.state);
    draw();
  });
  window.addEventListener("aftergrid-routing-coverage",event=>{
    const r=event.detail;
    const source=r.selected_graph_source;
    document.getElementById("region-routing").textContent=(source?"Selected graph built from verified source: "+source.name+". ":r.verified_dataset?"Verified routing dataset: "+r.verified_dataset.name+". ":"No current region-specific routing verification. ")+(r.graph_ready?source?"Graph prepared; route availability still requires a running service.":"Selected graph prepared; source match not established.":"Selected graph not prepared.");
  });
  const searchForm=document.getElementById("geography-search");
  const downloadTab=document.getElementById("offline-download-tab"),libraryTab=document.getElementById("offline-library-tab");
  const library=document.getElementById("offline-library"),downloadPanel=document.getElementById("offline-download-panel");
  function mapTab(mode){
    const downloading=mode==="download";
    downloadTab.setAttribute("aria-pressed",String(downloading));
    libraryTab.setAttribute("aria-pressed",String(!downloading));
    downloadPanel.hidden=!downloading;library.hidden=downloading;
  }
  downloadTab.addEventListener("click",()=>mapTab("download"));
  libraryTab.addEventListener("click",()=>mapTab("library"));
  document.getElementById("offline-find-maps").addEventListener("click",()=>{mapTab("download");searchForm.elements.q.focus();});
  document.getElementById("marketplace-geography").addEventListener("click",()=>{
    selectResource("maps");mapTab("download");
    searchForm.elements.q.focus();
  });
  window.addEventListener("aftergrid-map-coverage",event=>{
    const r=event.detail,list=document.getElementById("offline-library-list"),note=document.getElementById("offline-library-note");
    const rows=Array.isArray(r.archives)?r.archives:[];
    list.replaceChildren();
    note.textContent=rows.length?rows.length+" local map"+(rows.length===1?"":"s"):"No downloaded maps yet.";
    for(const item of rows){
      const card=document.createElement("article");card.className="ag-offline-map-card";
      const matched=r.pack_items?.find(row=>row.archive===item.name);
      // The stable filename is a label for older archives, not proof of geographic coverage.
      const label=matched?.name||(item.name==="region.pmtiles"?"Local map":item.name.replace(/^region-/,"").replace(/-[a-f0-9]{16}\.pmtiles$/,"").replace(/\.pmtiles$/,"").replace(/[-_]/g," "));
      card.append(node("strong",label),node("p",item.coverage?.state==="verified"?"Verified offline map":"Local map needs verification"));
      if(Number.isFinite(item.size_bytes))card.append(node("small",bytes(item.size_bytes)));
      list.append(card);
    }
    const summary=document.getElementById("offline-map-summary");summary.replaceChildren();
    const state=r.state,estimate=r.pack_storage_estimate||r.storage_estimate;
    if(state==="idle")return;
    const labels={estimating:"Checking download size…",estimated:"Ready to download", "pack-estimated":"Ready to download",downloading:"Downloading maps…",verifying:"Checking downloaded maps…",complete:"Map operation complete","pack-complete":"Maps downloaded and verified",failed:"Map operation failed"};
    summary.append(node("strong",labels[state]||"Map operation"));
    if(estimate){
      if(r.pack_items?.length)summary.append(node("p",r.pack_items.map(row=>row.name).join(", ")));
      summary.append(node("p","Estimated download: "+bytes(estimate.archive_bytes)),node("p","Required free space: "+bytes(estimate.required_free_bytes)+" · Available: "+bytes(estimate.free_bytes)));
      if(!estimate.fits)summary.append(node("p",estimate.within_limit?"Free more storage or choose a smaller area.":"Choose a smaller area."));
    }
    if(Array.isArray(r.completed)&&Array.isArray(r.pack_items)&&["downloading","verifying","pack-complete","failed"].includes(state)){
      summary.append(node("p",r.completed.length+" of "+r.pack_items.length+" areas verified"+(r.current_region?" · "+r.current_region:"")));
    }
    if(state==="failed")summary.append(node("p","Try estimating again. Previously downloaded maps are retained."));
  });
  const result=document.getElementById("geography-results"),note=document.getElementById("geography-status");
  const refresh=document.getElementById("geography-refresh"),prev=document.getElementById("geography-prev"),next=document.getElementById("geography-next");
  let q="",offset=0,generation=0,selectionGeneration=0,loading=false;
  function node(tag,text){const e=document.createElement(tag);e.textContent=text;return e;}
  const group=document.getElementById("geography-group"),selectedRoot=document.getElementById("geography-selected"),selectionNote=document.getElementById("geography-selection-status");
  const selected=new Map();
  let groupRows=[],reviewGeneration=0,presetGeneration=0,packGeneration=0;
  const navigation=document.getElementById("geography-navigation"),estimateButton=document.getElementById("geography-estimate-maps");
  const navigationPanel=document.getElementById("offline-navigation-review"),navigationStatus=document.getElementById("offline-navigation-status"),navigationRetry=document.getElementById("offline-navigation-retry"),navigationConfirm=document.getElementById("offline-navigation-confirm"),navigationPrepare=document.getElementById("offline-navigation-prepare");
  const confirmButton=document.getElementById("offline-map-confirm"),legacyPack=document.getElementById("map-pack-download"),legacySingle=document.getElementById("map-download");
  const activeStates=["estimating","downloading","verifying"];
  let mapJob=null,requestBusy=false,pendingEstimate=false,estimateTimer=null,guidedToken=null,lastGuidedToken=null,estimateError="",selectionMessage="",confirming=false;
  let navJob=null,navToken=null,navPending=false,navBusy=false,navError="",navRevision=0;
  function mapsSelected(){return selected.size>0;}
  function validScope(){return selected.size<=12;}
  function navigationSelected(){return selected.size>0&&navigation.checked;}
  function renderNavigation(){
    const r=navJob,current=navToken&&r&&(r.estimate_token===navToken||r.pack_token===navToken);
    navigationPanel.hidden=!navigationSelected();
    navigationStatus.replaceChildren();navigationConfirm.hidden=true;navigationConfirm.disabled=true;navigationPrepare.hidden=true;navigationRetry.hidden=true;
    if(!navigationSelected())return;
    if(selected.size>4){navigationStatus.append(node("p","Navigation supports up to four areas. Choose a smaller selection or download maps only."));return;}
    if(navError){navigationStatus.append(node("p",navError));navigationRetry.hidden=false;navigationRetry.disabled=navBusy;return;}
    if(!current){navigationStatus.append(node("p",activeStates.includes(r?.state)&&!navBusy?"Waiting for the current navigation operation to finish.":"Checking navigation size…"));return;}
    const estimate=r.pack_storage_estimate||r.storage_estimate;
    if(estimate){
      const fits=r.state==="pack-estimated"?estimate.pilot_fits:estimate.fits;
      navigationStatus.append(node("p","Navigation download: "+bytes(estimate.transfer_bytes??estimate.archive_bytes)),node("p","Minimum free space for navigation preparation: "+bytes(estimate.graph_min_free_now_bytes)+" (actual requirements may be higher)."));
      if(!fits||!estimate.graph_min_fits)navigationStatus.append(node("p","Navigation needs a smaller area or more storage. You can still download maps only."));
      else if(mapJob?.pack_token!==guidedToken||mapJob?.state!=="pack-complete")navigationStatus.append(node("p","Download maps first; navigation storage will be checked again afterwards."));
      navigationConfirm.hidden=false;
      navigationConfirm.disabled=!fits||!estimate.graph_min_fits||r.restricted||navBusy||confirming||!guidedToken||mapJob?.pack_token!==guidedToken||mapJob?.state!=="pack-complete";
    }else if(r.state==="failed"){navigationStatus.append(node("p","Navigation operation failed. "+(r.detail||"Try again.")));navigationRetry.hidden=false;navigationRetry.disabled=navBusy;}
    else if(r.state==="complete"||r.state==="pack-complete"){navigationStatus.append(node("p","Navigation data downloaded and verified. Prepare navigation before using directions."));navigationPrepare.hidden=false;}
    else{navigationStatus.append(node("p",r.state==="downloading"?"Downloading navigation data…":r.state==="verifying"?"Verifying navigation data…":"Checking navigation size…"));if(r.state==="downloading"&&r.size_bytes){const p=document.createElement("progress");p.max=r.size_bytes;p.value=r.bytes||0;navigationStatus.append(p,node("p",bytes(r.bytes||0)+" downloaded"));}}
  }
  function scheduleNavigation(){
    navRevision++;navToken=null;navError="";navPending=navigationSelected()&&selected.size<=4;renderNavigation();if(navPending)runNavigationEstimate();
  }
  async function runNavigationEstimate(){
    if(!navPending||navBusy||activeStates.includes(navJob?.state)||navJob?.restricted)return;
    navPending=false;navBusy=true;const revision=navRevision,ids=[...selected.keys()];renderNavigation();
    try{const reply=await api(ids.length===1?"/api/admin/geography/routing-estimate":"/api/admin/geography/routing-pack-estimate",ids.length===1?{id:ids[0]}:{regions:ids});if(!/^[a-f0-9]{32}$/.test(reply.estimate_token||""))throw Error("Could not identify the navigation estimate.");if(revision===navRevision)navToken=reply.estimate_token;await refreshRoutingData();}
    catch(e){if(revision===navRevision)navError=e.message;}
    finally{navBusy=false;renderNavigation();if(navPending)runNavigationEstimate();}
  }
  window.addEventListener("aftergrid-routing-coverage",event=>{navJob=event.detail;if(navToken&&!navBusy&&navJob.estimate_token!==navToken&&navJob.pack_token!==navToken&&!activeStates.includes(navJob.state)){navToken=null;navError="Navigation estimate changed. Check the area again.";}renderNavigation();if(navPending&&!navBusy&&!activeStates.includes(navJob.state))runNavigationEstimate();});
  navigation.addEventListener("change",scheduleNavigation);
  navigationRetry.addEventListener("click",scheduleNavigation);
  navigationConfirm.addEventListener("click",async()=>{
    if(navigationConfirm.disabled||!navToken)return;
    const token=navToken,mapToken=guidedToken;navBusy=true;renderNavigation();
    try{
      // Refresh the actual remaining disk space after the maps transfer.
      await refreshMaps();await refreshRoutingData();
      const r=navJob,estimate=r?.pack_storage_estimate||r?.storage_estimate;
      if(!navigationSelected()||navToken!==token||guidedToken!==mapToken||mapJob?.pack_token!==mapToken||mapJob?.state!=="pack-complete"||mapJob.restricted||r?.restricted||
        (r?.estimate_token!==token&&r?.pack_token!==token)||!["estimated","pack-estimated"].includes(r?.state)||
        !(r.state==="pack-estimated"?estimate?.pilot_fits:estimate?.fits)||!estimate?.graph_min_fits)throw Error("Storage or selection changed. Review navigation again.");
      await api(r.state==="pack-estimated"?"/api/admin/routing-data/pack-download":"/api/admin/routing-data/confirm",{token});await refreshRoutingData();
    }
    catch(e){navError=e.message;await refreshRoutingData().catch(()=>{});}
    finally{navBusy=false;renderNavigation();}
  });
  navigationPrepare.addEventListener("click",()=>{selectResource("routing");refreshRoutingData().catch(e=>error(e.message));});
  function renderGuided(){
    const guided=mapsSelected(),r=mapJob;
    if(guided||lastGuidedToken&&r?.pack_token===lastGuidedToken)legacyPack.hidden=true;
    if(guided)legacySingle.hidden=true;
    const current=guided&&guidedToken&&r?.pack_token===guidedToken;
    confirmButton.hidden=!(current&&r.state==="pack-estimated");
    confirmButton.disabled=!current||r.state!=="pack-estimated"||!r.pack_storage_estimate?.fits||!!r.restricted||confirming;
    confirmButton.textContent="Download "+(selected.size===1?[...selected.values()][0].name+" maps":"selected maps");
    estimateButton.hidden=!guided||!estimateError;
    estimateButton.disabled=requestBusy||!validScope()||!!r?.restricted;
    renderNavigation();
    if(guided&&!current){
      const summary=document.getElementById("offline-map-summary");
      summary.replaceChildren();
      if(estimateError)summary.append(node("p",estimateError));
      else if(!validScope())summary.append(node("p","Choose fewer areas for this download."));
      else if(r?.restricted)summary.append(node("p","Downloads are unavailable in the current maintenance mode."));
      else if(activeStates.includes(r?.state)&&!requestBusy)summary.append(node("p","Another map operation is running. Your selection will be checked when it finishes."));
      else if(pendingEstimate||requestBusy)summary.append(node("p","Checking download size…"));
      else summary.append(node("p","Check the current selection again before downloading."));
    }
    if(guided&&current&&r.state==="failed"&&!requestBusy)estimateButton.hidden=false;
    if(!guided&&lastGuidedToken&&r?.pack_token===lastGuidedToken&&r.state==="pack-estimated")document.getElementById("offline-map-summary").replaceChildren();
  }
  function scheduleEstimate(){
    clearTimeout(estimateTimer);
    guidedToken=null;estimateError="";
    pendingEstimate=mapsSelected()&&validScope();
    renderGuided();
    if(pendingEstimate)estimateTimer=setTimeout(runEstimate,250);
  }
  async function runEstimate(){
    if(!pendingEstimate||requestBusy||confirming||activeStates.includes(mapJob?.state)||mapJob?.restricted)return;
    pendingEstimate=false;
    const ids=[...selected.keys()],revision=reviewGeneration;
    const build=form.elements.build,zoom=form.elements.zoom;
    if(!build.reportValidity()||!zoom.reportValidity()){estimateError="Review your advanced map options.";renderGuided();return;}
    requestBusy=true;renderGuided();
    try{
      const response=await api("/api/admin/maps/pack-estimate",{regions:ids,build:build.value||null,zoom:Number(zoom.value)});
      if(typeof response.pack_token!=="string"||! /^[a-f0-9]{32}$/.test(response.pack_token))throw Error("Could not identify the new estimate.");
      lastGuidedToken=response.pack_token;
      if(revision===reviewGeneration)guidedToken=response.pack_token;
      await refreshMaps();
    }catch(e){if(revision===reviewGeneration)estimateError=e.message||"Could not check download size. Try again.";}
    finally{
      requestBusy=false;renderGuided();
      if(pendingEstimate)runEstimate();
    }
  }
  window.addEventListener("aftergrid-map-coverage",event=>{
    const previous=mapJob;
    mapJob=event.detail;
    // Never confirm a replaced estimate, even when another browser selected the same region.
    if(guidedToken&&!requestBusy&&mapJob.pack_token!==guidedToken&&!activeStates.includes(mapJob.state)){
      guidedToken=null;estimateError="The estimate changed. Check this selection again.";
    }
    renderGuided();
    if(pendingEstimate&&!requestBusy&&!activeStates.includes(mapJob.state)&&(previous?.state!==mapJob.state||!previous))runEstimate();
  });
  confirmButton.addEventListener("click",async()=>{
    const token=guidedToken;
    if(confirmButton.disabled||!token||mapJob?.pack_token!==token)return;
    confirming=true;renderGuided();
    try{await api("/api/admin/maps/pack-download",{token});await refreshMaps();}
    catch(e){estimateError=e.message;await refreshMaps().catch(()=>{});error(e.message);}
    finally{confirming=false;renderGuided();if(pendingEstimate)runEstimate();}
  });
  for(const field of [form.elements.build,form.elements.zoom])field.addEventListener("change",()=>{if(mapsSelected()){reviewGeneration++;scheduleEstimate();}});
  form.addEventListener("submit",()=>{if(selected.size){selected.clear();renderSelected();}});
  function renderSelected(message){
    reviewGeneration++;
    selectedRoot.replaceChildren();
    for(const row of selected.values()){
      const line=document.createElement("div");line.className="ag-geography-result";
      const button=node("button","Remove "+row.name);button.type="button";
      button.addEventListener("click",()=>{selected.delete(row.id);renderSelected();});
      line.append(node("span",row.name+" — "+row.hierarchy.join(" / ")),button);selectedRoot.append(line);
    }
    selectionMessage=message||selected.size+" areas selected.";
    selectionNote.textContent=selectionMessage;
    scheduleEstimate();scheduleNavigation();
  }
  function addRegion(row){
    if(!selected.has(row.id)&&selected.size>=12){selectionNote.textContent="Choose up to 12 map areas per download.";return;}
    selected.set(row.id,row);document.getElementById("geography-selection").open=true;renderSelected();
  }
  async function loadPresets(){
    const token=++presetGeneration;
    try{
      const data=await api("/api/admin/geography/presets");
      if(token!==presetGeneration)return;
      groupRows=data.presets;
      const previous=group.value;
      group.replaceChildren(new Option("Choose a preset",""));
      for(const item of groupRows)group.add(new Option(item.name,item.id));
      group.value=previous;
    }catch(e){if(token===presetGeneration)selectionNote.textContent="Saved presets unavailable.";}
  }
  document.getElementById("geography-browse-groups").addEventListener("toggle",event=>{if(event.currentTarget.open)loadPresets();});
  function applyPreset(item){
    if(!item)return;
    document.getElementById("geography-selection").open=true;
    selected.clear();for(const row of item.members)selected.set(row.id,row);
    const missing=[...item.missing,...item.ambiguous];
    renderSelected(missing.length?"Some regions unavailable: "+missing.join(", ")+". Only the listed areas will be included.":item.name+" selected.");
  }
  document.getElementById("geography-use-preset").addEventListener("click",()=>applyPreset(groupRows.find(row=>row.id===group.value)));
  document.getElementById("geography-clear").addEventListener("click",()=>{selected.clear();renderSelected();});
  estimateButton.addEventListener("click",()=>{if(!estimateButton.disabled)scheduleEstimate();});
  renderSelected();
  const packPanel=document.getElementById("geography-packs"),packList=document.getElementById("geography-packs-list"),packStatus=document.getElementById("geography-packs-status");
  function clearPacks(){
    packGeneration++;packPanel.hidden=true;packList.replaceChildren();
  }
  function packLine(label,description,action,handler){
    const line=document.createElement("div");line.className="ag-geography-result";
    const info=document.createElement("div");info.append(node("strong",label),node("p",description));
    const button=node("button",action);button.type="button";button.addEventListener("click",handler);
    line.append(info,button);packList.append(line);
  }
  async function showPacks(row){
    const token=++packGeneration;
    packPanel.hidden=false;packList.replaceChildren();
    document.getElementById("geography-packs-heading").textContent="Download options for "+row.name;
    packStatus.textContent="Checking saved packs…";
    try{
      const options=await api("/api/admin/geography/packs?id="+encodeURIComponent(row.id));
      if(token!==packGeneration)return;
      if(options.individual)packLine(row.name,"Download this area only.","Select "+row.name,()=>addRegion(options.individual));
      for(const item of options.presets){
        const unavailable=item.missing.length+item.ambiguous.length;
        packLine(item.name+" Pack",item.members.length+" available regions"+(unavailable?" · "+unavailable+" unresolved":"")+" · Includes "+row.name+". "+item.members.map(m=>m.name).join(", "),"Select "+item.name+" Pack",()=>applyPreset(item));
      }
      for(const parent of options.broader_regions){
        packLine(parent.name,"Larger area; review coverage before downloading.","Explore "+parent.name,()=>choose(parent));
      }
      packStatus.textContent=packList.children.length?"Choose the area or pack you want.":"No matching downloadable region or preset in the saved catalog.";
    }catch(e){if(token===packGeneration)packStatus.textContent="Pack lookup unavailable. Individual region selection remains available.";}
  }
  async function choose(row){
    showPacks(row);
    const token=++selectionGeneration;
    requested=null;box=null;preset.value="";fields.forEach(field=>form.elements[field].value="");draw();
    try{
      const value=await api("/api/admin/geography/boundary?id="+encodeURIComponent(row.id));
      if(token!==selectionGeneration)return;
      requested=value;view.value="world";preset.value="";
      const [w,s,e,n]=value.bbox;
      const supported=w<e&&s<n&&s>=-85&&n<=85&&e-w<=25&&n-s<=25&&(e-w)*(n-s)<=200;
      if(supported){setBox(value.bbox);note.textContent=row.name+" selected. Choose a download option below.";}
      else{box=null;fields.forEach(field=>form.elements[field].value="");draw();note.textContent=row.name+" is too large for one map extract. Select a smaller area or drag a custom box.";}
    }catch(e){if(token===selectionGeneration)note.textContent=row.name+": no saved boundary. Refresh regions while online or select a custom area.";}
  }
  async function load(){
    const token=++generation;
    clearPacks();
    loading=true;prev.disabled=true;next.disabled=true;
    try{
      const viewport=searchForm.elements.viewport.checked?view.value:"";
      const value=await api("/api/admin/geography?q="+encodeURIComponent(q)+"&offset="+offset+"&limit=20&viewport="+encodeURIComponent(viewport));
      if(token!==generation)return;
      result.replaceChildren();
      note.textContent=value.total+" matching areas";
      if(viewport&&value.unknown_bounds)note.textContent+=" · "+value.unknown_bounds+" regions lack saved boundaries; turn off map-view filtering to find them.";
      refresh.disabled=!value.refresh_allowed;
      for(const group of value.matching_presets||[]){
        const line=document.createElement("div");line.className="ag-geography-result";
        const button=node("button","Select "+group.name+" Pack");button.type="button";
        button.addEventListener("click",()=>applyPreset(group));
        line.append(button,node("small",group.members.length+" available regions"+(group.complete?"":" · Some members unavailable")));
        result.append(line);
      }
      for(const row of value.regions){
        const line=document.createElement("div");line.className="ag-geography-result";
        const button=node("button",row.name);button.type="button";button.addEventListener("click",()=>choose(row));
        line.append(button,node("small",row.hierarchy.join(" / ")+(row.path?"":" · Browse area")));if(row.path){const add=node("button","Add");add.type="button";add.setAttribute("aria-label","Add "+row.name+" to selection");add.addEventListener("click",()=>addRegion(row));line.append(add);}
        const names=row.pack_names||[];
        if(names.length)line.append(node("small","Included in: "+names.map(n=>n+" Pack").join(", ")));
        result.append(line);
      }
      if(!value.regions.length&&!(value.matching_presets||[]).length)result.append(node("p","No matching regions."));
      prev.disabled=offset===0;next.disabled=offset+20>=value.total;
    }catch(e){if(token===generation)note.textContent="Region search unavailable.";}
    finally{if(token===generation)loading=false;}
  }
  searchForm.addEventListener("submit",event=>{event.preventDefault();q=searchForm.elements.q.value;offset=0;load();});
  document.getElementById("geography-browse").addEventListener("click",()=>{searchForm.elements.q.value="";q="";offset=0;load();});
  searchForm.elements.viewport.addEventListener("change",()=>{offset=0;load();});
  view.addEventListener("change",()=>{if(searchForm.elements.viewport.checked){offset=0;load();}});
  prev.addEventListener("click",()=>{if(!loading){offset=Math.max(0,offset-20);load();}});
  next.addEventListener("click",()=>{if(!loading){offset+=20;load();}});
  refresh.addEventListener("click",async()=>{
    if(loading||refresh.disabled)return;
    refresh.disabled=true;loading=true;note.textContent="Refreshing official regions…";
    try{
      await api("/api/admin/geography/refresh",{});
      let partial=false;
      try{await api("/api/admin/geography/boundaries/refresh",{});}
      catch(e){partial=true;}
      await load();
      if(document.getElementById("geography-selection").open)await loadPresets();
      if(partial)note.textContent+=" · Boundaries could not be refreshed.";
    }catch(e){note.textContent="Refresh failed. Saved regions retained.";refresh.disabled=false;}
    finally{loading=false;}
  });
  // Local search is explicit; no WAN contact merely by opening Maps.
  draw();
  fetch("/map-assets/land.geojson").then(r=>{if(!r.ok)throw Error();return r.json();}).then(data=>{if(!Array.isArray(data.features))throw Error();land=data.features;draw();}).catch(()=>{document.getElementById("region-help").textContent="Local overview unavailable. Use numeric fields or presets; selection still works on the coordinate grid.";});
})();
