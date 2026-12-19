"use strict";
const field=id=>document.getElementById(id);
const moduleId=location.pathname.split("/").pop();
const homebox=moduleId==="homebox";
const media=moduleId==="media";
const kolibri=moduleId==="kolibri";
const notes=moduleId==="notes";
const creates=homebox||media||kolibri||notes;
const appName={homebox:"Homebox",media:"Jellyfin",kolibri:"Kolibri",notes:"DokuWiki",grocy:"Grocy"}[moduleId];
field("title").textContent=appName+" account setup";
field("back-to-app").href="/#app-"+moduleId;
field("back-to-app").textContent="Back to "+appName;
const setupGuidance={
  homebox:"Use one shared account. Your email is the username. No mail is sent. Share on LAN closes registration.",
  media:"Remote access is off by default. If setup stopped after account creation, choose Finish interrupted setup with the same login. After sharing, configure /media and offline providers in Jellyfin.",
  grocy:"Replace the default admin/admin login before sharing.",
  kolibri:"Setup creates a facility and an administrator. Guests can read imported lessons. Learners need passwords. Self-registration, automatic downloads and learner-requested downloads are off. Share both ports before importing channels. If setup stops, verify the same account.",
  notes:"The wiki starts private. Registration, usage reports and online update checks are off. After sharing, add users and check page permissions in DokuWiki."
}[moduleId];
const option=document.createElement("option");option.value=creates?"create":"secure-default";option.textContent=creates?"Create account":"Replace default password";field("mode").prepend(option);field("mode").value=option.value;
if(media){const finish=document.createElement("option");finish.value="finish-setup";finish.textContent="Finish interrupted setup";field("mode").append(finish);}

field("username-label").textContent=homebox?"Email":"Username";
if(!homebox){field("username").value="admin";field("username").readOnly=!media&&!kolibri&&!notes;}
function modeChanged(){
  const verify=field("mode").value==="verify";
  const existing=verify||field("mode").value==="finish-setup";
  field("guidance").textContent=verify
    ?"Use your "+appName+" login. Verification won’t change your password."
    :existing?"Use the same administrator login you created before setup stopped.":setupGuidance;
  field("name-label").hidden=!homebox||verify;field("name").required=homebox&&!verify;
  field("confirm-label").hidden=existing;field("password-confirm").required=!existing;
  field("password").minLength=existing?1:12;field("password").autocomplete=existing?"current-password":"new-password";
  field("password-label").textContent=existing?"Password":"New password (12 characters minimum)";
  field("submit").textContent=verify?"Verify account":existing?"Finish interrupted setup":creates?"Create account":"Replace default password";
  field("password").value="";field("password-confirm").value="";field("result").textContent="";
}
field("mode").addEventListener("change",modeChanged);modeChanged();
field("native-form").addEventListener("submit",async event=>{
  event.preventDefault();if(field("submit").disabled)return;const mode=field("mode").value;
  if(!["verify","finish-setup"].includes(mode)&&field("password").value!==field("password-confirm").value){field("result").textContent="The new passwords must match.";return;}
  const payload={mode,username:field("username").value,password:field("password").value,confirmed:field("confirmed").checked};
  if(homebox&&mode==="create")payload.name=field("name").value;
  field("submit").disabled=true;field("result").textContent="Contacting "+appName+"…";
  try{
    const response=await fetch("/api/admin/modules/"+moduleId+"/native-setup",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(payload)});
    const result=await response.json();if(!response.ok)throw Error(typeof result.detail==="string"?result.detail:"Account setup unavailable");
    field("mode").value="verify";modeChanged();field("result").textContent=result.message;
  }catch(e){field("result").textContent=e.message+(media?" If an account may have been created, use Finish interrupted setup with the same credentials. Do not create it again.":" If a change may have completed, verify the existing account before retrying setup.");}
  finally{payload.password="";field("password").value="";field("password-confirm").value="";field("submit").disabled=false;}
});
window.addEventListener("pagehide",()=>{field("password").value="";field("password-confirm").value="";});
