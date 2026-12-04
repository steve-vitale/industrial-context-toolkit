"""The workbench's one page: HTML, style and script as strings (served by workbench.py; no network, no build step).

Everything read from documents is put on the page as text, never as markup.
"""
import json

STYLE = """
:root{--bg:#f6f7f8;--card:#fff;--fg:#1c2126;--mut:#5d6873;--line:#d9dee3;--acc:#1d5fa8;--red:#b3261e;--amber:#9a6700;
--green:#1a7f37;--redbg:#fdeceb;--amberbg:#fff6dc;--greenbg:#e6f4ea}
*{box-sizing:border-box}body{margin:0;font:14px/1.45 system-ui,Segoe UI,Arial,sans-serif;background:var(--bg);color:var(--fg)}
header{background:var(--card);border-bottom:1px solid var(--line);padding:10px 16px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
header h1{font-size:16px;margin:0}header .who{margin-left:auto;display:flex;gap:6px;align-items:center;color:var(--mut)}
nav{display:flex;gap:4px}nav button{border:1px solid var(--line);background:var(--card);padding:6px 14px;border-radius:6px;cursor:pointer;font:inherit}
nav button.on{background:var(--acc);color:#fff;border-color:var(--acc)}
main{padding:16px;max-width:1280px;margin:0 auto}section{display:none}section.on{display:block}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:14px;margin-bottom:14px}
h2{font-size:15px;margin:0 0 8px}h3{font-size:13px;margin:12px 0 4px;color:var(--mut);text-transform:uppercase;letter-spacing:.03em}
label{display:block;font-size:12px;color:var(--mut);margin:6px 0 2px}
input,select,textarea{font:inherit;padding:6px 8px;border:1px solid var(--line);border-radius:6px;background:#fff;color:var(--fg);max-width:100%}
textarea{width:100%;min-height:56px}button.act{background:var(--acc);color:#fff;border:0;border-radius:6px;padding:7px 14px;cursor:pointer;font:inherit}
button.plain{background:var(--card);border:1px solid var(--line);border-radius:6px;padding:6px 12px;cursor:pointer;font:inherit}
button:disabled{opacity:.5;cursor:default}.row{display:flex;gap:10px;flex-wrap:wrap;align-items:flex-end}
table{border-collapse:collapse;width:100%}th,td{text-align:left;padding:5px 8px;border-bottom:1px solid var(--line);vertical-align:top}
th{font-size:12px;color:var(--mut);font-weight:600}.mut{color:var(--mut)}.err{color:var(--red);white-space:pre-wrap}.ok{color:var(--green)}
.pill{display:inline-block;padding:1px 8px;border-radius:10px;font-size:12px;font-weight:600}
.pill.red{background:var(--redbg);color:var(--red)}.pill.amber{background:var(--amberbg);color:var(--amber)}.pill.green{background:var(--greenbg);color:var(--green)}
.split{display:grid;grid-template-columns:minmax(320px,5fr) minmax(360px,6fr);gap:14px}@media(max-width:900px){.split{grid-template-columns:1fr}}
.list{max-height:72vh;overflow:auto}.item{padding:8px 10px;border-bottom:1px solid var(--line);cursor:pointer}
.item:hover{background:#f0f4f8}.item.sel{background:#e4eefa}.item.done{opacity:.55}.item .why{color:var(--mut);font-size:12.5px;overflow-wrap:anywhere}
.side{border:1px solid var(--line);border-radius:6px;padding:8px;margin:6px 0;overflow-wrap:anywhere}
.drop{border:2px dashed var(--line);border-radius:8px;padding:18px;text-align:center;color:var(--mut)}.drop.over{border-color:var(--acc);color:var(--acc)}
.note{background:var(--amberbg);border:1px solid #e6cf8b;border-radius:6px;padding:8px 10px;margin:8px 0}
iframe{width:100%;height:70vh;border:1px solid var(--line);border-radius:8px;background:#fff}
code,pre{font-family:Consolas,Menlo,monospace;font-size:12.5px}pre{background:#f0f2f4;padding:8px;border-radius:6px;overflow:auto;white-space:pre-wrap}
img.crop{max-width:100%;border:1px solid var(--line);border-radius:6px;margin-top:6px}
"""

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Workbench</title><link rel="stylesheet" href="/app.css"></head><body>
<header><h1 id="title">Workbench</h1><nav id="nav"></nav>
<div class="who"><span id="clock" class="mut"></span><label for="who" style="margin:0">Reviewer</label><input id="who" placeholder="name or role" size="18"></div></header>
<main>
<section id="tab-add">
 <div class="card"><h2>Add documents</h2>
  <p class="mut">Files are copied into the project folder on this machine. Nothing is sent anywhere.</p>
  <div class="row">
   <div><label>What is it?</label><select id="kind"></select></div>
   <div data-f="id"><label>Id (sheet or document number)</label><input id="f-id" size="16"></div>
   <div data-f="rev"><label>Revision or export date</label><input id="f-rev" size="12"></div>
   <div data-f="plant"><label>Plant</label><input id="f-plant" size="8" list="plants"><datalist id="plants"></datalist></div>
   <div data-f="unit"><label>Unit</label><input id="f-unit" size="8"></div>
   <div data-f="register"><label>Register</label><select id="f-register"></select></div>
   <div data-f="owner"><label>Owner (optional)</label><input id="f-owner" size="14"></div>
  </div>
  <div class="drop" id="drop" style="margin-top:10px">Drop a file here, or <input type="file" id="file"></div>
  <div id="add-msg"></div>
 </div>
 <div class="card"><h2>In this project</h2><div id="files"></div></div>
 <div class="card"><h2>Build the map</h2>
  <p class="mut">Compares every sheet and record and sorts what needs a person. Run it again after adding or changing anything.</p>
  <button class="act" id="build">Build</button> <span id="build-msg"></span></div>
