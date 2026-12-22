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
    document.getElementById("region-routing").textContent=(source?.prebuilt?"Prebuilt routes: "+source.name+" · © OpenStreetMap contributors · ODbL 1.0. ":source?"Selected graph built from verified source: "+source.name+". ":r.verified_dataset?"Verified routing dataset: "+r.verified_dataset.name+". ":"No current region-specific routing verification. ")+(r.graph_ready?source?"Graph prepared; route availability still requires a running service.":"Selected graph prepared; source match not established.":"Selected graph not prepared.");
  });
  const searchForm=document.getElementById("geography-search");
  const downloadTab=document.getElementById("offline-download-tab"),libraryTab=document.getElementById("offline-library-tab");
  const library=document.getElementById("offline-library"),downloadPanel=document.getElementById("offline-download-panel");
  const discovery=document.getElementById("geography-discovery"),reviewPanel=document.getElementById("geography-review-panel");
  const reviewTitle=document.getElementById("geography-review-title"),reviewButton=document.getElementById("geography-review"),changeButton=document.getElementById("geography-change");
  const areaSelection=document.getElementById("geography-selection"),areaDetails=document.getElementById("geography-area-details"),areaName=document.getElementById("geography-area-name");
  const jobPanel=document.getElementById("offline-map-job"),advanced=document.getElementById("offline-map-advanced");
  let reviewing=false;
  function setReview(open, focus=false){
    reviewing=open;
    discovery.hidden=open;
    reviewPanel.hidden=!open;
    jobPanel.hidden=!open&&selected.size>0&&!activeRequest();
    areaDetails.hidden=!open||!selected.size;
    if(open&&focus){
      advanced.open=false;
      areaDetails.open=false;
      reviewTitle.focus({preventScroll:true});
      reviewTitle.scrollIntoView({block:"start"});
    }else if(focus)searchForm.elements.q.focus();
  }
  function findMaps(){mapTab("download");setReview(false,true);}
  function mapTab(mode){
    const downloading=mode==="download";
    downloadTab.setAttribute("aria-pressed",String(downloading));
    libraryTab.setAttribute("aria-pressed",String(!downloading));
    downloadPanel.hidden=!downloading;library.hidden=downloading;
  }
  downloadTab.addEventListener("click",()=>mapTab("download"));
  libraryTab.addEventListener("click",()=>mapTab("library"));
  document.getElementById("offline-find-maps").addEventListener("click",findMaps);
  document.getElementById("marketplace-geography").addEventListener("click",()=>{
    selectResource("maps");findMaps();
  });
  reviewButton.addEventListener("click",()=>setReview(true,true));
  changeButton.addEventListener("click",()=>setReview(false,true));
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
      const link=node("a","Open map");link.href="/maps?archive="+encodeURIComponent(item.name);card.append(link);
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
  const group=document.getElementById("geography-group"),selectPack=document.getElementById("geography-use-preset");
  const selectedRoot=document.getElementById("geography-selected"),selectionNote=document.getElementById("geography-selection-status");
  const selected=new Map();
  let groupRows=[],reviewGeneration=0,presetGeneration=0,packGeneration=0,selectedPack="";
  const kind=document.getElementById("geography-download-type"),estimateButton=document.getElementById("geography-estimate-maps");
  const navigationPanel=document.getElementById("offline-navigation-review"),navigationStatus=document.getElementById("offline-navigation-status"),combinedReview=document.getElementById("offline-combined-review");
  const confirmButton=document.getElementById("offline-map-confirm"),legacyPack=document.getElementById("map-pack-download"),legacySingle=document.getElementById("map-download");
  const activeStates=["estimating","downloading","verifying"],requestStages=["maps","routes","prepare","activate"];
  let mapJob=null,navJob=null,requestBusy=false,navBusy=false,pendingEstimate=false,navPending=false,estimateTimer=null,guidedToken=null,navToken=null,lastGuidedToken=null,estimateError="",navError="",confirming=false;
  function mapsSelected(){return selected.size>0&&kind.value!=="routes";}
  function mapStateLabel(row){return row.local_map_state==="verified"?"Map downloaded":row.local_map_state&&row.local_map_state!=="missing"?"Local map needs verification":"";}
  function navigationSelected(){return selected.size>0&&kind.value!=="maps";}
  function validScope(){return selected.size<=12&&(!navigationSelected()||selected.size<=4);}
  function activeRequest(){return requestStages.includes(mapJob?.offline_request?.stage);}
  function mapCurrent(){return !!guidedToken&&mapJob?.pack_token===guidedToken;}
  function routeCurrent(){return !!navToken&&(navJob?.estimate_token===navToken||navJob?.pack_token===navToken);}
  function mapEstimate(){return mapCurrent()&&mapJob?.state==="pack-estimated"?mapJob.pack_storage_estimate:null;}
  function routeEstimate(){return routeCurrent()&&["estimated","pack-estimated"].includes(navJob?.state)?navJob.pack_storage_estimate||navJob.storage_estimate:null;}
  function renderGuided(){
    const chosen=selected.size>0,r=mapJob,job=r?.offline_request,active=activeRequest();
    if(chosen||active||lastGuidedToken&&r?.pack_token===lastGuidedToken)legacyPack.hidden=true;
    if(chosen||active)legacySingle.hidden=true;
    confirmButton.hidden=true;confirmButton.disabled=true;
    estimateButton.hidden=true;
    kind.disabled=active||confirming;
    changeButton.disabled=active||confirming;
    changeButton.textContent=chosen?"Change areas":"Find more areas";
    areaDetails.inert=active||confirming;
    jobPanel.hidden=!reviewing&&chosen&&!active;
    navigationPanel.hidden=!navigationSelected();navigationStatus.replaceChildren();combinedReview.replaceChildren();
    const summary=document.getElementById("offline-map-summary");
    if(active||job?.stage==="complete"||job?.stage==="failed"){
      const messages={maps:"Downloading maps",routes:"Downloading routes",prepare:"Preparing offline directions",activate:"Starting offline directions",complete:"Download complete",failed:"Download interrupted or failed"};
      if(active||!chosen||(!guidedToken&&!navToken&&!pendingEstimate&&!navPending)){
        summary.replaceChildren(node("strong",messages[job.stage]),node("p",job.detail||""));
        if(job.stage==="maps"&&Array.isArray(r.completed)&&Array.isArray(r.pack_items))summary.append(node("p",r.completed.length+" of "+r.pack_items.length+" areas verified"));
        if(job.stage==="routes"&&navJob?.size_bytes&&navJob?.state==="downloading"){const p=document.createElement("progress");p.max=navJob.size_bytes;p.value=navJob.bytes||0;summary.append(p);}
        if(active)return;
      }
    }
    if(!chosen)return;
    summary.replaceChildren();
    if(!validScope()){summary.append(node("p","Choose a smaller area or fewer regions."));return;}
    const m=mapEstimate(),n=routeEstimate();
    const failure=estimateError||navError||(mapsSelected()&&mapCurrent()&&r.state==="failed"?r.detail:"")||(navigationSelected()&&routeCurrent()&&navJob.state==="failed"?navJob.detail:"");
    if(failure){summary.append(node("p",failure));estimateButton.hidden=false;estimateButton.disabled=requestBusy||navBusy||confirming;return;}
    if(r?.restricted||navigationSelected()&&navJob?.restricted){summary.append(node("p","Downloads are unavailable in the current maintenance mode."));return;}
    if(mapsSelected()&&!m||navigationSelected()&&!n){summary.append(node("p","Checking estimated storage…"));return;}
    const transfer=(m?.archive_bytes||0)+(n?.transfer_bytes??n?.archive_bytes??0);
    const required=Math.max(m?.required_free_bytes||0,(m?.archive_bytes||0)+(n?.graph_min_free_now_bytes||0));
    const free=Math.min(m?r.free_bytes:Infinity,n?navJob.free_bytes:Infinity);
    const fits=(!m||m.fits)&&(!n||(navJob.state==="pack-estimated"?n.pilot_fits:n.fits)&&n.graph_min_fits)&&Number.isFinite(free)&&free>=required;
    summary.append(node("strong","Estimated storage"),node("p","Download size: "+bytes(transfer)),node("p","Minimum free space: "+bytes(required)+" · Available: "+bytes(free)));
    const retained=m?r.pack_items?.filter(item=>item.already_present)||[]:[];
    if(retained.length)summary.append(node("p","Already downloaded; will be reused: "+retained.map(item=>item.name).join(", ")));
    if(m&&!n&&retained.length===r.pack_items?.length){summary.append(node("p","Your selected maps are already available."));return;}
    if(n?.prebuilt){
      summary.append(node("p","Prebuilt routes · Dec 20, 2026 · "+bytes(n.installed_bytes)+" installed. No local build needed."));
      summary.append(node("p","© OpenStreetMap contributors · ODbL 1.0 · Geofabrik"));
    }
    if(n)navigationStatus.append(node("p","Preparing routes may briefly restart offline directions."));
    if(m?.overlapping_bounds?.length)summary.append(node("p","Some map areas overlap; the estimate includes all selected downloads."));
    if(!fits)summary.append(node("p","Choose a smaller area or free more storage. Route preparation may need additional space."));
    confirmButton.hidden=false;confirmButton.disabled=!fits||requestBusy||navBusy||confirming;
    confirmButton.textContent="Download "+(kind.value==="both"?"maps and routes":kind.value);
  }
  function scheduleEstimate(){
    clearTimeout(estimateTimer);
    guidedToken=null;navToken=null;estimateError="";navError="";
    pendingEstimate=mapsSelected()&&validScope();navPending=navigationSelected()&&validScope();
    renderGuided();
    if(pendingEstimate||navPending)estimateTimer=setTimeout(()=>{runEstimate();runNavigationEstimate();},250);
  }
  async function runEstimate(){
    if(!pendingEstimate||requestBusy||confirming||activeRequest()||activeStates.includes(mapJob?.state)||mapJob?.restricted)return;
    pendingEstimate=false;
    const ids=[...selected.keys()],revision=reviewGeneration;
    const build=form.elements.build,zoom=form.elements.zoom;
    if(!build.checkValidity()||!zoom.checkValidity()){
      estimateError="Review the build date and zoom under Advanced map options.";
      renderGuided();
      return;
    }
    requestBusy=true;renderGuided();
    try{
      const response=await api("/api/admin/maps/pack-estimate",{regions:ids,build:build.value||null,zoom:Number(zoom.value)});
      if(!/^[a-f0-9]{32}$/.test(response.pack_token||""))throw Error("Could not identify the new estimate.");
      lastGuidedToken=response.pack_token;
      if(revision===reviewGeneration)guidedToken=response.pack_token;
      await refreshMaps();
    }catch(e){if(revision===reviewGeneration)estimateError=e.message;}
    finally{requestBusy=false;renderGuided();if(pendingEstimate)runEstimate();}
  }
  async function runNavigationEstimate(){
    if(!navPending||navBusy||confirming||activeRequest()||activeStates.includes(navJob?.state)||navJob?.restricted)return;
    navPending=false;navBusy=true;
    const revision=reviewGeneration,ids=[...selected.keys()];renderGuided();
    try{
      const reply=await api(ids.length===1?"/api/admin/geography/routing-estimate":"/api/admin/geography/routing-pack-estimate",ids.length===1?{id:ids[0]}:{regions:ids});
      if(!/^[a-f0-9]{32}$/.test(reply.estimate_token||""))throw Error("Could not identify the navigation estimate.");
      if(revision===reviewGeneration)navToken=reply.estimate_token;
      await refreshRoutingData();
    }catch(e){if(revision===reviewGeneration)navError=e.message;}
    finally{navBusy=false;renderGuided();if(navPending)runNavigationEstimate();}
  }
  window.addEventListener("aftergrid-map-coverage",event=>{
    mapJob=event.detail;
    if(guidedToken&&!requestBusy&&!confirming&&!mapCurrent()&&!activeStates.includes(mapJob.state)){guidedToken=null;estimateError="Map estimate changed. Check the selected area again.";}
    renderGuided();if(pendingEstimate)runEstimate();if(navPending)runNavigationEstimate();
  });
  window.addEventListener("aftergrid-routing-coverage",event=>{
    navJob=event.detail;
    if(navToken&&!navBusy&&!confirming&&!routeCurrent()&&!activeStates.includes(navJob.state)){navToken=null;navError="Route estimate changed. Check the selected area again.";}
    renderGuided();if(navPending)runNavigationEstimate();
  });
  window.addEventListener("aftergrid-choose-routing-region",()=>{
    mapTab("download");
    if(activeRequest()||confirming)return;
    kind.value="routes";
    kind.dispatchEvent(new Event("change"));
    setReview(false,true);
    searchForm.scrollIntoView({block:"center"});
  });
  kind.addEventListener("change",()=>{reviewGeneration++;scheduleEstimate();});
  confirmButton.addEventListener("click",async()=>{
    if(confirmButton.disabled)return;
    const mt=mapsSelected()?guidedToken:null,rt=navigationSelected()?navToken:null;
    if(!mt&&!rt)return;
    confirming=true;renderGuided();
    try{
      await api("/api/admin/maps/offline-download",{map_token:mt,route_token:rt});
      selected.clear();selectedPack="";renderSelected();reviewTitle.focus();await refreshMaps();await refreshRoutingData();
    }catch(e){estimateError=e.message;await refreshMaps().catch(()=>{});}
    finally{confirming=false;renderGuided();}
  });
  for(const field of [form.elements.build,form.elements.zoom])field.addEventListener("change",()=>{if(mapsSelected()){reviewGeneration++;scheduleEstimate();}});
  form.addEventListener("submit",()=>{
    if(selected.size){selected.clear();selectedPack="";renderSelected();setReview(false);}
  });
  function renderSelected(message){
    reviewGeneration++;
    selectedRoot.replaceChildren();
    for(const row of selected.values()){
      const line=document.createElement("div");line.className="ag-geography-result";
      const button=node("button","Remove "+row.name);button.type="button";
      button.addEventListener("click",()=>{
        selected.delete(row.id);
        selectedPack="";
        renderSelected();
        if(!selected.size)setReview(false,true);
        else areaDetails.querySelector("summary").focus();
      });
      line.append(node("span",row.name+" — "+row.hierarchy.join(" / ")+(mapStateLabel(row)?" · "+mapStateLabel(row):"")),button);selectedRoot.append(line);
    }
    const count=selected.size;
    const countLabel=count+" "+(count===1?"area":"areas");
    areaSelection.hidden=!count;
    areaDetails.hidden=!reviewing||!count;
    areaName.textContent=selectedPack?selectedPack+" · "+countLabel:count===1?selected.values().next().value.name:countLabel+" selected";
    selectionNote.textContent=message||"";
    reviewButton.textContent="Review selected "+countLabel;
    reviewButton.hidden=!count;
    discovery.toggleAttribute("data-has-selection",count>0);
    if(!count&&!activeRequest())document.getElementById("offline-map-summary").replaceChildren();
    scheduleEstimate();
  }
  function addRegion(row, keepSelection=false){
    if(activeRequest()||confirming){note.textContent="An offline download is running.";return;}
    if(keepSelection&&!selected.has(row.id)&&selected.size>=12){note.textContent="Choose up to 12 map areas per download.";return;}
    if(!keepSelection)selected.clear();
    selectedPack="";
    selected.set(row.id,row);
    setReview(true,true);
    renderSelected();
  }
  async function loadPresets(){
    const token=++presetGeneration;
    try{
      const data=await api("/api/admin/geography/presets");
      if(token!==presetGeneration)return;
      groupRows=data.presets;
      const previous=group.value;
      group.replaceChildren(new Option("Choose a preset",""));
      for(const item of groupRows){
        const available=item.members.length>0;
        const option=new Option(item.name+(available?"":" (unavailable)"),item.id);
        option.disabled=!available;
        group.add(option);
      }
      group.value=groupRows.some(item=>item.id===previous&&item.members.length)?previous:"";
      selectPack.disabled=!group.value;
    }catch(e){if(token===presetGeneration)note.textContent="Saved presets unavailable.";}
  }
  document.getElementById("geography-browse-groups").addEventListener("toggle",event=>{if(event.currentTarget.open)loadPresets();});
  function applyPreset(item){
    if(!item||activeRequest()||confirming)return;
    if(!item.members.length){note.textContent="No areas from this pack are available.";return;}
    selected.clear();for(const row of item.members)selected.set(row.id,row);
    selectedPack=item.name+" Pack";
    const missing=[...item.missing,...item.ambiguous];
    setReview(true,true);
    renderSelected(missing.length?"Some regions unavailable: "+missing.join(", ")+".":undefined);
  }
  group.addEventListener("change",()=>{selectPack.disabled=!group.value;});
  selectPack.addEventListener("click",()=>applyPreset(groupRows.find(row=>row.id===group.value)));
  document.getElementById("geography-clear").addEventListener("click",()=>{
    selected.clear();selectedPack="";renderSelected();setReview(false,true);
  });
  estimateButton.addEventListener("click",()=>{if(!estimateButton.disabled){reviewGeneration++;scheduleEstimate();}});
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
    const heading=document.getElementById("geography-packs-heading");
    heading.textContent="Areas and packs for "+row.name;
    heading.focus();
    packStatus.textContent="Checking saved packs…";
    try{
      const options=await api("/api/admin/geography/packs?id="+encodeURIComponent(row.id));
      if(token!==packGeneration)return;
      if(options.individual&&!row.path)packLine(row.name,mapStateLabel(options.individual)||"Download this area only.","Select "+row.name,()=>addRegion(options.individual));
      for(const item of options.presets){
        const unavailable=item.missing.length+item.ambiguous.length;
        packLine(item.name+" Pack",item.members.length+" available regions"+(unavailable?" · "+unavailable+" unresolved":"")+" · Includes "+row.name,"Select "+item.name+" Pack",()=>applyPreset(item));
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
      if(supported){setBox(value.bbox);}
      else{box=null;fields.forEach(field=>form.elements[field].value="");draw();note.textContent=row.name+" is too large for one map extract. Select a smaller area or drag a custom box.";}
    }catch(e){if(token===selectionGeneration)note.textContent=row.name+": no saved boundary. Refresh regions while online or select a custom area.";}
  }
  async function load(){
    const token=++generation;
    clearPacks();
    loading=true;prev.disabled=true;next.disabled=true;
    try{
      const viewport=searchForm.elements.viewport.checked?view.value:"";
      const url="/api/admin/geography?q="+encodeURIComponent(q)+"&offset="+offset+"&limit=20&viewport="+encodeURIComponent(viewport);
      let value=await api(url);
      if(token!==generation)return;
      // Opening the page stays offline; an explicit search can initialize an empty catalog.
      let limited=false;
      if(value.source==="built-in"&&value.refresh_allowed&&offset===0){
        note.textContent="Looking up available regions…";
        try{await api("/api/admin/geography/refresh",{});if(token!==generation)return;value=await api(url);}
        catch{limited=true;}
        if(token!==generation)return;
      }
      result.replaceChildren();
      note.textContent=value.total+" matching areas"+(limited?" · Using limited saved regions; try again when online.":"");
      if(viewport&&value.unknown_bounds)note.textContent+=" · "+value.unknown_bounds+" regions lack saved boundaries; turn off map-view filtering to find them.";
      refresh.disabled=!value.refresh_allowed;
      for(const group of value.matching_presets||[]){
        const line=document.createElement("div");line.className="ag-geography-result";
        if(group.members.length){
          const button=node("button","Select "+group.name+" Pack");button.type="button";
          button.addEventListener("click",()=>applyPreset(group));
          line.append(button,node("small",group.members.length+" available regions"+(group.complete?"":" · Some members unavailable")));
        }else{
          line.append(node("strong",group.name+" Pack"),node("small","No areas available in the saved catalog"));
        }
        result.append(line);
      }
      for(const row of value.regions){
        const line=document.createElement("div");line.className="ag-geography-result";
        const button=node("button",row.name);button.type="button";
        button.addEventListener("click",()=>row.path?addRegion(row):choose(row));
        line.append(button,node("small",row.hierarchy.join(" / ")+(row.path?"":" · Browse area")));
        if(mapStateLabel(row))line.append(node("small",mapStateLabel(row)));
        if(row.path){
          const add=node("button","Add");add.type="button";add.className="ag-geography-add ag-action-secondary";
          add.setAttribute("aria-label","Add "+row.name+" to selection");
          add.addEventListener("click",()=>addRegion(row,true));
          line.append(add);
          const names=row.pack_names||[];
          if(names.length)line.append(node("small","Included in: "+names.map(n=>n+" Pack").join(", ")));
          const packs=node("button",names.length?"View packs":"More areas");packs.type="button";packs.className="ag-action-secondary";
          packs.setAttribute("aria-label",(names.length?"View packs for ":"More areas near ")+row.name);
          packs.addEventListener("click",()=>choose(row));
          line.append(packs);
        }
        result.append(line);
      }
      if(!value.regions.length&&!(value.matching_presets||[]).length)result.append(node("p","No matching regions."));
      prev.disabled=offset===0;next.disabled=offset+20>=value.total;
      document.getElementById("geography-pages").hidden=prev.disabled&&next.disabled;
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
      if(document.getElementById("geography-browse-groups").open)await loadPresets();
      if(partial)note.textContent+=" · Boundaries could not be refreshed.";
    }catch(e){note.textContent="Refresh failed. Saved regions retained.";refresh.disabled=false;}
    finally{loading=false;}
  });
  // Local search is explicit; no WAN contact merely by opening Maps.
  draw();
  async function loadLand(){
    try{
      const response=await fetch("/map-assets/land.geojson");
      if(!response.ok)throw Error();
      const data=await response.json();
      if(!Array.isArray(data.features))throw Error();
      land=data.features;
      draw();
    }catch{
      document.getElementById("region-help").textContent="Local overview unavailable. Use numeric fields or presets; selection still works on the coordinate grid.";
    }
  }
  if(typeof IntersectionObserver==="undefined"){
    loadLand();
  }else{
    const observer=new IntersectionObserver(entries=>{
      if(!entries.some(entry=>entry.isIntersecting))return;
      observer.disconnect();
      loadLand();
    });
    observer.observe(canvas);
  }
})();
