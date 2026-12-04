"""The workbench's one page: HTML, style and script as strings (served by workbench.py; no network, no build step).

The page follows the job front to end, one step per screen: Add, Review, Ask, Export. Each screen has one main
action and a way on to the next step. Everything read from documents is put on the page as text, never as markup.
"""
import json

STYLE = """
:root{--bg:#fbfbfd;--card:#fff;--fg:#1d1d1f;--mut:#6e6e73;--line:#e3e3e8;--soft:#f5f5f7;--acc:#0071e3;
--red:#d70015;--amber:#b25000;--green:#248a3d;--r:14px}
@media (prefers-color-scheme:dark){:root{--bg:#000;--card:#1c1c1e;--fg:#f5f5f7;--mut:#98989d;--line:#38383a;--soft:#2c2c2e;
--acc:#2997ff;--red:#ff453a;--amber:#ff9f0a;--green:#30d158}}
*{box-sizing:border-box}html{color-scheme:light dark}
body{margin:0;font:15px/1.5 -apple-system,BlinkMacSystemFont,"SF Pro Text","Segoe UI",Helvetica,Arial,sans-serif;background:var(--bg);
color:var(--fg);-webkit-font-smoothing:antialiased}
header{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 86%,transparent);backdrop-filter:saturate(180%) blur(16px);
border-bottom:1px solid var(--line);padding:12px 24px;display:flex;align-items:center;gap:24px}
header h1{font-size:15px;font-weight:600;margin:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:30vw}
nav{display:flex;gap:2px;margin:0 auto;background:var(--soft);padding:3px;border-radius:10px}
nav button{border:0;background:none;color:var(--mut);padding:6px 16px;border-radius:8px;cursor:pointer;font:inherit;font-size:13px;font-weight:500}
nav button .n{opacity:.55;margin-right:6px}nav button.on{background:var(--card);color:var(--fg);box-shadow:0 1px 3px rgba(0,0,0,.12)}
.who{display:flex;align-items:center;gap:8px;color:var(--mut);font-size:13px}
.who input{border:0;background:none;text-align:right;color:var(--fg);font:inherit;width:150px;padding:4px 0;border-bottom:1px solid transparent}
.who input:focus{outline:none;border-bottom-color:var(--acc)}
main{max-width:1080px;margin:0 auto;padding:40px 24px 96px}section{display:none}section.on{display:block}
.hero{text-align:center;margin:8px 0 32px}.hero h2{font-size:32px;font-weight:600;letter-spacing:-.02em;margin:0 0 6px}
.hero p{color:var(--mut);margin:0 auto;max-width:560px;font-size:16px}
h3{font-size:12px;font-weight:600;color:var(--mut);text-transform:uppercase;letter-spacing:.06em;margin:28px 0 10px}
.card{background:var(--card);border:1px solid var(--line);border-radius:var(--r);padding:20px}
.narrow{max-width:720px;margin-left:auto;margin-right:auto}
input,select,textarea{font:inherit;color:var(--fg);background:var(--card);border:1px solid var(--line);border-radius:9px;padding:8px 10px;max-width:100%}
input:focus,select:focus,textarea:focus{outline:2px solid color-mix(in srgb,var(--acc) 40%,transparent);border-color:var(--acc)}
textarea{width:100%;min-height:72px;resize:vertical}label{display:block;font-size:12px;color:var(--mut);margin:0 0 4px}
button{font:inherit}button.act{background:var(--acc);color:#fff;border:0;border-radius:980px;padding:9px 22px;cursor:pointer;font-weight:500}
button.plain{background:none;border:0;color:var(--acc);cursor:pointer;padding:6px 4px}
button.chip{background:var(--soft);border:1px solid transparent;color:var(--fg);border-radius:980px;padding:7px 16px;cursor:pointer}
button.chip.on{background:var(--fg);color:var(--bg)}button:disabled{opacity:.4;cursor:default}
.row{display:flex;gap:12px;flex-wrap:wrap;align-items:flex-end}.grow{flex:1}.mut{color:var(--mut)}.small{font-size:13px}
.err{color:var(--red)}.ok{color:var(--green)}.center{text-align:center}
.drop{border:1.5px dashed var(--line);border-radius:var(--r);padding:44px 20px;text-align:center;color:var(--mut);background:var(--card);cursor:pointer;transition:.15s}
.drop strong{display:block;color:var(--fg);font-size:17px;font-weight:600;margin-bottom:4px}.drop.over{border-color:var(--acc);background:color-mix(in srgb,var(--acc) 6%,var(--card))}
.pending{margin-top:12px;display:grid;gap:10px}.pending .card{padding:14px 16px}
.lines>div{display:flex;gap:12px;align-items:center;padding:11px 0;border-bottom:1px solid var(--line)}.lines>div:last-child{border:0}
.dot{width:8px;height:8px;border-radius:50%;display:inline-block;flex:none}.dot.red{background:var(--red)}.dot.amber{background:var(--amber)}.dot.green{background:var(--green)}
.status{display:flex;gap:20px;justify-content:center;align-items:center;margin:24px 0;color:var(--mut);font-size:14px;flex-wrap:wrap}
.status b{color:var(--fg);font-weight:600}.status span{display:inline-flex;gap:7px;align-items:center}
.next{display:flex;justify-content:center;margin-top:32px}
.split{display:grid;grid-template-columns:340px 1fr;gap:20px;align-items:start}@media(max-width:860px){.split{grid-template-columns:1fr}}
.list{padding:6px;max-height:calc(100vh - 230px);overflow:auto;position:sticky;top:76px}
.item{padding:10px 12px;border-radius:10px;cursor:pointer;display:flex;gap:10px;align-items:baseline}
.item:hover{background:var(--soft)}.item.sel{background:color-mix(in srgb,var(--acc) 12%,var(--card))}.item.done{opacity:.45}
.item .t{font-weight:600}.item .k{color:var(--mut);font-size:12.5px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.item>div{min-width:0}.filters{display:flex;gap:6px;justify-content:center;margin-bottom:20px;flex-wrap:wrap}
.detail h2{font-size:24px;font-weight:600;letter-spacing:-.01em;margin:0 0 4px}.detail .why{font-size:16px;margin:10px 0 0}
.sides{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}
.side{border:1px solid var(--line);border-radius:12px;padding:14px;overflow-wrap:anywhere;cursor:pointer;background:var(--card)}
.side.on{border-color:var(--acc);box-shadow:0 0 0 3px color-mix(in srgb,var(--acc) 18%,transparent)}.side b{font-size:17px;display:block}
.choices{display:flex;gap:8px;flex-wrap:wrap}table{border-collapse:collapse;width:100%}td{padding:7px 0;border-bottom:1px solid var(--line);vertical-align:top}
td+td{padding-left:16px}tr:last-child td{border:0}.note{background:var(--soft);border-radius:10px;padding:10px 14px;margin:12px 0;font-size:14px}
img.crop{max-width:100%;border-radius:10px;border:1px solid var(--line);margin-top:8px}
iframe{width:100%;height:72vh;border:1px solid var(--line);border-radius:var(--r);background:#fff;margin-top:16px}
pre{font:13px/1.5 ui-monospace,SFMono-Regular,Consolas,monospace;background:var(--soft);padding:14px;border-radius:10px;overflow:auto;white-space:pre-wrap;margin:10px 0 0}
a{color:var(--acc);text-decoration:none}a:hover{text-decoration:underline}[hidden]{display:none!important}
"""

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Workbench</title><link rel="stylesheet" href="/app.css"></head><body>
<header><h1 id="title">Workbench</h1><nav id="nav"></nav>
<div class="who"><span id="clock"></span><input id="who" placeholder="Your name or role" aria-label="Reviewer"></div></header>
<main>
<section id="tab-add">
 <div class="hero"><h2>Add your documents</h2><p>P&amp;ID sheets, the maintenance equipment export, datasheets. They stay in the project folder on this machine.</p></div>
 <div class="narrow">
  <div class="drop" id="drop"><strong>Drop files here</strong>or click to choose<input type="file" id="file" multiple hidden></div>
  <div class="pending" id="pending"></div><div id="add-msg" class="center small" style="margin-top:10px"></div>
  <div id="files-wrap" hidden><h3>In this project</h3><div class="card lines" id="files"></div></div>
  <div class="status" id="build-msg"></div>
  <div class="next"><button class="act" id="to-review" hidden>Review</button></div>
 </div>
