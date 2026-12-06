"use strict";
const $=id=>document.getElementById(id);
const token=location.hash.slice(1)||sessionStorage.getItem("rill-session")||"";
if(location.hash){sessionStorage.setItem("rill-session",token);history.replaceState(null,"",location.pathname)}
const navItems=[["chat","◌","AI Chat"],["think","◇","Deep Thinking"],["web","◎","Web Search"],["research","⌘","Deep Research"],["papers","▤","Academic Literature"],["documents","▧","PDF and Documents"],["voice","◍","Voice Assistant"],["wa","◉","WhatsApp Bot"],["kb","▦","Knowledge Base"],["stats","▥","System Performance"],["settings","⚙","Settings"],["about","ⓘ","About Rill AI"]];
const labels=Object.fromEntries(navItems.map(x=>[x[0],x[2]]));
const chatViews=["chat","think","web","papers","research","documents","voice"];
const S={view:"chat",chat:null,chats:[],msgs:[],docs:[],attached:[],prefs:{},job:null,live:null,record:null,uploading:false,collection:"Inbox",wa:null,noticeTimer:null,transcript:"",micId:"",ttsVoice:"",busy:false};
function note(text){$("alert").textContent=text||"";$("alert").hidden=!text;clearTimeout(S.noticeTimer);if(text)S.noticeTimer=setTimeout(()=>{$("alert").hidden=true},13000)}
function safely(fn){return (...args)=>Promise.resolve().then(()=>fn(...args)).catch(e=>note(e.message||String(e)))}
async function call(path,data={},raw=false){
  const r=await fetch(raw?path:"/api/"+path,{method:"POST",headers:{"Content-Type":raw?"application/octet-stream":"application/json","X-Rill-Token":token},body:raw?data:JSON.stringify(data)});
  const j=await r.json();if(!r.ok)throw Error(j.error||"The local operation failed.");return j;
}
function btn(title,fn,cls){const b=el("button",title,cls);b.type="button";b.onclick=safely(fn);return b}
function add(parent,...nodes){parent.append(...nodes.filter(Boolean));return parent}
function box(title,description){const g=el("section",null,"group");if(title)g.append(el("h3",title));if(description)g.append(el("p",description,"description"));return g}
function row(...items){return add(el("div",null,"actions"),...items)}
function field(label,type,value,opts){
  const l=el("label",null,"field"+(type==="checkbox"?" check":""));let i;
  if(opts){i=el("select");for(const o of opts){const v=Array.isArray(o)?o[0]:o,n=Array.isArray(o)?o[1]:o;i.add(new Option(n,v))}}
  else if(type==="textarea")i=el("textarea");else{i=el("input");i.type=type}
  if(type==="checkbox")i.checked=Boolean(value);else i.value=value??"";
  l.append(el("span",label),i);return {l,i};
}
async function askForm(title,defs){
  $("dialogTitle").textContent=title;$("fields").replaceChildren();const fs=defs.map(([label,type,v,opts])=>field(label,type,v,opts));
  fs.forEach(f=>$("fields").append(f.l));$("dialog").returnValue="";$("dialog").showModal();fs[0]?.i.focus();
  return new Promise(resolve=>{$("dialog").onclose=()=>resolve($("dialog").returnValue==="ok"?fs.map(f=>f.i.type==="checkbox"?f.i.checked:f.i.value):null)});
}
$("dismiss").onclick=()=>$("dialog").close("cancel");
function header(title,desc){const node=el("div");add(node,el("h1",title),desc&&el("p",desc,"description"));return node}
function theme(){document.body.classList.toggle("dark",S.prefs.theme==="dark"||(S.prefs.theme==="system"&&matchMedia("(prefers-color-scheme: dark)").matches));document.body.style.fontSize=S.prefs.font+"px";$("profile").textContent=S.prefs.profile||""}
matchMedia("(prefers-color-scheme: dark)").addEventListener("change",theme);
async function status(){const j=await call("status");$("ollama").textContent=j.ready?"Model ready":j.ollama?"Model missing":"Ollama offline";$("net").textContent=j.online?(navigator.onLine?"Online tools on":"Network offline"):"Online tools off";$("walamp").textContent="WhatsApp · "+j.wa}
function drawNav(){const nav=$("nav");nav.replaceChildren();for(const [v,icon,title] of navItems){const b=btn("",()=>go(v),v===S.view?"active":"");const glyph=el("span",icon);glyph.setAttribute("aria-hidden","true");b.setAttribute("aria-label",title);add(b,glyph,el("span",title));nav.append(b)}}
async function refreshChats(){const search=$("find").value;const chats=await call("chat/list",{search});if($("find").value!==search)return;S.chats=chats;const c=$("chats");c.replaceChildren();for(const m of chats){const b=btn((m.pin?"★ ":"")+m.title,()=>openChat(m.id),m.id===S.chat?"active":"");b.title=m.title;c.append(b)}}
async function openChat(id){if(S.busy)return note("Stop the current response before switching conversations.");S.chat=id;S.msgs=await call("chat/get",{id});S.attached=[];await go("chat");await refreshChats()}
async function fresh(){if(S.busy)return note("Stop the current response first.");S.chat=null;S.msgs=[];S.attached=[];S.live=null;$("prompt").value="";await go("chat");await refreshChats();$("prompt").focus()}
function evidence(){const area=$("evidence");area.replaceChildren();for(const id of S.attached){const d=S.docs.find(x=>x.id===id);if(d)area.append(btn(d.name+" ×",()=>{S.attached=S.attached.filter(x=>x!==id);evidence()},"chip"))}}
async function go(view){
  if(S.record&&view!=="voice"&&view!==S.view)return note("Finish the recording before switching.");
  S.view=view;$("section").textContent=labels[view];drawNav();$("composer").hidden=!chatViews.includes(view);
  if(chatViews.includes(view)){if(view!=="voice")$("mode").value=view;else $("mode").value="chat";await drawChat()}
  else if(view==="wa")await drawWA();
  else if(view==="kb")await drawKB();
  else if(view==="settings")drawSettings();
  else if(view==="stats")await drawStats();
  else drawAbout();
  evidence();
}
async function pickPrompt(value){$("prompt").value=value;$("prompt").focus()}
function welcome(){
  const item=el("div",null,"welcome");const logo=el("img");logo.src="/mark.png";logo.alt="";
  add(item,logo,el("h1",S.view==="chat"?"What would you like to explore?":labels[S.view]),el("p",{
    chat:"Ask a question, work through a problem or bring in a document.",think:"Work through a problem with your local reasoning model.",
    research:"Compare public sources and trace the evidence behind a research question.",web:"Search public sources and inspect the retrieved snippets.",
    papers:"Find scholarly records, available abstracts and DOIs.",documents:"Attach up to four files. Answers can cite specific pages and passages.",
    voice:"Record a question or transcribe an audio file on your computer."}[S.view],"description"));
  const cards=el("div",null,"cards");
  for(const [t,s,p] of [["Explain a concept","Work through an example","Explain stream power using a river in India as an example."],["Compare evidence","Read across documents","Compare the methods and limitations in my attached documents."],["Plan a study","Develop a research question","Help me design a study of rainfall variability in Bundelkhand."]]){
    const b=btn("",()=>pickPrompt(p),"suggest");add(b,el("b",t),el("small",s));cards.append(b)
  }item.append(cards);return item
}
const localVoices=()=>window.speechSynthesis?.getVoices().filter(v=>v.localService)||[];
function speak(text){
  const voices=localVoices();if(!voices.length)return note("Install an offline Windows voice for playback.");
  const lang=/[\u0980-\u09ff]/.test(text)?"bn":/[\u0900-\u097f]/.test(text)?"hi":"en";
  const v=voices.find(v=>v.name===S.ttsVoice)||voices.find(v=>v.lang.startsWith(lang))||voices[0];speechSynthesis.cancel();
  for(const part of text.match(/[\s\S]{1,220}/g)||[]){const u=new SpeechSynthesisUtterance(part);u.voice=v;u.lang=v.lang;speechSynthesis.speak(u)}
}
function makeMessage(m){
  const wrap=el("article",null,"msg "+m.role);wrap.append(el("div",m.role==="user"?"You":"Rill AI","role"));
  if(m.thinking){const t=el("details");add(t,el("summary","Model reasoning"),el("div",m.thinking,"pre"));wrap.append(t)}
  wrap.append(article(m.content));if(m.state==="partial")wrap.append(el("small","Partial response"));
  if(m.sources?.length){const d=el("details");d.append(el("summary","Retrieved evidence · "+m.sources.length));
    for(const s of m.sources){const c=box("["+s.id+"] "+s.title);c.append(el("small",[s.kind,s.page?"Page / sheet "+s.page:"",s.year||""].filter(Boolean).join(" · ")),el("p",s.text));if(s.url)c.append(btn("Open source ↗",()=>call("url",{url:s.url}),"link"));d.append(c)}
    d.append(btn("Export references",async()=>{const v=await askForm("Export references",[["Style","select","APA",["APA","Harvard","BibTeX","RIS"]]]);if(v)download("rill-references."+({BibTeX:"bib",RIS:"ris"}[v[0]]||"txt"),m.sources.map(s=>reference(s,v[0])).join("\n\n"))}));wrap.append(d)}
  if(m.warnings?.length)wrap.append(el("small",m.warnings.join(" ")));
  if(m.content&&m.role==="assistant")wrap.append(row(btn("Copy",()=>navigator.clipboard.writeText(m.content)),btn("Read aloud",()=>speak(m.content)),btn("Save as note",async()=>{await call("doc/note",{text:m.content,name:m.content.slice(0,48),collection:"Saved answers"});note("Saved to Knowledge Base.")})));
  if(m.role==="user"&&m.id&&!S.busy)wrap.append(btn("Edit from here",()=>rewind(m,false),"chip"));
  return wrap;
}
async function rewind(m,resend){
  const confirm=await askForm(resend?"Regenerate this response?":"Edit this message?",[["Resuming here removes the later turns from this conversation.","checkbox",false]]);
  if(!confirm?.[0])return;
  await call("chat/rewind",{id:S.chat,message:m.id});S.msgs=await call("chat/get",{id:S.chat});$("prompt").value=m.content;await drawChat();if(resend)$("form").requestSubmit();else $("prompt").focus();
}
function exportChat(){
  download("rill-conversation.md",S.msgs.map(m=>"## "+(m.role==="user"?"You":"Rill AI")+"\n\n"+m.content+(m.sources?.length?"\n\n"+m.sources.map(s=>"["+s.id+"] "+reference(s,"APA")).join("\n"):"")).join("\n\n"));
}
async function drawChat(){
  if(!chatViews.includes(S.view))return;
  const c=$("content");c.replaceChildren();
  if(!S.msgs.length&&!S.live)c.append(welcome());
  if(S.view==="voice")c.append(voicePanel());
  if(S.view==="documents")c.append(row(btn("Upload documents",()=>$("upload").click()),btn("Choose indexed files",()=>go("kb"))));
  if(S.chat&&S.msgs.length){const meta=S.chats.find(x=>x.id===S.chat);
    c.append(row(btn("Rename",async()=>{const v=await askForm("Rename conversation",[["Title","text",meta?.title||""]]);if(v){await call("chat/edit",{id:S.chat,title:v[0]});await refreshChats()}}),
      btn(meta?.pin?"Unpin":"Pin",async()=>{await call("chat/edit",{id:S.chat,pin:!meta?.pin});await refreshChats();await drawChat()}),btn("Export",exportChat),
      btn("Regenerate",()=>{const m=S.msgs.filter(x=>x.role==="user").at(-1);if(m&&!S.busy)return rewind(m,true)}),
      btn("Delete",async()=>{if(confirm("Delete this conversation?")){await call("chat/delete",{id:S.chat});await fresh()}})));
  }
  S.msgs.forEach(m=>c.append(makeMessage(m)));
  if(S.live)c.append(makeMessage({role:"assistant",content:S.live.answer||((S.live.status==="queued")?"Waiting for the local engine…":"Generating…"),...S.live}));
  evidence();
}
async function send(){
  if(S.busy||S.uploading||S.record)return;
  const text=$("prompt").value.trim();if(!text)return;
  const mode=$("mode").value;let queries=[],page=null,year=null,domain="";
  if(["web","research","papers"].includes(mode)){
    if(!S.prefs.online)return note("Enable online tools in Settings to use public search.");
    const v=await askForm("Approve public search",[["Public queries, one per line (only these are sent)","textarea",text.slice(0,350)],["Publication year (optional)","number",""],["Source domain (optional)","text",""]]);if(!v)return;
    queries=v[0].split("\n").map(x=>x.trim()).filter(Boolean);year=v[1]||null;domain=v[2].trim();
    if(!queries.length)return note("Enter a public query.");
    if(mode==="research"&&!confirm("Search several providers and synthesise the results using your current memory profile?"))return;
  }
  if(S.attached.length&&mode==="documents"){const v=await askForm("Document scope",[["PDF page or spreadsheet sheet number (empty for all)","number",""]]);if(!v)return;page=v[0]?Number(v[0]):null}
  S.busy=true;$("send").disabled=true;
  let id;
  try{
    if(!S.chat)S.chat=(await call("chat/new")).id;
    id=S.chat;
    const j=await call("ask",{id,text,mode,queries,year,domain,docs:S.attached,page});S.job=j.id;
    S.msgs.push({role:"user",content:text});$("prompt").value="";$("stop").hidden=false;
    let closeToEnd=true;
    while(true){const job=await call("job",{id:j.id});S.live=job;
      if(chatViews.includes(S.view)){closeToEnd=$("body").scrollHeight-$("body").scrollTop-$("body").clientHeight<160;await drawChat();if(closeToEnd)$("body").scrollTop=$("body").scrollHeight}
      if(["complete","failed","cancelled"].includes(job.status)){if(job.error||job.status==="cancelled"||job.warnings?.length)note(job.error||([job.status==="cancelled"?"Generation stopped.":"",...(job.warnings||[])].filter(Boolean).join(" ")));break}
      await new Promise(r=>setTimeout(r,180));
    }
  }finally{
    S.busy=false;S.job=null;S.live=null;$("stop").hidden=true;$("send").disabled=false;
    if(id)S.msgs=await call("chat/get",{id});await refreshChats();await drawChat();
  }
}
function voicePanel(){
  const g=box("Local speech","Transcription uses the installed Faster Whisper pack. Windows voice typing is also available using Win + H in the input box, subject to your Windows speech privacy settings.");
  const v=field("Playback voice","select",S.ttsVoice,[["","Automatic"],...localVoices().map(x=>x.name)]);v.i.onchange=()=>S.ttsVoice=v.i.value;
  const device=field("Microphone","select",S.micId,[["","System default"]]);device.i.onchange=()=>S.micId=device.i.value;
  if(S.prefs.microphone)navigator.mediaDevices?.enumerateDevices().then(list=>{list.filter(x=>x.kind==="audioinput"&&x.deviceId).forEach((x,i)=>device.i.add(new Option(x.label||"Microphone "+(i+1),x.deviceId)));device.i.value=S.micId}).catch(()=>{});
  add(g,btn("Set up offline speech",async()=>{
    if(!S.prefs.online)return note("Enable online tools in Settings for the one-time download.");
    if(!confirm("Install the multilingual Tiny speech model (about 75 MB) and Faster Whisper dependencies from PyPI and Hugging Face? Allow additional disk space for the Python packages. Existing DeepSeek stays in place."))return;
    note("Installing optional speech components. Keep Rill open.");S.prefs=await call("speech/setup",{consent:true});note("Speech pack ready. Enable microphone access or open an audio file.");
  }),v.l,device.l,row(btn("Record / finish",toggleMic),btn("Open audio file",()=>$("audio").click()),btn("Pause / resume speech",()=>{if(window.speechSynthesis){speechSynthesis.paused?speechSynthesis.resume():speechSynthesis.pause()}}),btn("Stop playback",()=>window.speechSynthesis?.cancel()),btn("Export transcript",()=>download("rill-transcript.txt",S.transcript))));return g
}
async function transcription(blob){
  if(blob.size>25*1024*1024)throw Error("Audio exceeds 25 MB.");note("Transcribing on this computer…");
  const r=await call("/speech",blob,true);S.transcript=r.text;$("prompt").value+=($("prompt").value?" ":"")+r.text;note(r.text?"Transcript inserted. Review before sending.":"No speech detected.");
}
async function toggleMic(){
  if(S.record){S.record.stop();return}
  if(!S.prefs.microphone)return note("Enable microphone access in Settings first.");
  if(!S.prefs.speech_path)return note("Select the local speech model in Settings before recording.");
  const stream=await navigator.mediaDevices.getUserMedia({audio:S.micId?{deviceId:{exact:S.micId}}:true});
  let recorder;try{recorder=new MediaRecorder(stream)}catch(err){stream.getTracks().forEach(t=>t.stop());throw err}
  const parts=[],started=Date.now();S.record=recorder;recorder.ondataavailable=e=>parts.push(e.data);
  const timer=setInterval(()=>{$("mic").textContent="Finish · "+Math.floor((Date.now()-started)/1000)+"s";if(Date.now()-started>=120000&&recorder.state==="recording")recorder.stop()},500);
  recorder.onstop=safely(async()=>{clearInterval(timer);stream.getTracks().forEach(t=>t.stop());S.record=null;$("mic").textContent="Mic";await transcription(new Blob(parts,{type:recorder.mimeType}))});recorder.start()
}
async function uploadFiles(files){
  if(S.uploading||S.busy)return;S.uploading=true;
  try{for(const f of files){if(f.size>25*1024*1024)throw Error("File exceeds 25 MB.");
      const r=await call("/upload?name="+encodeURIComponent(f.name)+"&collection="+encodeURIComponent(S.collection),f,true);
      if(chatViews.includes(S.view)&&S.attached.length<4)S.attached.push(r.id)}
    S.docs=await call("docs");evidence();if(S.view==="kb")await drawKB();note("Added to the local document index.")
  }finally{S.uploading=false;$("upload").value=""}
}