</section>
<section id="tab-review">
 <div class="card"><div class="row">
   <div><label>Show</label><select id="flt-tier"><option value="">all</option><option>red</option><option>amber</option><option>green</option></select></div>
   <div><label>Owner</label><select id="flt-owner"></select></div>
   <div><label>Unit</label><select id="flt-unit"></select></div>
   <div><label>&nbsp;</label><select id="flt-done"><option value="open">not yet checked</option><option value="">checked and unchecked</option></select></div>
   <div id="counts" style="margin-left:auto"></div></div></div>
 <div class="split"><div class="card list" id="list"></div><div class="card" id="detail"><p class="mut">Pick an item on the left.</p></div></div>
</section>
<section id="tab-ask">
 <div class="card"><h2>Look something up</h2><div class="row">
   <div><label>Tag or name</label><input id="ask-q" size="24"></div>
   <div><label>Question</label><select id="ask-kind"></select></div>
   <button class="act" id="ask-go">Ask</button></div><div id="ask-hits"></div><pre id="ask-out" hidden></pre></div>
 <div class="card"><h2>Map explorer</h2><p class="mut">The offline explorer for this build: search a tag, see its facts, sources and disagreements.</p>
  <button class="plain" id="explorer">Open the explorer</button><div id="explorer-box"></div></div>
 <div class="card"><h2>For an assistant or agent</h2>
  <p class="mut">Read-only. An agent on this machine can ask the built map with the command below. It cannot change a record or a ruling.</p>
  <pre id="agent"></pre><div id="mcp"></div></div>
</section>
<section id="tab-export">
 <div class="card"><h2>Export</h2><p class="mut">Writes files into the project's exports folder: equipment list, instrument list, review list, rulings (CSV and one Excel workbook), and the map (JSON, JSON-LD).</p>
  <button class="act" id="export">Write the exports</button><div id="export-out"></div></div>
</section>
__TABS__
</main><script src="/app.js"></script></body></html>
"""

SCRIPT = r"""
'use strict';
const $ = s => document.querySelector(s);
function el(tag, props, ...kids){const e=document.createElement(tag);for(const[k,v]of Object.entries(props||{})){
  if(k==='class')e.className=v;else if(k==='text')e.textContent=v;else if(k.startsWith('on'))e.addEventListener(k.slice(2),v);
  else if(v!==undefined&&v!==null&&v!==false)e.setAttribute(k,v)}
  for(const k of kids.flat()){if(k===null||k===undefined||k===false)continue;e.append(k.nodeType?k:document.createTextNode(String(k)))}return e}
async function api(method, url, body, raw){
  const opt={method,headers:{}};if(method!=='GET')opt.headers['X-Workbench']='1';
  if(raw!==undefined){opt.body=raw}else if(body!==undefined){opt.body=JSON.stringify(body);opt.headers['Content-Type']='application/json'}
  const r=await fetch(url,opt);const j=await r.json().catch(()=>({error:'bad reply'}));
  if(!r.ok)throw new Error(j.error||('HTTP '+r.status));return j}