</section>
<section id="tab-review">
 <div class="hero" id="review-hero"><h2>Review</h2><p id="review-sub"></p></div>
 <div class="filters" id="filters"></div>
 <div class="split"><div class="card list" id="list"></div><div class="card detail" id="detail"></div></div>
</section>
<section id="tab-ask">
 <div class="hero"><h2>Ask the map</h2><p>Look up a tag and see what every record says about it, with the source.</p></div>
 <div class="narrow">
  <div class="row"><input id="ask-q" class="grow" placeholder="Tag or name, for example P-101" aria-label="Tag or name"><select id="ask-kind" aria-label="Question"></select><button class="act" id="ask-go">Ask</button></div>
  <div id="ask-hits" style="margin-top:12px"></div><pre id="ask-out" hidden></pre>
  <h3>Explore</h3><p class="mut small">The offline explorer for this build: facts, sources and disagreements for every item.</p>
  <button class="plain" id="explorer">Open the explorer</button>
  <h3>For an assistant or agent</h3><p class="mut small">Read-only. An agent on this machine can ask the built map with this command. It cannot change a record or a ruling.</p>
  <pre id="agent"></pre><p class="mut small" id="mcp"></p>
  <div class="next"><button class="act" id="to-export">Export</button></div>
 </div><div id="explorer-box"></div>