async function drawKB(){
  S.docs=await call("docs");if(S.view!=="kb")return;
  const c=$("content"),list=el("div"),filter=field("Search names and collections","search",""),collection=field("Collection for new uploads","text",S.collection);
  collection.i.oninput=()=>S.collection=collection.i.value.trim()||"Inbox";
  c.replaceChildren(header("Knowledge Base","Index reference documents, save notes and choose evidence for your next question."),collection.l,
    row(btn("Import documents",()=>$("upload").click(),"primary"),btn("Add note",async()=>{const v=await askForm("Add a personal note",[["Title","text",""],["Collection","text",S.collection],["Note","textarea",""]]);if(v){await call("doc/note",{name:v[0],collection:v[1],text:v[2]});await drawKB()}}),
        btn("Ask about selected ("+S.attached.length+")",()=>go("documents"))),filter.l,list);
  function render(){list.replaceChildren();const docs=S.docs.filter(d=>(d.name+" "+d.collection).toLowerCase().includes(filter.i.value.toLowerCase()));
    if(!docs.length)list.append(el("p","No matching documents.","description"));
    for(const d of docs){
      const item=box(d.name,d.collection+" · "+d.pages+" text page(s) / sheet(s) · "+(d.size/1024).toFixed(1)+" KB imported");
      item.append(row(btn(S.attached.includes(d.id)?"Remove from selection":"Select for chat",async()=>{
          if(S.attached.includes(d.id))S.attached=S.attached.filter(x=>x!==d.id);else if(S.attached.length<4)S.attached.push(d.id);else return note("Select up to four documents.");await drawKB()}),
        btn("View / export text",async()=>{const chunks=await call("doc/list-chunks",{id:d.id});const v=await askForm(d.name,[["Indexed excerpts (overlap retained)","textarea",chunks.map(x=>"["+x.page+"] "+x.text).join("\n")]]);if(v)download("rill-indexed-text.txt",v[0])}),
        btn("Delete",async()=>{if(confirm("Delete this indexed document?")){await call("doc/delete",{id:d.id});S.attached=S.attached.filter(x=>x!==d.id);await drawKB()}})));list.append(item)
    }
  }filter.i.oninput=render;render()
}
async function drawWA(){
  const w=await call("wa/status");if(S.view!=="wa")return;S.wa=w;
  const c=$("content");c.replaceChildren(header("WhatsApp Bot","Connect a personal agent from WhatsApp Settings, or practise the workflow locally."));
  const link=box("Connection",w.state+" · "+(w.enabled?"Replies enabled":"Replies off"));
  const method=field("Connection method","select",w.practice?"practice":"agent",[["agent","WhatsApp Agent Platform"],["practice","Local practice"]]);
  const key=field("Personal agent API key","password","");
  key.i.autocomplete="off";key.i.placeholder="Paste the key from the agent’s chat info";key.l.hidden=method.i.value==="practice";method.i.onchange=()=>key.l.hidden=method.i.value==="practice";
  add(link,el("p","On an eligible phone, open WhatsApp → Settings → Agents, create an agent, then open its chat info and copy the API key. The agent chat is with its creator. Meta handles this traffic. The key stays in memory for this session.","description"),
    method.l,key.l,row(btn(w.account?"Reconnect":"Connect",async()=>{await call("wa/connect",{key:key.i.value,practice:method.i.value==="practice"});key.i.value="";await drawWA()},"primary"),
    btn("Refresh status",drawWA),btn("Disconnect",async()=>{await call("wa/disconnect");await drawWA()}),btn("Forget local session",async()=>{if(confirm("Disconnect, clear this agent’s permissions and forget its polling cursor? To revoke the key, also regenerate it on your phone.")){await call("wa/logout");await drawWA()}})));
  c.append(link);if(!w.account)return;
  const g=box("Sender permissions","Send a message to the agent to discover your sender ID. Approve that exact ID here. Saving permissions pauses replies.");
  const cfg=w.config;
  const allow=field("Allowed sender IDs · one per line","textarea",cfg.allowed.join("\n")),block=field("Blocked sender IDs","textarea",cfg.blocked.join("\n"));
  const mode=field("Reply mode","select",cfg.mode,[["commands","Commands only"],["disabled","Disabled"],["selected","Selected contacts"],["approval","Review before sending"],["automatic","Automatic for approved senders"]]);
  const cooldown=field("Seconds between requests","number",cfg.cooldown),media=field("Read permitted PDF, text and audio attachments","checkbox",cfg.media),
        search=field("Allow /search and /research to send the explicit query to public services","checkbox",cfg.search),commands=field("Enabled commands, separated by commas","text",cfg.commands.join(", "));
  const peers=w.known.length?w.known.join(", "):"No sender seen yet.";
  add(g,el("p","Observed senders · "+peers,"description"),allow.l,block.l,mode.l,cooldown.l,commands.l,media.l,search.l,
    row(btn("Save permissions",async()=>{const ids=f=>f.i.value.split(/\s+/).filter(Boolean);
        await call("wa/config",{allowed:ids(allow),blocked:ids(block),mode:mode.i.value,cooldown:Number(cooldown.i.value),media:media.i.checked,search:search.i.checked,commands:commands.i.value.split(",").map(x=>x.trim()).filter(Boolean)});await drawWA()}),
      btn(w.enabled?"Pause replies":"Enable replies",async()=>{await call(w.enabled?"wa/pause":"wa/enable");await drawWA()},"primary"),
      btn("Emergency stop",async()=>{await call("wa/pause");await drawWA()},"danger")));c.append(g);
  if(w.practice){const p=box("Try an incoming message","Practice uses the same permission checks and local model. Replies appear only in Activity.");
    const who=field("Practice sender ID","text","user:1001"),msg=field("Incoming message","text","/help");
    add(p,who.l,msg.l,btn("Simulate incoming message",async()=>{await call("wa/practice",{peer:who.i.value,text:msg.i.value});await drawWA()}));c.append(p)}
  const approval=box("Replies awaiting review",w.pending.length+" pending");
  w.pending.forEach(p=>{const v=box(p.peer);add(v,el("p",p.text,"pre"),row(btn("Approve once",async()=>{await call("wa/review",{id:p.id,approve:true});await drawWA()}),btn("Discard",async()=>{await call("wa/review",{id:p.id,approve:false});await drawWA()})));approval.append(v)});c.append(approval);
  const g2=box("Activity",w.sent+(w.practice?" simulated replies":" replies accepted this session"));
  for(const log of w.logs)g2.append(el("p",log,"pre"));g2.append(btn("View sender conversation",async()=>{const r=await askForm("Sender history",[["Sender ID","text",w.known[0]||""]]);if(r){const h=await call("wa/history",{peer:r[0]});await askForm("Local sender history",[["Messages","textarea",h.map(m=>m.role+" · "+m.content).join("\n\n")||"No stored conversation."]])}}));c.append(g2)
}
const bytes=x=>x==null?"Unavailable":(x/1024**3).toFixed(2)+" GiB";
async function drawStats(){
  const s=await call("status",{details:true});if(S.view!=="stats")return;
  const c=$("content"),grid=el("div",null,"grid");
  c.replaceChildren(header("System Performance","Measurements from this computer and the most recent local request."),grid);
  for(const [name,value] of [["Available / total RAM",bytes(s.available)+" / "+bytes(s.total)],["Backend memory",s.rss==null?"Unavailable":Math.round(s.rss/1024**2)+" MiB"],["CPU usage",s.cpu==null?"Unavailable":s.cpu+"%"],["Model allocation",bytes(s.model_bytes)],["GPU model allocation",bytes(s.vram)],["Active / queued",s.active+" / "+s.queued],["Context target",S.prefs.profile+" · "+({ "Ultra Lite":1024,Fast:2048,Balanced:4096,"Deep Research":8192}[S.prefs.profile])],["First model token",s.last.first==null?"No measurement":s.last.first.toFixed(2)+" s"],["Generation rate",s.last.tps==null?"No measurement":s.last.tps.toFixed(2)+" tok/s"],["Disk free / total",bytes(s.disk_free)+" / "+bytes(s.disk_total)],["Database",Math.ceil(s.database_bytes/1024)+" KiB"],["WhatsApp",s.wa]]){
    const card=el("div",null,"card");add(card,el("span",name,"label"),el("b",value,"metric"));grid.append(card)}
  add(c,el("p",s.template||"Model template unavailable until Ollama reports the installed tag.","description"),row(btn("Refresh",drawStats),btn("Optimise for low RAM",async()=>{S.prefs=await call("settings",{...S.prefs,profile:"Ultra Lite",output:192,keep:1});theme();await drawStats()}),btn("Unload model",async()=>{await call("model/unload");await drawStats()}),btn("Cancel all requests",async()=>{await call("cancel-all");await drawStats()}),btn("Export diagnostics",()=>download("rill-diagnostics.json",JSON.stringify({...s,storage:"User data directory"},null,2)))));
}
function drawSettings(){
  const c=$("content"),p=S.prefs,group=box("Preferences");c.replaceChildren(header("Settings","Configure local inference, appearance, speech and privacy."),group);
  const specs={searx:["SearXNG instance URL (optional)","text"],ocr:["Use local Tesseract on scanned PDF pages (requires Poppler and Tesseract)","checkbox"],profile:["Performance profile","select",["Ultra Lite","Fast","Balanced","Deep Research"]],output:["Maximum output tokens","number"],threads:["CPU threads · 0 for Ollama default","number"],temperature:["Temperature","number"],keep:["Keep model loaded (minutes)","number"],timeout:["Request timeout (seconds)","number"],instructions:["Custom desktop instructions","textarea"],theme:["Appearance","select",["system","light","dark"]],font:["Text size (px)","number"],online:["Enable internet search and WhatsApp connections","checkbox"],microphone:["Enable microphone recording","checkbox"],speech_path:["Installed Faster Whisper model directory","text"],speech_python:["Python executable with Faster Whisper installed","text"],voice_language:["Transcription language","select",["auto","en","bn","hi"]]};
  const fields={};for(const [k,[label,type,opts]] of Object.entries(specs)){fields[k]=field(label,type,p[k],opts);group.append(fields[k].l)}
  group.append(btn("Save settings",async()=>{const values={};for(const [k,[label,type]] of Object.entries(specs)){const i=fields[k].i;values[k]=type==="number"?Number(i.value):type==="checkbox"?i.checked:i.value}S.prefs=await call("settings",values);theme();await status();note("Settings saved.")},"primary"));
  const model=box("Local Ollama model","Rill reuses deepseek-r1:7b on 127.0.0.1:11434. Import only if the registered model is missing. Importing an existing file can require about 5 GB of extra disk space.");
  add(model,row(btn("Check / start Ollama",async()=>{await call("model/start");await status();note("Checked the local Ollama service.")}),btn("Import existing GGUF",async()=>{const v=await askForm("Import existing GGUF",[["Full path to the existing model","text","D:\\AI\\Models\\DeepSeek-R1-Distill-Qwen-7B.Q4_K_M.gguf"]]);if(v){const result=await call("model/import",{path:v[0]});note(result.message||"Import completed.");await status()}})));c.append(model);
  const privacy=box("Local data","Export desktop chats and indexed text. WhatsApp contact history is available separately in its dashboard.");
  const restore=el("input");restore.type="file";restore.accept=".json";restore.hidden=true;
  restore.onchange=safely(async()=>{const f=restore.files[0];restore.value="";if(!f)return;
    if(!confirm("Add this backup’s conversations and documents to the current workspace?"))return;
    const r=await call("/restore",f,true);S.docs=await call("docs");await refreshChats();note("Restored "+r.chats+" conversations and "+r.documents+" documents.");});
  privacy.append(restore,row(btn("Restore desktop export",()=>restore.click()),btn("Choose workspace folder",async()=>{
    const status=await call("status",{details:true});const v=await askForm("Copy workspace on exit",[["New local folder for chats and indexed documents","text",status.storage]]);
    if(v){await call("storage/location",{path:v[0]});note("Location saved. Close and reopen Rill to use the selected data folder.");}
  })));
  add(privacy,row(btn("Export desktop data",async()=>download("rill-workspace.json",JSON.stringify(await call("privacy/export"),null,2),"application/json")),
    btn("Clear desktop chats",async()=>{if(confirm("Permanently delete all desktop conversations?")){await call("privacy/clear");S.chat=null;S.msgs=[];await refreshChats();note("Desktop conversations cleared.")}})));c.append(privacy)
}
function drawAbout(){const c=$("content");c.replaceChildren(header("About Rill AI","Local desktop assistant · version 0.3.0"),box("DeepSeek-R1 7B","One Ollama engine serves the desktop and your personal WhatsApp agent. Offline chat, indexed documents and saved conversations use your own computer."),box("Research evidence","Source cards contain the retrieved excerpts actually offered to the model. Check paper abstracts, quoted passages and model-generated conclusions against the originals."),box("Memory on your Lenovo","A 4.7 GB model leaves little space on a laptop with 5.84 GB RAM. Ultra Lite reduces context memory. CPU speed, paging and model load time still determine your response time."))}
$("form").onsubmit=e=>{e.preventDefault();safely(send)()};$("new").onclick=safely(fresh);$("collapse").onclick=()=>$("rail").classList.toggle("closed");
$("attach").onclick=()=>$("upload").click();$("mic").onclick=safely(toggleMic);$("stop").onclick=safely(()=>S.job&&call("stop",{id:S.job}));
$("upload").onchange=safely(()=>uploadFiles(Array.from($("upload").files)));$("audio").onchange=safely(async()=>{const f=$("audio").files[0];$("audio").value="";if(f)await transcription(f)});
$("mode").onchange=safely(()=>go($("mode").value));$("find").oninput=safely(refreshChats);
$("prompt").onkeydown=e=>{if(e.key==="Enter"&&!e.shiftKey&&!e.isComposing){e.preventDefault();$("form").requestSubmit()}};
document.onkeydown=e=>{if(e.ctrlKey&&e.key.toLowerCase()==="k"){e.preventDefault();$("rail").classList.remove("closed");$("find").focus()}if(e.ctrlKey&&e.altKey&&e.key.toLowerCase()==="n"){e.preventDefault();safely(fresh)()}if(e.key==="Escape"&&S.job)safely(()=>call("stop",{id:S.job}))()};
document.addEventListener("dragover",e=>{if(e.dataTransfer.types.includes("Files"))e.preventDefault()});document.addEventListener("drop",e=>{if(!e.dataTransfer.files.length)return;e.preventDefault();safely(()=>uploadFiles(Array.from(e.dataTransfer.files)))()});
safely(async()=>{const boot=await call("init");S.prefs=boot.settings;S.docs=boot.docs;S.chats=boot.chats;theme();await refreshChats();await go("chat");await status();setInterval(safely(async()=>{if(!document.hidden){await status();if(S.view==="stats")await drawStats();if(S.view==="wa"&&S.wa?.state==="Connecting"&&!$("dialog").open&&document.activeElement?.tagName!=="INPUT")await drawWA()}}),5000)})();