const qs = o => Object.entries(o).filter(([,v])=>v!==''&&v!==undefined&&v!==null).map(([k,v])=>encodeURIComponent(k)+'='+encodeURIComponent(v)).join('&');
let S=null, Q=[], current=null, openedAt=0, evidencePath='';
const TABS=[['add','Add documents'],['review','Review'],['ask','Ask'],['export','Export'],...EXTRA_TABS];
const WB={api,el,$,qs,reload:()=>loadState(),who:()=>$('#who').value.trim(),state:()=>S,refreshQueue:()=>loadQueue()};
window.WB=WB;

function show(tab){for(const[id]of TABS){$('#tab-'+id).classList.toggle('on',id===tab)}
  for(const b of $('#nav').children)b.classList.toggle('on',b.dataset.tab===tab);
  if(tab==='review')loadQueue();document.dispatchEvent(new CustomEvent('wb-tab',{detail:tab}))}
function msg(node, text, cls){node.textContent='';node.append(el('div',{class:cls||'',text}))}

async function loadState(){
  S=await api('GET','/api/state');$('#title').textContent=S.site.name+' ('+S.site.id+')';
  const k=$('#kind'),keep=k.value;k.textContent='';for(const[id,d]of Object.entries(S.doc_kinds))k.append(el('option',{value:id,text:d.label}));if(keep)k.value=keep;
  const reg=$('#f-register');reg.textContent='';for(const r of S.registers)reg.append(el('option',{text:r}));
  const pl=$('#plants');pl.textContent='';for(const p of S.plants)pl.append(el('option',{value:p.id}));
  needs();files();
  $('#agent').textContent=S.agent.command;
  $('#mcp').textContent='';$('#mcp').append(el('p',{class:'mut',text:S.have.mcp?'The optional MCP package is installed; see docs/WORKBENCH.md to serve this map to an MCP client.':'An MCP server is optional and its package is not installed here; the command above works without it.'}));
  const ak=$('#ask-kind');if(!ak.children.length)for(const q of S.question_kinds)ak.append(el('option',{text:q}));
  buildMsg();clock()}
function needs(){const d=S.doc_kinds[$('#kind').value]||{needs:[]};
  for(const box of document.querySelectorAll('[data-f]')){const f=box.dataset.f;box.style.display=(d.needs.includes(f)||f==='owner'||(f==='plant'||f==='unit')&&$('#kind').value!=='document'&&true)?'':'none'}}
function files(){const box=$('#files');box.textContent='';
  if(!S.files.length){box.append(el('p',{class:'mut',text:'Nothing yet. Start with the P&ID sheets and the maintenance equipment export.'}));return}
  const t=el('table',{},el('tr',{},...['Kind','Id','Rev','Plant / unit','File','Status',''].map(h=>el('th',{text:h}))));
  for(const f of S.files){const d=S.doc_kinds[f.kind]||{label:f.kind};let action='';
    if(f.kind==='pid_pdf'){const pg=el('input',{size:4,value:f.page||1,title:'page number in the PDF'});
      action=el('span',{},'page ',pg,' ',el('button',{class:'plain',text:f.page?'Read again':'Read tags (text layer)',onclick:async e=>{
        e.target.disabled=true;try{await api('POST','/api/read',{sheet:f.id,page:Number(pg.value)});await loadState()}catch(x){alertMsg(x.message)}e.target.disabled=false}}))}
    t.append(el('tr',{},el('td',{text:d.label}),el('td',{text:f.id||''}),el('td',{text:f.rev||''}),el('td',{text:[f.plant,f.unit].filter(Boolean).join(' / ')}),
      el('td',{},el('a',{href:'/files/'+f.original,target:'_blank',text:f.name})),el('td',{text:f.status||f.reader||(f.placed?'in '+f.placed:'')}),el('td',{},action)))}
  box.append(t);
  if(!S.have.pymupdf)box.append(el('p',{class:'note',text:'PyMuPDF is not installed, so PDF pages cannot be read here. Add sheet reads as JSON, or install it (requirements-render.txt).'}))}
