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
.bar{position:sticky;top:64px;z-index:4;background:var(--fg);color:var(--bg);border-radius:12px;padding:10px 14px;display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:14px}
.bar button.chip{background:color-mix(in srgb,var(--bg) 16%,transparent);color:var(--bg)}.bar input{background:var(--bg);color:var(--fg);width:auto;flex:0 1 auto}.bar input.grow{min-width:220px;flex:1}.bar .plain{color:var(--bg);opacity:.8}
.toast{position:fixed;left:50%;bottom:28px;transform:translateX(-50%);background:var(--fg);color:var(--bg);padding:10px 18px;border-radius:980px;display:flex;gap:14px;align-items:center;z-index:9;box-shadow:0 6px 24px rgba(0,0,0,.25)}
.toast button{background:none;border:0;color:var(--bg);font-weight:600;cursor:pointer;text-decoration:underline}
.progress{height:4px;background:var(--soft);border-radius:4px;max-width:420px;margin:14px auto 0;overflow:hidden}.progress i{display:block;height:100%;background:var(--green);transition:width .3s}
.item input[type=checkbox]{margin:0 2px 0 0;flex:none;align-self:center}kbd{font:11px ui-monospace,Consolas,monospace;border:1px solid var(--line);border-radius:5px;padding:1px 5px;color:var(--mut)}
.field{display:flex;flex-direction:column}.field span{font-size:11px;color:var(--mut);margin-bottom:3px}
.welcome{max-width:420px;margin:12vh auto;text-align:center}.welcome input{width:100%;font-size:17px;padding:12px 14px;margin:18px 0 14px;text-align:center}
a{color:var(--acc);text-decoration:none}a:hover{text-decoration:underline}[hidden]{display:none!important}
"""

PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Workbench</title><link rel="stylesheet" href="/app.css"></head><body>
<header><h1 id="title">Workbench</h1><nav id="nav"></nav>
<div class="who"><span id="clock"></span><input id="who" placeholder="Your name or role" aria-label="Reviewer"></div></header>
<main>
<div class="welcome" id="welcome" hidden><h2 style="font-size:28px;font-weight:600;margin:0">Who is working on this?</h2>
 <p class="mut">Your name or role goes on every decision you record. You only enter it once.</p>
 <input id="who-first" placeholder="For example: J. Rivera, maintenance planner" aria-label="Your name or role"><button class="act" id="who-go">Continue</button></div>
<section id="tab-add">
 <div class="hero"><h2>Add your documents</h2><p>P&amp;ID sheets, the maintenance equipment export, datasheets. They stay in the project folder on this machine.</p></div>
 <div class="narrow">
  <div class="drop" id="drop"><strong>Drop files here</strong>or click to choose<input type="file" id="file" multiple hidden></div>
  <div class="pending" id="pending"></div>
  <div class="center" style="margin-top:12px"><button class="act" id="add-all" hidden>Add all</button></div>
  <div id="add-msg" class="center small" style="margin-top:10px"></div>
  <div id="files-wrap" hidden><h3>In this project</h3><div id="files-bar"></div><div class="card lines" id="files"></div></div>
  <div class="status" id="build-msg"></div>
  <div class="next"><button class="act" id="to-review" hidden>Review</button></div>
 </div>
</section>
<section id="tab-review">
 <div class="hero" id="review-hero"><h2>Review</h2><p id="review-sub"></p><div class="progress" id="progress" hidden><i></i></div></div>
 <div class="filters" id="filters"></div><div id="bulk"></div>
 <div class="split"><div class="card list" id="list"></div><div class="card detail" id="detail"></div></div>
 <p class="center small mut" style="margin-top:18px"><kbd>↑</kbd> <kbd>↓</kbd> move &nbsp; <kbd>1</kbd>–<kbd>9</kbd> choose &nbsp; <kbd>Ctrl</kbd>+<kbd>Enter</kbd> save &nbsp; <kbd>X</kbd> select for a bulk decision</p>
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
 <div class="narrow"><div class="center"><button class="act" id="export">Write the files</button></div><div id="export-out" style="margin-top:20px"></div>
  <h3>Sign off</h3><div class="card" id="signoff"></div>
  <h3>History</h3><p class="mut small">Every addition, decision, withdrawal and sign-off, newest first. It is also a sheet in the export.</p><div class="card lines small" id="history"></div></div>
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
let S=null, Q=[], current=null, openedAt=0, filter='open', picked=new Set(), filePicked=new Set(), hot={};
const TABS=[['add','Add'],['review','Review'],['ask','Ask'],['export','Export'],...EXTRA_TABS];
const WORD={red:'conflicts',amber:'to check',green:'matches'};
// the toolkit's own names for a row, said the way a person at a plant would say them
const PLAIN=[[/^conflict: asset_presence/,'On one record, missing from another'],[/^conflict: value_disagreement/,'Two records give different values'],
  [/^conflict: ambiguous_reference/,'A document names a tag that exists in two places'],[/^conflict: boundary/,'Two sheets disagree at a connection'],
  [/^conflict: loop_pairing/,'Loop parts do not pair up'],[/^conflict: unlisted_loop/,'A drawn loop is not on the loop list'],
  [/^conflict: superseded_basis/,'Based on an older revision'],[/^conflict: mention_not_in_register/,'Names a document that is not registered'],[/^conflict: /,'Records disagree'],
  [/^on the P&ID, not in/,'Drawn, but not on the list'],[/^possible mention/,'Is this an item or a reference?'],[/^duplicate tag/,'Same tag printed twice'],
  [/^mention/,'Tags named in a document'],[/^document text, not on the map/,'Tag-like text in a document'],[/^document text note/,'Part of a document could not be read'],[/^expected but missing/,'A required record is missing'],
  [/^(equipment|instrument|final_element|controller)$/,'Listed and found on the drawing'],[/^listed loop/,'Loop on the loop list']];
const plain=k=>{for(const[re,t]of PLAIN)if(re.test(k))return t;return k.replace(/_/g,' ')};
const WB={api,el,$,qs,reload:()=>loadState(),who:()=>$('#who').value.trim(),state:()=>S,refreshQueue:()=>loadQueue(),show:t=>show(t),toast:(t,u)=>toast(t,u)};
window.WB=WB;

function show(tab){leave();for(const[id]of TABS)$('#tab-'+id).classList.toggle('on',id===tab);
  for(const b of $('#nav').children)b.classList.toggle('on',b.dataset.tab===tab);window.scrollTo(0,0);
  if(tab==='review')loadQueue();if(tab==='export')loadState();document.dispatchEvent(new CustomEvent('wb-tab',{detail:tab}))}
const tabOn=()=>(TABS.find(([id])=>$('#tab-'+id).classList.contains('on'))||[])[0];
function say(node, text, cls){node.textContent='';if(text)node.append(el('span',{class:cls||'',text}))}
let toastTimer=null;
function toast(text, undo){const old=$('.toast');if(old)old.remove();clearTimeout(toastTimer);
  const t=el('div',{class:'toast',role:'status'},text,undo?el('button',{text:'Undo',onclick:async()=>{t.remove();try{await undo()}catch(x){toast(x.message)}}}):'');
  document.body.append(t);toastTimer=setTimeout(()=>t.remove(),undo?9000:4000)}
// a destructive button asks once, in place: no dialog to miss
function confirmButton(text, yes, cls){const b=el('button',{class:cls||'plain',text});let armed=false,t=null;
  b.onclick=async()=>{if(!armed){armed=true;b.textContent='Really? Click again';t=setTimeout(()=>{armed=false;b.textContent=text},3500);return}
    clearTimeout(t);b.disabled=true;try{await yes()}catch(x){toast(x.message)}b.disabled=false;armed=false;b.textContent=text};return b}

async function loadState(){
  S=await api('GET','/api/state');$('#title').textContent=S.site.name;document.title=S.site.name+' · Workbench';
  files();status();signoff();history();
  $('#agent').textContent=S.agent.command;
  $('#mcp').textContent=S.have.mcp?'The optional MCP package is installed; docs/WORKBENCH.md shows how to serve this map to an MCP client.':'An MCP server is optional and its package is not installed here. The command above works without it.';
  const ak=$('#ask-kind');if(!ak.children.length)for(const q of S.question_kinds)ak.append(el('option',{text:q.replace(/_/g,' '),value:q}));clock()}
function clock(){const m=S.minutes;$('#clock').textContent=m.minutes_per_100===null?'':m.minutes_per_100+' min per 100';$('#clock').title='Review minutes per 100 items decided ('+m.items_decided+' so far)'}
function status(){const b=S.last_build,m=$('#build-msg');m.textContent='';$('#to-review').hidden=!(b&&b.ok);
  if(!b){if(S.files.length)m.append(el('span',{text:'Add a P&ID sheet or a list to build the map.'}));return}
  if(!b.ok){m.append(el('span',{class:'err',text:'The map could not be built. '+b.error}));return}
  m.append(el('span',{},el('b',{text:b.nodes}),'items on the map'));
  for(const t of['red','amber','green'])m.append(el('span',{},el('i',{class:'dot '+t}),el('b',{text:b.tiers[t]}),WORD[t]));
  for(const r of b.reopened||[])m.append(el('div',{class:'note',text:'Reopened: '+r}))}

// ---- Add
function files(){const box=$('#files');box.textContent='';$('#files-wrap').hidden=!S.files.length;
  for(const k of[...filePicked])if(!S.files.some(f=>f.original===k))filePicked.delete(k);
  for(const f of S.files){const d=S.doc_kinds[f.kind]||{label:f.kind};let action='';
    if(f.kind==='pid_pdf'){const pg=el('input',{size:3,value:f.page||1,title:'Page number in the PDF','aria-label':'page'});
      action=el('span',{class:'small mut'},'page ',pg,' ',el('button',{class:'plain',text:f.page?'Read again':'Read tags',disabled:!S.have.pymupdf,onclick:async e=>{
        e.target.disabled=true;say($('#build-msg'),'Reading the sheet…','mut');try{await api('POST','/api/read',{sheet:f.id,page:Number(pg.value)});await build()}catch(x){say($('#add-msg'),x.message,'err');await loadState()}}}))}
    const cb=el('input',{type:'checkbox','aria-label':'Select '+(f.id||f.name)});cb.checked=filePicked.has(f.original);cb.onchange=()=>{cb.checked?filePicked.add(f.original):filePicked.delete(f.original);fileBar()};
    box.append(el('div',{},cb,el('div',{class:'grow'},el('div',{},el('a',{href:'/files/'+f.original,target:'_blank',text:f.id||f.name})),
      el('div',{class:'small mut',text:[d.label,f.rev&&'rev '+f.rev,[f.plant,f.unit].filter(Boolean).join('/'),f.status||f.reader].filter(Boolean).join(' · ')})),action))}
  if(S.files.some(f=>f.kind==='pid_pdf')&&!S.have.pymupdf)box.append(el('div',{class:'small mut',text:'PyMuPDF is not installed, so PDF pages cannot be read here (requirements-render.txt).'}));fileBar()}
function fileBar(){const bar=$('#files-bar');bar.textContent='';const n=filePicked.size;if(!n)return;if(!needName())return;
  const rev=el('input',{placeholder:'New revision',size:11}),plant=el('input',{placeholder:'Plant',size:7}),unit=el('input',{placeholder:'Unit',size:7}),gap=el('span',{class:'grow'});
  bar.append(el('div',{class:'bar'},el('b',{text:n+' selected'}),el('span',{class:'small',text:'Change to'}),rev,plant,unit,
    el('button',{class:'chip',text:'Save change',onclick:async()=>{try{await api('POST','/api/files/edit',{originals:[...filePicked],changes:{rev:rev.value,plant:plant.value,unit:unit.value},by:WB.who()});filePicked.clear();toast('Changed');await loadState()}catch(x){toast(x.message)}}}),
    gap,confirmButton('Remove',async()=>{const r=await api('POST','/api/files/remove',{originals:[...filePicked],by:WB.who()});filePicked.clear();toast(r.removed+' removed. The originals are kept in the project\'s removed folder.');await loadState()},'chip'),
    el('button',{class:'plain',text:'Clear',onclick:()=>{filePicked.clear();files()}})))}
async function build(){say($('#build-msg'),'Building the map…','mut');try{await api('POST','/api/build',{})}catch(x){}await loadState()}
function guess(name){const n=name.toLowerCase();if(/\.(jpe?g|png|webp)$/.test(n)&&S.doc_kinds.nameplate_photo)return 'nameplate_photo';
  if(n.endsWith('.pdf'))return /p.?&?.?id|dwg|drawing|sheet/.test(n)?'pid_pdf':'document';
  if(n.endsWith('.json'))return 'sheet_read';if(/maint|equip|cmms|asset/.test(n))return 'maintenance_export';if(/instr/.test(n))return 'instrument_index';
  if(/loop/.test(n))return 'loop_list';return /\.(csv|xlsx)$/.test(n)?'datasheet':'document'}
const staged=[];
function stage(file){const kind=el('select',{});for(const[id,d]of Object.entries(S.doc_kinds))kind.append(el('option',{value:id,text:d.label}));kind.value=guess(file.name);
  const f={id:el('input',{size:14,value:file.name.replace(/\.[^.]+$/,'').replace(/[^A-Za-z0-9._-]+/g,'-')}),rev:el('input',{size:9}),
    plant:el('input',{size:7,value:(S.plants[0]||{}).id||''}),unit:el('input',{size:7}),register:el('select',{},...S.registers.map(r=>el('option',{text:r})))};
  const LABEL={id:'Sheet or document number',rev:'Revision or date',plant:'Plant',unit:'Unit',register:'Which register'},wrap={};
  for(const[k,i]of Object.entries(f))wrap[k]=el('label',{class:'field'},el('span',{text:LABEL[k]}),i);
  const out=el('div',{class:'small err',style:'margin-top:6px'});
  const sync=()=>{const need=(S.doc_kinds[kind.value]||{}).needs||[];for(const k of Object.keys(f))wrap[k].hidden=!need.includes(k)};kind.onchange=sync;sync();
  const me={card:null,add:null};
  me.add=async()=>{const q={kind:kind.value,name:file.name,by:WB.who()};for(const[k,i]of Object.entries(f))if(!wrap[k].hidden)q[k]=i.value.trim();
    try{await api('PUT','/api/upload?'+qs(q),undefined,file);me.card.remove();staged.splice(staged.indexOf(me),1);addAll();return true}catch(x){out.textContent=x.message;return false}};
  me.card=el('div',{class:'card'},el('div',{style:'margin-bottom:10px'},el('b',{text:file.name})),el('div',{class:'row'},el('label',{class:'field'},el('span',{text:'What is it?'}),kind),wrap.id,wrap.rev,wrap.plant,wrap.unit,wrap.register,
    el('span',{class:'grow'}),el('button',{class:'plain',text:'Cancel',onclick:()=>{me.card.remove();staged.splice(staged.indexOf(me),1);addAll()}}),
    el('button',{class:'act',text:'Add',onclick:async e=>{e.target.disabled=true;if(await me.add())await build();else e.target.disabled=false}})),out);
  staged.push(me);$('#pending').append(me.card);addAll()}
function addAll(){$('#add-all').hidden=staged.length<2;$('#add-all').textContent='Add all '+staged.length}

// ---- Review
async function loadQueue(){try{const r=await api('GET','/api/queue');Q=r.rows;S.minutes=r.minutes;clock()}catch(x){Q=[]}
  const live=new Set(Q.map(key));for(const k of[...picked])if(!live.has(k))picked.delete(k);
  if(current)current=Q.find(r=>key(r)===key(current))||null;drawList();if(current)drawDetail(current);else next()}
const isDone=r=>!!r.reviewed, key=r=>r.item+'|'+r.why_sha, label=r=>(r.detail&&r.detail.tag)||r.item.split('/').pop();
function rows(){return Q.filter(r=>filter==='all'||(filter==='done'?isDone(r):filter==='open'?!isDone(r):r.tier===filter&&!isDone(r)))}
function drawList(){const open=Q.filter(r=>!isDone(r)),c={red:0,amber:0,green:0};for(const r of open)c[r.tier]++;const done=Q.length-open.length;
  $('#review-sub').textContent=!Q.length?'Nothing to review yet. Add documents first.':open.length?done+' of '+Q.length+' checked. Conflicts come first, then items to check, then the matches.':'All '+Q.length+' items are checked. Next: sign off and export.';
  $('#progress').hidden=!Q.length;$('#progress').firstChild.style.width=(Q.length?100*done/Q.length:0)+'%';
  const fl=$('#filters');fl.textContent='';if(Q.length)for(const[id,text]of[['open','To do '+open.length],['red',c.red+(c.red===1?' conflict':' conflicts')],['amber',c.amber+' to check'],['green',c.green+' matches'],['done','Checked '+done]])
    fl.append(el('button',{class:'chip'+(filter===id?' on':''),text,onclick:()=>{filter=id;picked.clear();current=null;drawList();next()}}));
  const box=$('#list');box.textContent='';box.parentElement.hidden=!Q.length;const shown=rows();
  if(shown.length>1&&filter!=='done'){const all=el('input',{type:'checkbox',id:'all'});all.checked=shown.every(r=>picked.has(key(r)));all.onchange=()=>{for(const r of shown)all.checked?picked.add(key(r)):picked.delete(key(r));drawList()};
    box.append(el('label',{class:'item small mut',for:'all',style:'cursor:pointer'},all,'Select all '+shown.length+' shown'))}
  for(const r of shown){const cb=filter==='done'?'':el('input',{type:'checkbox','aria-label':'Select '+label(r)});if(cb){cb.checked=picked.has(key(r));cb.onclick=e=>e.stopPropagation();cb.onchange=()=>{cb.checked?picked.add(key(r)):picked.delete(key(r));bulk()}}
    box.append(el('div',{class:'item'+(current&&key(current)===key(r)?' sel':''),onclick:()=>pick(r)},cb,el('i',{class:'dot '+r.tier}),
      el('div',{},el('div',{class:'t',text:label(r)}),el('div',{class:'k',text:plain(r.kind)+(isDone(r)?' · '+r.reviewed.decision+' by '+r.reviewed.by:'')}))))}
  if(Q.length&&!shown.length)box.append(el('div',{class:'mut small',style:'padding:14px',text:'Nothing here.'}));bulk()}
function bulk(){const bar=$('#bulk');bar.textContent='';const sel=Q.filter(r=>picked.has(key(r)));if(!sel.length)return;
  const conf=sel.filter(r=>r.conflict).length,ext=sel.filter(r=>r.options).length;let opts;
  if(ext)opts=null;else if(conf===sel.length)opts=[['ruling','no_conflict','Not a real conflict'],['ruling','defer','Defer']];
  else if(!conf)opts=[['decision','confirm','Correct as shown'],['decision','correct','Needs correcting'],['decision','defer','Defer']];else opts=null;
  const reason=el('input',{class:'grow',placeholder:'Reason for all of them (not needed for "correct as shown")','aria-label':'Reason'});
  const go=async(field,value)=>{if(!needName())return;const body={items:sel.map(r=>({item:r.item,why_sha:r.why_sha})),by:WB.who(),reason:reason.value,seconds:openedAt?(Date.now()-openedAt)/1000:0};body[field]=value;
    try{const r=await api('POST','/api/rule-many',body);picked.clear();openedAt=0;current=null;await loadState();await loadQueue();toast(r.decided+' saved',()=>undo(r.undo))}catch(x){toast(x.message)}};
  bar.append(el('div',{class:'bar'},el('b',{text:sel.length+' selected'}),opts?reason:el('span',{class:'grow',text:ext?'These need their own answers; decide them one at a time.':'Select conflicts or checks, not both, to decide them together.'}),
    ...(opts||[]).map(([f,v,t])=>el('button',{class:'chip',text:t,onclick:()=>go(f,v)})),el('button',{class:'plain',text:'Clear',onclick:()=>{picked.clear();drawList()}})))}
async function undo(u){await api('POST','/api/withdraw',{...u,by:WB.who(),reason:'Undone right after saving.'});await loadState();await loadQueue();toast('Undone')}
function leave(){if(current&&openedAt){const s=(Date.now()-openedAt)/1000;if(s>1)api('POST','/api/timing',{item:current.item,tier:current.tier,kind:current.kind,seconds:s,by:WB.who()}).catch(()=>{})}openedAt=0}
function pick(r){leave();current=r;openedAt=Date.now();drawList();drawDetail(r);const s=$('#list .sel');if(s)s.scrollIntoView({block:'nearest'})}
function step(d){const rs=rows();if(!rs.length)return;const i=current?rs.findIndex(r=>key(r)===key(current)):-1;const n=rs[Math.max(0,Math.min(rs.length-1,i+d))];if(n)pick(n)}
function next(){const r=rows().find(x=>filter==='done'||!isDone(x));if(r)return pick(r);current=null;hot={};const d=$('#detail');d.textContent='';
  if(Q.length)d.append(el('div',{class:'center',style:'padding:48px 0'},el('h2',{text:Q.some(x=>!isDone(x))?'Nothing left in this view':'Everything is checked'}),
    el('p',{class:'mut',text:Q.some(x=>!isDone(x))?Q.filter(x=>!isDone(x)).length+' still to do in the other views.':'Sign off and write the files.'}),el('div',{class:'next'},
      Q.some(x=>!isDone(x))?el('button',{class:'act',text:'Show what is left',onclick:()=>{filter='open';drawList();next()}}):el('button',{class:'act',text:'Go to Export',onclick:()=>show('export')}))))}
function needName(){if(WB.who())return true;$('#welcome').hidden=false;for(const[id]of TABS)$('#tab-'+id).classList.remove('on');$('#who-first').focus();return false}
function drawDetail(r){const box=$('#detail');box.textContent='';hot={};const d=r.detail||{};
  box.append(el('div',{class:'small mut'},el('i',{class:'dot '+r.tier}),' ',plain(r.kind)+' · for '+r.owner+(r.unit?' · '+r.plant+'/'+r.unit:'')+(r.safety?' · safety':'')+(r.spot_check?' · spot check':'')),
    el('h2',{text:label(r)+(d.name?' · '+d.name:'')}),el('p',{class:'why',text:r.why}));
  if(r.note)box.append(el('div',{class:'note',text:r.note}));
  if(r.image)box.append(el('img',{class:'crop',alt:'Photo',src:'/files/'+r.image}));
  let choice=null,chosenSource='';const pickers=[];
  const choose=(v,node,src)=>{choice=v;chosenSource=src||'';for(const p of pickers)p.classList.toggle('on',p===node);valueBox.hidden=!(v==='accept_value'||v==='__value');if(!valueBox.hidden)value.focus();
    reason.placeholder=v==='confirm'?'Optional note':'Why? What you checked. The next person will read this.'};
  if(r.conflict){box.append(el('h3',{text:'What the records say'}));const sides=el('div',{class:'sides'});
    for(const s of r.conflict.sides){const n=el('div',{class:'side',title:s.document?'Click if this record is right':''},el('b',{text:s.says}),el('div',{class:'small mut',text:[s.document,s.revision&&'rev '+s.revision,s.locator].filter(Boolean).join(' · ')}));
      if(s.document){n.onclick=()=>choose('accept_source',n,s.document);pickers.push(n);n.prepend(el('kbd',{style:'float:right',text:pickers.length}))}sides.append(n)}box.append(sides);
    for(const h of r.conflict.history||[])box.append(el('div',{class:'small mut',style:'margin-top:8px',text:'Earlier: '+(h.ruling||h.status).replace(/_/g,' ')+' by '+h.by+' on '+h.on+'. '+(h.note||'')}))}
  if(r.fields){box.append(el('h3',{text:'What was read'}));const t=el('table',{});for(const f of r.fields)t.append(el('tr',{},el('td',{class:'mut',text:f.field}),el('td',{},el('b',{text:f.value})),el('td',{class:'small mut',text:f.note||''})));box.append(t)}
  if(d.appearances&&d.appearances.length){box.append(el('h3',{text:'On the drawing'}));
    for(const a of d.appearances){box.append(el('div',{text:'Sheet '+(a.sheet||'')+(a.revision?' rev '+a.revision:'')+(a.zone?', zone '+a.zone:'')}));
      if(S.have.pymupdf&&S.files.some(f=>f.kind==='pid_pdf'&&f.id===a.sheet&&f.page))box.append(el('img',{class:'crop',alt:'Drawing',loading:'lazy',src:'/api/crop?'+qs({sheet:a.sheet,box:(a.box||[]).join(',')})}))}}
  if(d.attributes&&d.attributes.length){box.append(el('h3',{text:'Recorded values'}));const t=el('table',{});
    for(const a of d.attributes)t.append(el('tr',{},el('td',{class:'mut',text:a.name.replace(/_/g,' ')}),el('td',{},el('b',{text:String(a.value)})),el('td',{class:'small mut',text:[a.document,a.locator].filter(Boolean).join(' · ')})));box.append(t)}
  if(isDone(r)){box.append(el('h3',{text:'Decision on file'}),el('div',{class:'note'},el('b',{text:r.reviewed.decision}),' by '+r.reviewed.by+' on '+r.reviewed.on+'. '+(r.reviewed.note||''),r.reviewed.evidence?el('div',{},el('a',{href:'/files/'+r.reviewed.evidence.split(' ').pop(),target:'_blank',text:'Evidence'})):''),
    confirmButton('Withdraw this decision',async()=>{if(!needName())return;const u=await api('GET','/api/decisions?'+qs({item:r.item,why_sha:r.why_sha}));await api('POST','/api/withdraw',{...u,by:WB.who(),reason:'Withdrawn from the review screen.'});await loadState();await loadQueue();toast('Withdrawn. It is back on the list.')}));return}
  box.append(el('h3',{text:r.conflict?'Or':'Your call'}));const ch=el('div',{class:'choices'});box.append(ch);let n=0;
  for(const p of pickers)hot[++n]=()=>p.click();
  const chip=(v,text)=>{const k=++n;const b=el('button',{class:'chip',onclick:()=>choose(v,b)},text,k<10?el('kbd',{style:'margin-left:8px',text:k}):'');pickers.push(b);hot[k]=()=>b.click();ch.append(b)};
  if(r.options){for(const o of r.options)chip(o.value,o.label);if(r.value_hint)chip('__value',r.value_hint)}
  else if(r.conflict){chip('accept_value','Another value is right');chip('no_conflict','Not a real conflict');chip('authority_override','Override the usual authority');chip('defer','Defer')}
  else{chip('confirm','Correct as shown');chip('correct','Needs correcting');chip('defer','Defer')}
  const value=el('input',{placeholder:r.value_hint||'The right value',style:'width:100%'}),valueBox=el('div',{hidden:true,style:'margin-top:12px'},value);box.append(valueBox);
  const reason=el('textarea',{placeholder:'Why? What you checked. The next person will read this.','aria-label':'Reason'});
  const field=el('input',{type:'checkbox',id:'field'}),ev=el('input',{type:'file'}),evNote=el('input',{class:'grow',placeholder:'or describe it: nameplate on the pump casing reads…'});
  const evBox=el('div',{hidden:true,class:'row',style:'margin-top:10px'},ev,evNote);field.onchange=()=>{evBox.hidden=!field.checked};
  const out=el('div',{class:'small err',style:'margin-top:8px'});
  const save=async()=>{if(!choice){out.textContent='Choose one of the options above first.';return}if(!needName())return;saveBtn.disabled=true;try{
      let evidence=field.checked?evNote.value.trim():'';if(field.checked&&ev.files[0]){const up=await api('PUT','/api/evidence?'+qs({name:ev.files[0].name}),undefined,ev.files[0]);evidence=(evidence?evidence+' ':'')+up.path}
      const body={item:r.item,why_sha:r.why_sha,by:WB.who(),reason:reason.value,evidence,seconds:(Date.now()-openedAt)/1000,opened_at:new Date(openedAt).toISOString()};
      if(r.options){body.decision=choice==='__value'?'value':choice;body.value=value.value.trim()}
      else if(r.conflict){body.ruling=choice;body.chosen_source=chosenSource;body.chosen_value=value.value.trim();body.authority=field.checked?'field':'person'}else body.decision=choice;
      const res=await api('POST','/api/rule',body);openedAt=0;const at=rows().findIndex(x=>key(x)===key(r));current=null;await loadState();await loadQueue();
      toast('Saved',res.undo?()=>undo(res.undo):null)}catch(x){out.textContent=x.message;saveBtn.disabled=false}};
  const saveBtn=el('button',{class:'act',text:'Save and next',onclick:save});hot.save=save;
  box.append(el('div',{style:'margin-top:18px'},reason),el('label',{style:'margin-top:10px;display:flex;gap:8px;align-items:center;font-size:14px;color:var(--fg)'},field,'I checked this in the field'),evBox,
    el('div',{class:'row',style:'margin-top:20px;justify-content:space-between'},el('button',{class:'plain',text:'Skip',onclick:()=>step(1)}),saveBtn),out)}

// ---- Export: sign-off and history
function signoff(){const box=$('#signoff');if(!box)return;box.textContent='';const b=S.last_build;
  for(const e of S.signoffs)box.append(el('div',{class:'note'},el('b',{text:e.by}),' signed on '+e.at.replace('T',' ')+': '+e.statement+' ('+e.checked+' checked, '+e.open+' open)',
    el('div',{class:'small '+(e.changed_since.length?'err':'ok'),text:e.changed_since.length?'Changed since this sign-off: '+e.changed_since.join(', ')+'. Sign again when the review is settled.':'Nothing has changed since.'})));
  const st=el('textarea',{'aria-label':'Statement'});st.value='I reviewed the items marked checked. Open items are listed as open.';
  box.append(el('p',{class:'mut small',text:'Signing records your name, the time, how many items are checked and open, and a fingerprint of the rulings and review files, so a later change shows.'}),st,
    el('div',{class:'row',style:'margin-top:12px;justify-content:space-between'},el('span',{class:'small mut',text:b&&b.ok&&b.tiers.red?b.tiers.red+' conflicts are still open. You can sign anyway; the count is recorded.':''}),
      el('button',{class:'act',text:'Sign off',onclick:async e=>{if(!needName())return;e.target.disabled=true;try{await api('POST','/api/signoff',{by:WB.who(),statement:st.value});toast('Signed');await loadState()}catch(x){toast(x.message);e.target.disabled=false}}})))}
function history(){const box=$('#history');if(!box)return;box.textContent='';if(!S.activity.length)box.append(el('div',{class:'mut',text:'Nothing yet.'}));
  for(const a of S.activity)box.append(el('div',{},el('span',{class:'mut',style:'flex:none;width:128px',text:a.at.replace('T',' ').slice(0,16)}),el('span',{class:'grow'},el('b',{text:a.by||'someone'}),' '+a.action+' '+a.target)))}
async function ask(item){const out=$('#ask-out');out.hidden=false;try{const a=await api('GET','/api/ask?'+qs({kind:$('#ask-kind').value,item}));out.textContent=JSON.stringify(a,null,1)}catch(x){out.textContent=x.message}}

function start(){const first=S.built?'review':'add';$('#welcome').hidden=true;show(first)}
function init(){
  TABS.forEach(([id,title],i)=>$('#nav').append(el('button',{'data-tab':id,onclick:()=>{if(needName())show(id)}},i<4?el('span',{class:'n',text:i+1}):'',title)));
  $('#who').value=localStorage.getItem('wb-who')||'';$('#who').onchange=()=>localStorage.setItem('wb-who',$('#who').value.trim());
  const go=()=>{const v=$('#who-first').value.trim();if(!v)return;$('#who').value=v;localStorage.setItem('wb-who',v);start()};
  $('#who-go').onclick=go;$('#who-first').onkeydown=e=>{if(e.key==='Enter')go()};
  const drop=$('#drop'),file=$('#file');drop.onclick=()=>file.click();file.onchange=()=>{for(const f of file.files)stage(f);file.value=''};
  drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')};drop.ondragleave=()=>drop.classList.remove('over');
  drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');for(const f of e.dataTransfer.files)stage(f)};
  $('#add-all').onclick=async e=>{e.target.disabled=true;let ok=0;for(const m of[...staged])if(await m.add())ok++;e.target.disabled=false;if(ok)await build()};
  $('#to-review').onclick=()=>show('review');$('#to-export').onclick=()=>show('export');
  $('#ask-q').onkeydown=e=>{if(e.key==='Enter')$('#ask-go').click()};
  $('#ask-go').onclick=async()=>{const q=$('#ask-q').value.trim(),box=$('#ask-hits');box.textContent='';$('#ask-out').hidden=true;if(!q)return;
    try{const hits=await api('GET','/api/search?'+qs({q}));if(!hits.length){box.append(el('p',{class:'mut',text:'No item on the map matches that.'}));return}
    if(hits.length===1)return ask(hits[0].id);for(const h of hits)box.append(el('div',{},el('a',{href:'#',text:h.tag||h.id,onclick:e=>{e.preventDefault();ask(h.id)}}),' ',el('span',{class:'small mut',text:h.kind+(h.name?' · '+h.name:'')})))}catch(x){box.append(el('p',{class:'err',text:x.message}))}};
  $('#explorer').onclick=async e=>{e.target.disabled=true;const box=$('#explorer-box');box.textContent='';try{const r=await api('POST','/api/explorer',{});box.append(el('iframe',{src:'/files/'+r.path,title:'Map explorer'}))}catch(x){box.append(el('p',{class:'err center',text:x.message}))}e.target.disabled=false};
  $('#export').onclick=async e=>{e.target.disabled=true;const box=$('#export-out');box.textContent='';try{const r=await api('POST','/api/export',{});
    const list=el('div',{class:'card lines'});for(const f of r.written)list.append(el('div',{},el('a',{class:'grow',href:'/files/'+f+'?download=1',text:f.split('/').pop()})));box.append(list);
    for(const u of r.unavailable)box.append(el('p',{class:'small mut',text:'Not available: '+u}))}catch(x){box.append(el('p',{class:'err',text:x.message}))}e.target.disabled=false};
  document.addEventListener('keydown',e=>{if(tabOn()!=='review')return;const typing=/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName);
    if((e.ctrlKey||e.metaKey)&&e.key==='Enter'){e.preventDefault();if(hot.save)hot.save();return}if(typing||e.ctrlKey||e.metaKey||e.altKey)return;
    if(e.key==='ArrowDown'||e.key==='j'){e.preventDefault();step(1)}else if(e.key==='ArrowUp'||e.key==='k'){e.preventDefault();step(-1)}
    else if(e.key==='x'&&current&&!isDone(current)){picked.has(key(current))?picked.delete(key(current)):picked.add(key(current));drawList()}
    else if(/^[1-9]$/.test(e.key)&&hot[e.key]){e.preventDefault();hot[e.key]()}});
  window.addEventListener('beforeunload',leave);
  document.addEventListener('visibilitychange',()=>{if(document.hidden)leave();else if(current)openedAt=Date.now()});  // the clock runs only while the item is on screen
  loadState().then(()=>{if(WB.who())start();else{$('#welcome').hidden=false;$('#who-first').focus()}})}
init();
"""


def render(tabs=()):
    extra = "".join(f'<section id="tab-{t["id"]}">{t["html"]}</section>' for t in tabs)
    return PAGE.replace("__TABS__", extra)


def script(tabs=()):
    head = "'use strict';\nconst EXTRA_TABS=" + json.dumps([[t["id"], t["title"]] for t in tabs]) + ";\n"
    return head + SCRIPT + "\n" + "\n".join(t.get("script") or "" for t in tabs)