</section>
<section id="tab-export">
 <div class="hero"><h2>Export</h2><p>The equipment list, instrument list, review list and rulings as CSV and one Excel workbook, and the map as JSON.</p></div>
 <div class="narrow center"><button class="act" id="export">Write the files</button><div id="export-out" style="text-align:left;margin-top:20px"></div></div>
</section>
__TABS__
</main><script src="/app.js"></script></body></html>
"""

SCRIPT = r"""
const $ = s => document.querySelector(s);
function el(tag, props, ...kids){const e=document.createElement(tag);for(const[k,v]of Object.entries(props||{})){
  if(k==='class')e.className=v;else if(k==='text')e.textContent=v;else if(k.startsWith('on'))e.addEventListener(k.slice(2),v);
  else if(v!==undefined&&v!==null&&v!==false)e.setAttribute(k,v===true?'':v)}
  for(const k of kids.flat()){if(k===null||k===undefined||k===false||k==='')continue;e.append(k.nodeType?k:document.createTextNode(String(k)))}return e}
async function api(method, url, body, raw){
  const opt={method,headers:{}};if(method!=='GET')opt.headers['X-Workbench']='1';
  if(raw!==undefined){opt.body=raw}else if(body!==undefined){opt.body=JSON.stringify(body);opt.headers['Content-Type']='application/json'}
  const r=await fetch(url,opt);const j=await r.json().catch(()=>({error:'bad reply'}));
  if(!r.ok)throw new Error(j.error||('HTTP '+r.status));return j}
const qs = o => Object.entries(o).filter(([,v])=>v!==''&&v!==undefined&&v!==null).map(([k,v])=>encodeURIComponent(k)+'='+encodeURIComponent(v)).join('&');
let S=null, Q=[], current=null, openedAt=0, filter='open';
const TABS=[['add','Add'],['review','Review'],['ask','Ask'],['export','Export'],...EXTRA_TABS];
const WORD={red:'conflicts',amber:'to check',green:'matches'};
const WB={api,el,$,qs,reload:()=>loadState(),who:()=>$('#who').value.trim(),state:()=>S,refreshQueue:()=>loadQueue(),show:t=>show(t)};
window.WB=WB;

function show(tab){leave();for(const[id]of TABS)$('#tab-'+id).classList.toggle('on',id===tab);
  for(const b of $('#nav').children)b.classList.toggle('on',b.dataset.tab===tab);window.scrollTo(0,0);
  if(tab==='review')loadQueue();document.dispatchEvent(new CustomEvent('wb-tab',{detail:tab}))}
function say(node, text, cls){node.textContent='';if(text)node.append(el('span',{class:cls||'',text}))}

async function loadState(){
  S=await api('GET','/api/state');$('#title').textContent=S.site.name;document.title=S.site.name+' · Workbench';
  files();status();
  $('#agent').textContent=S.agent.command;
  $('#mcp').textContent=S.have.mcp?'The optional MCP package is installed; docs/WORKBENCH.md shows how to serve this map to an MCP client.':'An MCP server is optional and its package is not installed here. The command above works without it.';
  const ak=$('#ask-kind');if(!ak.children.length)for(const q of S.question_kinds)ak.append(el('option',{text:q}));clock()}