function alertMsg(text){msg($('#add-msg'),text,'err')}
function buildMsg(){const b=S.last_build,m=$('#build-msg');m.textContent='';if(!b)return;
  if(!b.ok){m.append(el('div',{class:'err',text:'Could not build: '+b.error}));return}
  m.append(el('span',{class:'ok',text:'Built '+b.at.replace('T',' ')+': '+b.nodes+' items, '+b.conflicts+' conflicts. '}),
    el('span',{class:'pill red',text:b.tiers.red+' red'}),' ',el('span',{class:'pill amber',text:b.tiers.amber+' amber'}),' ',el('span',{class:'pill green',text:b.tiers.green+' green'}));
  for(const r of b.reopened||[])m.append(el('div',{class:'note',text:'Reopened: '+r}))}
function clock(){const m=S.minutes;$('#clock').textContent=m.minutes_per_100===null?'':m.minutes_per_100+' review min per 100 items ('+m.items_decided+' decided)'}

async function upload(file){const f={kind:$('#kind').value,name:file.name,id:$('#f-id').value.trim(),rev:$('#f-rev').value.trim(),plant:$('#f-plant').value.trim(),
  unit:$('#f-unit').value.trim(),owner:$('#f-owner').value.trim()};if(f.kind==='record')f.register=$('#f-register').value;
  try{const r=await api('PUT','/api/upload?'+qs(f),undefined,file);msg($('#add-msg'),'Added '+r.name+(r.placed?' as '+r.placed:''),'ok');$('#f-id').value='';await loadState()}catch(x){alertMsg(x.message)}}

async function loadQueue(){try{const r=await api('GET','/api/queue');Q=r.rows;S.minutes=r.minutes;clock()}catch(x){Q=[]}
  const fill=(sel,vals,all)=>{const keep=sel.value;sel.textContent='';sel.append(el('option',{value:'',text:all}));for(const v of vals)sel.append(el('option',{text:v}));sel.value=keep};
  fill($('#flt-owner'),[...new Set(Q.map(r=>r.owner))].sort(),'all owners');fill($('#flt-unit'),[...new Set(Q.map(r=>r.unit).filter(Boolean))].sort(),'all units');drawList()}
function isDone(r){return !!r.reviewed}
function drawList(){const tier=$('#flt-tier').value,owner=$('#flt-owner').value,unit=$('#flt-unit').value,open=$('#flt-done').value==='open';
  const rows=Q.filter(r=>(!tier||r.tier===tier)&&(!owner||r.owner===owner)&&(!unit||r.unit===unit)&&(!open||!isDone(r)));
  const box=$('#list');box.textContent='';const c={red:0,amber:0,green:0};for(const r of Q)if(!isDone(r))c[r.tier]=(c[r.tier]||0)+1;
  const cn=$('#counts');cn.textContent='';cn.append('To check: ',el('span',{class:'pill red',text:c.red+' red'}),' ',el('span',{class:'pill amber',text:c.amber+' amber'}),' ',el('span',{class:'pill green',text:c.green+' green'}));
  if(!Q.length){box.append(el('p',{class:'mut',text:'Nothing to review yet. Add documents and build the map.'}));return}
  if(!rows.length)box.append(el('p',{class:'mut',text:'Nothing matches these filters.'}));
  for(const r of rows){const d=el('div',{class:'item'+(current&&current.item===r.item?' sel':'')+(isDone(r)?' done':''),onclick:()=>pick(r)},
    el('div',{},el('span',{class:'pill '+r.tier,text:r.tier}),' ',el('b',{text:label(r)}),' ',el('span',{class:'mut',text:r.kind+(r.spot_check?' · spot check':'')+(r.safety?' · safety':'')})),
    el('div',{class:'why',text:r.why}),el('div',{class:'mut',text:r.owner+(r.unit?' · '+r.plant+'/'+r.unit:'')+(isDone(r)?' · '+r.reviewed.decision+' by '+r.reviewed.by:'')}));box.append(d)}}
