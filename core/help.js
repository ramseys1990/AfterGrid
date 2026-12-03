"use strict";
const input=document.getElementById("help-search"),guides=[...document.querySelectorAll("[data-ag-guide]")],topics=[...document.querySelectorAll("#help-topics a")];
function filterHelp(){
  const words=input.value.trim().toLowerCase().split(/\s+/).filter(Boolean);
  let count=0;
  for(const guide of guides){
    const text=guide.textContent.toLowerCase(),show=words.every(word=>text.includes(word));
    guide.hidden=!show;
    if(show)count++;
    const topic=topics.find(link=>link.hash==="#"+guide.id);
    if(topic)topic.hidden=!show;
  }
  document.getElementById("help-count").textContent=count+" guide"+(count===1?"":"s");
  document.getElementById("help-empty").hidden=count!==0;
}
input.addEventListener("input",filterHelp);
function revealLinkedGuide(){
  const guide=guides.find(item=>"#"+item.id===location.hash);
  if(guide&&guide.hidden){input.value="";filterHelp();guide.scrollIntoView();}
}
window.addEventListener("hashchange",revealLinkedGuide);
document.getElementById("help-search-controls").hidden=false;
filterHelp();
fetch("/api/status").then(response=>{if(!response.ok)throw Error("Status unavailable");return response.json();}).then(status=>{
  if(typeof status.version==="string")document.getElementById("help-version").textContent="Bundled with AfterGrid "+status.version;
}).catch(()=>{document.getElementById("help-version").textContent="Installed version unavailable; guides remain readable.";});