function clock(){const m=S.minutes;$('#clock').textContent=m.minutes_per_100===null?'':m.minutes_per_100+' min per 100';$('#clock').title='Review minutes per 100 items decided ('+m.items_decided+' so far)'}
function status(){const b=S.last_build,m=$('#build-msg');m.textContent='';$('#to-review').hidden=!(b&&b.ok);
  if(!b){return}
  if(!b.ok){m.append(el('span',{class:'err',text:'The map could not be built: '+b.error}));return}
  m.append(el('span',{},el('b',{text:b.nodes}),'items on the map'));
  for(const t of['red','amber','green'])m.append(el('span',{},el('i',{class:'dot '+t}),el('b',{text:b.tiers[t]}),WORD[t]));
  for(const r of b.reopened||[])m.append(el('div',{class:'note',text:'Reopened: '+r}))}
function files(){const box=$('#files');box.textContent='';$('#files-wrap').hidden=!S.files.length;
  for(const f of S.files){const d=S.doc_kinds[f.kind]||{label:f.kind};let action='';
    if(f.kind==='pid_pdf'){const pg=el('input',{size:3,value:f.page||1,title:'Page number in the PDF','aria-label':'page'});
      action=el('span',{class:'small mut'},'page ',pg,' ',el('button',{class:'plain',text:f.page?'Read again':'Read tags',disabled:!S.have.pymupdf,onclick:async e=>{
        e.target.disabled=true;try{await api('POST','/api/read',{sheet:f.id,page:Number(pg.value)});await build()}catch(x){say($('#add-msg'),x.message,'err')}e.target.disabled=false}}))}
    box.append(el('div',{},el('div',{class:'grow'},el('div',{},el('a',{href:'/files/'+f.original,target:'_blank',text:f.id||f.name})),
      el('div',{class:'small mut',text:[d.label,f.rev&&'rev '+f.rev,[f.plant,f.unit].filter(Boolean).join('/'),f.status||f.reader].filter(Boolean).join(' · ')})),action))}
  if(S.files.some(f=>f.kind==='pid_pdf')&&!S.have.pymupdf)box.append(el('div',{class:'small mut',text:'PyMuPDF is not installed, so PDF pages cannot be read here (requirements-render.txt).'}))}
async function build(){say($('#build-msg'),'Building the map…','mut');try{await api('POST','/api/build',{})}catch(x){}await loadState()}

function guess(name){const n=name.toLowerCase();if(n.endsWith('.pdf'))return /p.?&?.?id|dwg|drawing|sheet/.test(n)?'pid_pdf':'document';
  if(n.endsWith('.json'))return 'sheet_read';if(/maint|equip|cmms|asset/.test(n))return 'maintenance_export';if(/instr/.test(n))return 'instrument_index';
  if(/loop/.test(n))return 'loop_list';if(/data.?sheet/.test(n))return 'datasheet';if(/\.(jpe?g|png|webp)$/.test(n)&&S.doc_kinds.nameplate_photo)return 'nameplate_photo';
  return /\.(csv|xlsx)$/.test(n)?'datasheet':'document'}
function stage(file){const kind=el('select',{'aria-label':'What is it?'});for(const[id,d]of Object.entries(S.doc_kinds))kind.append(el('option',{value:id,text:d.label}));kind.value=guess(file.name);
  const f={id:el('input',{size:14,placeholder:'Id',value:file.name.replace(/\.[^.]+$/,'').replace(/[^A-Za-z0-9._-]+/g,'-')}),rev:el('input',{size:9,placeholder:'Revision'}),
    plant:el('input',{size:7,placeholder:'Plant',value:(S.plants[0]||{}).id||''}),unit:el('input',{size:7,placeholder:'Unit'}),register:el('select',{},...S.registers.map(r=>el('option',{text:r})))};
  const out=el('div',{class:'small err'});
  const sync=()=>{const need=(S.doc_kinds[kind.value]||{}).needs||[];for(const[k,i]of Object.entries(f))i.hidden=!(need.includes(k)||(k==='plant'||k==='unit')&&['maintenance_export','instrument_index','datasheet','record','document'].includes(kind.value)&&false)};
  kind.onchange=sync;sync();
  const card=el('div',{class:'card'},el('div',{class:'row'},el('div',{class:'grow'},el('b',{text:file.name})),kind,f.id,f.rev,f.plant,f.unit,f.register,
    el('button',{class:'act',text:'Add',onclick:async e=>{e.target.disabled=true;const q={kind:kind.value,name:file.name};for(const[k,i]of Object.entries(f))if(!i.hidden)q[k]=i.value.trim();
      try{await api('PUT','/api/upload?'+qs(q),undefined,file);card.remove();say($('#add-msg'),'');await build()}catch(x){out.textContent=x.message;e.target.disabled=false}}}),
    el('button',{class:'plain',text:'Remove',onclick:()=>card.remove()})),out);
  $('#pending').append(card)}