function label(r){return (r.detail&&r.detail.tag)||r.item.split('/').pop()}
function leave(){if(current&&openedAt){const s=(Date.now()-openedAt)/1000;if(s>1)api('POST','/api/timing',{item:current.item,tier:current.tier,kind:current.kind,seconds:s,by:WB.who()}).catch(()=>{})}}
function pick(r){leave();current=r;openedAt=Date.now();evidencePath='';drawList();drawDetail(r)}
function drawDetail(r){const box=$('#detail');box.textContent='';const d=r.detail||{};
  box.append(el('h2',{},el('span',{class:'pill '+r.tier,text:r.tier}),' ',label(r),d.name?' — '+d.name:''),el('p',{text:r.why}),
    el('p',{class:'mut',text:'Owner: '+r.owner+' · '+r.kind+' · '+r.item}));
  if(r.note)box.append(el('div',{class:'note',text:r.note}));
  if(d.appearances&&d.appearances.length){box.append(el('h3',{text:'Where it is drawn'}));
    for(const a of d.appearances){box.append(el('div',{class:'side',text:'Sheet '+(a.sheet||'')+' rev '+(a.revision||'')+(a.zone?' zone '+a.zone:'')}));
      if(S.have.pymupdf&&S.files.some(f=>f.kind==='pid_pdf'&&f.id===a.sheet&&f.page))box.append(el('img',{class:'crop',alt:'drawing page',src:'/api/crop?'+qs({sheet:a.sheet,box:(a.box||[]).join(',')})}))}}
  if(r.conflict){box.append(el('h3',{text:'What the records say'}));
    for(const s of r.conflict.sides)box.append(el('div',{class:'side'},el('b',{text:s.says}),el('div',{class:'mut',text:[s.document,s.revision&&'rev '+s.revision,s.locator].filter(Boolean).join(' · ')})));
    for(const h of r.conflict.history||[])box.append(el('div',{class:'mut',text:'Earlier: '+(h.ruling||h.status)+' by '+h.by+' on '+h.on+': '+(h.note||'')}))}
  if(d.attributes&&d.attributes.length){box.append(el('h3',{text:'Recorded values'}));const t=el('table',{});
    for(const a of d.attributes)t.append(el('tr',{},el('td',{text:a.name}),el('td',{},el('b',{text:String(a.value)})),el('td',{class:'mut',text:[a.document,a.locator].filter(Boolean).join(' · ')})));box.append(t)}
  if(r.image)box.append(el('img',{class:'crop',alt:'evidence',src:'/files/'+r.image}));
  if(r.fields){box.append(el('h3',{text:'Read from the photo (check each)'}));const t=el('table',{});for(const f of r.fields)t.append(el('tr',{},el('td',{text:f.field}),el('td',{},el('b',{text:f.value})),el('td',{class:'mut',text:f.note||''})));box.append(t)}
  box.append(el('h3',{text:'Your decision'}));const form=el('div',{});box.append(form);
  const reason=el('textarea',{placeholder:'Reason (required): what you checked and why this is right'});
  const ev=el('input',{type:'file'}),evNote=el('input',{size:40,placeholder:'or type the reading and where it is (e.g. nameplate on pump casing)'}),out=el('div',{});
  let choice,src,val,auth;
  if(r.options){choice=el('select',{},...r.options.map(o=>el('option',{value:o.value,text:o.label})));val=el('input',{size:22,placeholder:r.value_hint||'value'});
    form.append(el('label',{text:'Decision'}),choice,' ',r.value_hint?val:'')}
  else if(r.conflict){choice=el('select',{},...[['accept_source','One record is right'],['accept_value','The right value is…'],['no_conflict','These do not actually disagree'],['authority_override','Override the usual authority'],['defer','Defer: disputed, needs someone else']].map(([v,t])=>el('option',{value:v,text:t})));
    src=el('select',{},...r.conflict.sides.filter(s=>s.document).map(s=>el('option',{value:s.document,text:s.document+': '+s.says})));val=el('input',{size:22,placeholder:'value'});
    auth=el('select',{},...[['person','I decided from the records'],['record','A record settles it'],['field','Verified in the field']].map(([v,t])=>el('option',{value:v,text:t})));
    form.append(el('div',{class:'row'},el('div',{},el('label',{text:'Ruling'}),choice),el('div',{},el('label',{text:'Which record'}),src),el('div',{},el('label',{text:'Value'}),val),el('div',{},el('label',{text:'Basis'}),auth)));
    const sync=()=>{src.parentElement.style.display=choice.value==='accept_source'?'':'none';val.parentElement.style.display=choice.value==='accept_value'?'':'none'};choice.onchange=sync;sync()}
  else{choice=el('select',{},...[['confirm','Checked: correct as shown'],['correct','Wrong: the record needs correcting'],['defer','Defer: needs someone else']].map(([v,t])=>el('option',{value:v,text:t})));form.append(el('label',{text:'Decision'}),choice)}
  form.append(el('label',{text:'Reason'}),reason,el('label',{text:'Evidence (required for a field verification)'}),ev,' ',evNote,el('div',{style:'margin-top:10px'},
    el('button',{class:'act',text:'Save decision',onclick:async e=>{e.target.disabled=true;try{
      let evidence=evNote.value.trim();if(ev.files[0]){const up=await api('PUT','/api/evidence?'+qs({name:ev.files[0].name}),undefined,ev.files[0]);evidence=(evidence?evidence+' ':'')+up.path}
      const body={item:r.item,by:WB.who(),reason:reason.value,evidence,seconds:(Date.now()-openedAt)/1000,opened_at:new Date(openedAt).toISOString()};
      if(r.options){body.decision=choice.value;body.value=val.value.trim()}
      else if(r.conflict){body.ruling=choice.value;body.chosen_source=src.value;body.chosen_value=val.value.trim();body.authority=auth.value}else body.decision=choice.value;
      await api('POST','/api/rule',body);openedAt=0;current=null;await loadState();await loadQueue();$('#detail').textContent='';$('#detail').append(el('p',{class:'ok',text:'Saved. Pick the next item.'}))
    }catch(x){msg(out,x.message,'err')}e.target.disabled=false}}),out))}