async function loadQueue(){try{const r=await api('GET','/api/queue');Q=r.rows;S.minutes=r.minutes;clock()}catch(x){Q=[]}drawList();if(!current)next()}
const isDone=r=>!!r.reviewed, label=r=>(r.detail&&r.detail.tag)||r.item.split('/').pop();
function rows(){return Q.filter(r=>filter==='all'||(filter==='open'?!isDone(r):r.tier===filter&&!isDone(r)))}
function drawList(){const open=Q.filter(r=>!isDone(r)),c={red:0,amber:0,green:0};for(const r of open)c[r.tier]++;
  $('#review-sub').textContent=!Q.length?'Nothing to review yet. Add documents first.':open.length?open.length+' left to check. Conflicts first, then items to check, then a sample of the matches.':'Everything on the list has been checked.';
  const fl=$('#filters');fl.textContent='';if(Q.length)for(const[id,text]of[['open','To do '+open.length],['red',c.red+(c.red===1?' conflict':' conflicts')],['amber',c.amber+' to check'],['green',c.green+' matches'],['all','All '+Q.length]])
    fl.append(el('button',{class:'chip'+(filter===id?' on':''),text,onclick:()=>{filter=id;drawList()}}));
  const box=$('#list');box.textContent='';box.parentElement.hidden=!Q.length;
  for(const r of rows())box.append(el('div',{class:'item'+(current&&current.item===r.item&&current.why_sha===r.why_sha?' sel':'')+(isDone(r)?' done':''),onclick:()=>pick(r)},el('i',{class:'dot '+r.tier}),
    el('div',{},el('div',{class:'t',text:label(r)}),el('div',{class:'k',text:r.kind.replace(/^conflict: /,'').replace(/_/g,' ')+' · '+r.owner}))));
  if(Q.length&&!rows().length)box.append(el('div',{class:'mut small',style:'padding:14px',text:'Nothing here.'}))}
function leave(){if(current&&openedAt){const s=(Date.now()-openedAt)/1000;if(s>1)api('POST','/api/timing',{item:current.item,tier:current.tier,kind:current.kind,seconds:s,by:WB.who()}).catch(()=>{})}openedAt=0}
function pick(r){leave();current=r;openedAt=Date.now();drawList();drawDetail(r)}
function next(){const r=rows().find(x=>!isDone(x));if(r)pick(r);else{current=null;const d=$('#detail');d.textContent='';
  if(Q.length)d.append(el('div',{class:'center',style:'padding:48px 0'},el('h2',{text:'All done here'}),el('p',{class:'mut',text:'Nothing left in this view.'}),el('div',{class:'next'},el('button',{class:'act',text:'Ask the map',onclick:()=>show('ask')}))))}}