async function ask(item){const out=$('#ask-out');out.hidden=false;try{const a=await api('GET','/api/ask?'+qs({kind:$('#ask-kind').value,item}));out.textContent=JSON.stringify(a,null,1)}catch(x){out.textContent=x.message}}

function init(){
  for(const[id,title]of TABS)$('#nav').append(el('button',{'data-tab':id,text:title,onclick:()=>show(id)}));
  $('#who').value=localStorage.getItem('wb-who')||'';$('#who').onchange=()=>localStorage.setItem('wb-who',$('#who').value.trim());
  $('#kind').onchange=needs;$('#file').onchange=e=>{if(e.target.files[0])upload(e.target.files[0]);e.target.value=''};
  const drop=$('#drop');drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};drop.ondragleave=()=>drop.classList.remove('over');
  drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');if(e.dataTransfer.files[0])upload(e.dataTransfer.files[0])};
  $('#build').onclick=async e=>{e.target.disabled=true;$('#build-msg').textContent='Building…';try{await api('POST','/api/build',{})}catch(x){}await loadState();e.target.disabled=false};
  for(const id of['flt-tier','flt-owner','flt-unit','flt-done'])$('#'+id).onchange=drawList;
  $('#ask-go').onclick=async()=>{const q=$('#ask-q').value.trim(),box=$('#ask-hits');box.textContent='';if(!q)return;
    const hits=await api('GET','/api/search?'+qs({q}));if(!hits.length){box.append(el('p',{class:'mut',text:'No item on the map matches that.'}));return}
    if(hits.length===1)return ask(hits[0].id);for(const h of hits)box.append(el('div',{},el('a',{href:'#',text:h.id,onclick:e=>{e.preventDefault();ask(h.id)}}),' ',el('span',{class:'mut',text:h.kind+(h.name?' · '+h.name:'')})))};
  $('#explorer').onclick=async e=>{e.target.disabled=true;const box=$('#explorer-box');box.textContent='';try{const r=await api('POST','/api/explorer',{});box.append(el('p',{},el('a',{href:'/files/'+r.path,target:'_blank',text:'Open in a new tab'})),el('iframe',{src:'/files/'+r.path,title:'Map explorer'}))}catch(x){box.append(el('p',{class:'err',text:x.message}))}e.target.disabled=false};
  $('#export').onclick=async e=>{e.target.disabled=true;const box=$('#export-out');box.textContent='';try{const r=await api('POST','/api/export',{});
    const ul=el('ul',{});for(const f of r.written)ul.append(el('li',{},el('a',{href:'/files/'+f+'?download=1',text:f})));box.append(el('p',{class:'ok',text:'Written to the project folder:'}),ul);
    for(const u of r.unavailable)box.append(el('p',{class:'mut',text:'Not available: '+u}))}catch(x){box.append(el('p',{class:'err',text:x.message}))}e.target.disabled=false};
  window.addEventListener('beforeunload',leave);
  loadState().then(()=>show(S.built?'review':'add'))}
init();
"""


def render(tabs=()):
    extra = "".join(f'<section id="tab-{t["id"]}">{t["html"]}</section>' for t in tabs)
    return PAGE.replace("__TABS__", extra)


def script(tabs=()):
    head = "const EXTRA_TABS=" + json.dumps([[t["id"], t["title"]] for t in tabs]) + ";\n"
    return head + SCRIPT + "\n" + "\n".join(t.get("script") or "" for t in tabs)