function drawDetail(r){const box=$('#detail');box.textContent='';const d=r.detail||{};
  box.append(el('div',{class:'small mut'},el('i',{class:'dot '+r.tier}),' ',r.kind.replace(/_/g,' ')+' · '+r.owner+(r.unit?' · '+r.plant+'/'+r.unit:'')+(r.safety?' · safety':'')+(r.spot_check?' · spot check':'')),
    el('h2',{text:label(r)+(d.name?' · '+d.name:'')}),el('p',{class:'why',text:r.why}));
  if(r.note)box.append(el('div',{class:'note',text:r.note}));
  if(r.image)box.append(el('img',{class:'crop',alt:'Photo',src:'/files/'+r.image}));
  let choice=null,chosenSource='';const pickers=[];
  const choose=(v,node,src)=>{choice=v;chosenSource=src||'';for(const p of pickers)p.classList.toggle('on',p===node);valueBox.hidden=!(v==='accept_value'||(r.options&&r.value_hint&&v==='__value'))};
  if(r.conflict){box.append(el('h3',{text:'What the records say'}));const sides=el('div',{class:'sides'});
    for(const s of r.conflict.sides){const n=el('div',{class:'side',title:s.document?'Choose this record':''},el('b',{text:s.says}),el('div',{class:'small mut',text:[s.document,s.revision&&'rev '+s.revision,s.locator].filter(Boolean).join(' · ')}));
      if(s.document){n.onclick=()=>choose('accept_source',n,s.document);pickers.push(n)}sides.append(n)}box.append(sides);
    for(const h of r.conflict.history||[])box.append(el('div',{class:'small mut',text:'Earlier: '+(h.ruling||h.status).replace(/_/g,' ')+' by '+h.by+' on '+h.on+'. '+(h.note||'')}))}
  if(r.fields){box.append(el('h3',{text:'What was read'}));const t=el('table',{});for(const f of r.fields)t.append(el('tr',{},el('td',{class:'mut',text:f.field}),el('td',{},el('b',{text:f.value})),el('td',{class:'small mut',text:f.note||''})));box.append(t)}
  if(d.appearances&&d.appearances.length){box.append(el('h3',{text:'On the drawing'}));
    for(const a of d.appearances){box.append(el('div',{text:'Sheet '+(a.sheet||'')+(a.revision?' rev '+a.revision:'')+(a.zone?', zone '+a.zone:'')}));
      if(S.have.pymupdf&&S.files.some(f=>f.kind==='pid_pdf'&&f.id===a.sheet&&f.page))box.append(el('img',{class:'crop',alt:'Drawing',loading:'lazy',src:'/api/crop?'+qs({sheet:a.sheet,box:(a.box||[]).join(',')})}))}}
  if(d.attributes&&d.attributes.length){box.append(el('h3',{text:'Recorded values'}));const t=el('table',{});
    for(const a of d.attributes)t.append(el('tr',{},el('td',{class:'mut',text:a.name.replace(/_/g,' ')}),el('td',{},el('b',{text:String(a.value)})),el('td',{class:'small mut',text:[a.document,a.locator].filter(Boolean).join(' · ')})));box.append(t)}
  box.append(el('h3',{text:r.conflict?'Or':'Your call'}));const ch=el('div',{class:'choices'});box.append(ch);
  const chip=(v,text)=>{const b=el('button',{class:'chip',text,onclick:()=>choose(v,b)});pickers.push(b);ch.append(b)};
  if(r.options){for(const o of r.options)chip(o.value,o.label);if(r.value_hint)chip('__value',r.value_hint)}
  else if(r.conflict){chip('accept_value','Another value is right');chip('no_conflict','Not a real conflict');chip('authority_override','Override the usual authority');chip('defer','Defer')}
  else{chip('confirm','Correct as shown');chip('correct','Needs correcting');chip('defer','Defer')}
  const value=el('input',{placeholder:r.value_hint||'The right value',style:'width:100%'}),valueBox=el('div',{hidden:true,style:'margin-top:12px'},value);box.append(valueBox);
  const reason=el('textarea',{placeholder:'Why? What you checked. The next person will read this.','aria-label':'Reason'});
  const field=el('input',{type:'checkbox',id:'field'}),ev=el('input',{type:'file'}),evNote=el('input',{class:'grow',placeholder:'or describe it: nameplate on the pump casing reads…'});
  const evBox=el('div',{hidden:true,class:'row',style:'margin-top:10px'},ev,evNote);field.onchange=()=>{evBox.hidden=!field.checked};
  const out=el('div',{class:'small err',style:'margin-top:8px'});
  box.append(el('div',{style:'margin-top:18px'},reason),el('label',{style:'margin-top:10px;display:flex;gap:8px;align-items:center;font-size:14px;color:var(--fg)'},field,'I checked this in the field'),evBox,
    el('div',{class:'row',style:'margin-top:20px;justify-content:space-between'},el('button',{class:'plain',text:'Skip',onclick:()=>{const i=rows().indexOf(r),n=rows()[i+1];leave();current=null;n?pick(n):next()}}),
      el('button',{class:'act',text:'Save and next',onclick:async e=>{if(!choice){out.textContent='Choose one of the options above.';return}
        if(!WB.who()){out.textContent='Enter your name or role at the top right first.';$('#who').focus();return}e.target.disabled=true;try{
        let evidence=field.checked?evNote.value.trim():'';if(field.checked&&ev.files[0]){const up=await api('PUT','/api/evidence?'+qs({name:ev.files[0].name}),undefined,ev.files[0]);evidence=(evidence?evidence+' ':'')+up.path}
        const body={item:r.item,why_sha:r.why_sha,by:WB.who(),reason:reason.value,evidence,seconds:(Date.now()-openedAt)/1000,opened_at:new Date(openedAt).toISOString()};
        if(r.options){body.decision=choice==='__value'?'value':choice;body.value=value.value.trim()}
        else if(r.conflict){body.ruling=choice;body.chosen_source=chosenSource;body.chosen_value=value.value.trim();body.authority=field.checked?'field':'person'}else body.decision=choice;
        await api('POST','/api/rule',body);openedAt=0;current=null;await loadState();await loadQueue()}catch(x){out.textContent=x.message;e.target.disabled=false}}})),out)}

async function ask(item){const out=$('#ask-out');out.hidden=false;try{const a=await api('GET','/api/ask?'+qs({kind:$('#ask-kind').value,item}));out.textContent=JSON.stringify(a,null,1)}catch(x){out.textContent=x.message}}

function init(){
  TABS.forEach(([id,title],i)=>$('#nav').append(el('button',{'data-tab':id,onclick:()=>show(id)},i<4?el('span',{class:'n',text:i+1}):'',title)));
  $('#who').value=localStorage.getItem('wb-who')||'';$('#who').onchange=()=>localStorage.setItem('wb-who',$('#who').value.trim());
  const drop=$('#drop'),file=$('#file');drop.onclick=()=>file.click();file.onchange=()=>{for(const f of file.files)stage(f);file.value=''};
  drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};drop.ondragleave=()=>drop.classList.remove('over');
  drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');for(const f of e.dataTransfer.files)stage(f)};
  $('#to-review').onclick=()=>show('review');$('#to-export').onclick=()=>show('export');
  $('#ask-q').onkeydown=e=>{if(e.key==='Enter')$('#ask-go').click()};
  $('#ask-go').onclick=async()=>{const q=$('#ask-q').value.trim(),box=$('#ask-hits');box.textContent='';$('#ask-out').hidden=true;if(!q)return;
    try{const hits=await api('GET','/api/search?'+qs({q}));if(!hits.length){box.append(el('p',{class:'mut',text:'No item on the map matches that.'}));return}
    if(hits.length===1)return ask(hits[0].id);for(const h of hits)box.append(el('div',{},el('a',{href:'#',text:h.tag||h.id,onclick:e=>{e.preventDefault();ask(h.id)}}),' ',el('span',{class:'small mut',text:h.kind+(h.name?' · '+h.name:'')})))}catch(x){box.append(el('p',{class:'err',text:x.message}))}};
  $('#explorer').onclick=async e=>{e.target.disabled=true;const box=$('#explorer-box');box.textContent='';try{const r=await api('POST','/api/explorer',{});box.append(el('iframe',{src:'/files/'+r.path,title:'Map explorer'}))}catch(x){box.append(el('p',{class:'err center',text:x.message}))}e.target.disabled=false};
  $('#export').onclick=async e=>{e.target.disabled=true;const box=$('#export-out');box.textContent='';try{const r=await api('POST','/api/export',{});
    const list=el('div',{class:'card lines'});for(const f of r.written)list.append(el('div',{},el('a',{class:'grow',href:'/files/'+f+'?download=1',text:f.split('/').pop()})));box.append(list);
    for(const u of r.unavailable)box.append(el('p',{class:'small mut',text:'Not available: '+u}))}catch(x){box.append(el('p',{class:'err',text:x.message}))}e.target.disabled=false};
  window.addEventListener('beforeunload',leave);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)leave();else if(current)openedAt=Date.now()});  // the clock runs only while the item is on screen
  loadState().then(()=>show(S.built?'review':'add'))}
init();
"""


def render(tabs=()):
    extra = "".join(f'<section id="tab-{t["id"]}">{t["html"]}</section>' for t in tabs)
    return PAGE.replace("__TABS__", extra)


def script(tabs=()):
    head = "'use strict';\nconst EXTRA_TABS=" + json.dumps([[t["id"], t["title"]] for t in tabs]) + ";\n"
    return head + SCRIPT + "\n" + "\n".join(t.get("script") or "" for t in tabs)
