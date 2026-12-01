import {dedup,placement,recovery,topology,evacuation,stream,hashChain,offset,LAB_IDS} from './models.js';
import {stateTone} from './dom.js';
import {webTabIndex} from './keyboard.js';

const el=(tag,text,cls)=>{const e=document.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
const svgNS='http://www.w3.org/2000/svg';
function svg(tag,attrs={},text){const e=document.createElementNS(svgNS,tag);for(const [k,v] of Object.entries(attrs))e.setAttribute(k,String(v));if(text!==undefined)e.textContent=text;return e;}
function plot(w,h,label){return svg('svg',{viewBox:'0 0 '+w+' '+h,role:'img','aria-label':label,class:'plot'});}
function box(parent,tag,text,cls){const node=el(tag,text,cls);parent.append(node);return node;}
function grid(parent){return box(parent,'div',undefined,'cards');}
function card(parent,label,value,note,tone='neutral'){const c=box(parent,'div',undefined,'metric '+tone);box(c,'span',label,'eyebrow');box(c,'strong',String(value));if(note)box(c,'small',note);return c;}
function toggle(parent,label,checked,change){const l=box(parent,'label',undefined,'toggle');const i=el('input');i.type='checkbox';i.checked=checked;l.append(i,el('span',label));i.addEventListener('change',()=>change(i.checked));return i;}
function range(parent,label,min,max,step,value,format,change){const l=box(parent,'label',undefined,'range');const row=box(l,'span',undefined,'range-head');row.append(el('span',label));const o=box(row,'output',format(value));const i=el('input');i.type='range';i.min=min;i.max=max;i.step=step;i.value=value;l.append(i);i.addEventListener('input',()=>{o.value=format(+i.value);change(+i.value);});return i;}
function select(parent,label,choices,value,change){const l=box(parent,'label',undefined,'select');l.append(el('span',label));const s=el('select');for(const [v,t] of choices){const o=el('option',t);o.value=v;s.append(o);}s.value=value;l.append(s);s.addEventListener('change',()=>change(s.value));return s;}
function setup(host){const ui=box(host,'div',undefined,'lab-ui');const controls=box(ui,'div',undefined,'controls');const out=box(ui,'div',undefined,'result');out.setAttribute('aria-live','polite');return {controls,out};}
function line(parent,txt){box(parent,'p',txt,'explain');}
const palette={A:'#80c9d8',B:'#eab77e',C:'#a7c398',D:'#b4a1dc',E:'#e28d83'};
function cas(host){
 const {controls,out}=setup(host);let shared=true,edit=true;
 const draw=()=>{out.replaceChildren();const r=dedup(shared,edit);const metrics=grid(out);card(metrics,'Logical references',r.logical,'Both file versions');card(metrics,'Physical chunks',r.physical,'Within selected domains');card(metrics,'Avoided copies',r.saved,'Equal-size chunks','success');
 const p=plot(320,132,'Two logical versions and physical deduplicated chunk count');
 r.versions.forEach((v,j)=>{p.append(svg('text',{x:5,y:19+j*35,class:'plot-label'},'V'+(j+1)));v.forEach((c,i)=>{p.append(svg('rect',{x:34+i*67,y:4+j*35,width:62,height:26,rx:4,fill:palette[c]}),svg('text',{x:65+i*67,y:21+j*35,class:'chunk-label','text-anchor':'middle'},c));});});
 p.append(svg('text',{x:5,y:87,class:'plot-label'},'Stored'));for(let i=0;i<r.physical;i++)p.append(svg('rect',{x:5+i*38,y:94,width:34,height:26,rx:3,class:'stored'}));out.append(p);line(out,shared?'Shared authorized domain: same content can reuse storage.':'Separate security domains: cross-domain equality does not imply permission to share.');};
 toggle(controls,'Shared deduplication domain',shared,v=>{shared=v;draw();});toggle(controls,'Edit one chunk in version 2',edit,v=>{edit=v;draw();});draw();
}
function placements(host){
 const {controls,out}=setup(host);let lost=false,replica=false;
 const draw=()=>{out.replaceChildren();const r=placement(lost,replica);const g=grid(out);for(const x of r)card(g,'Chunk '+x.id,x.available?'Available':'Missing',x.via,x.available?'success':'danger');
 const p=plot(320,110,'Recipe references a loose chunk and two packed chunks');
 for(const [i,x] of r.entries()){p.append(svg('rect',{x:12+i*100,y:8,width:90,height:28,rx:3,fill:palette[x.id]}),svg('text',{x:57+i*100,y:26,class:'chunk-label','text-anchor':'middle'},x.id));p.append(svg('line',{x1:57+i*100,y1:36,x2:i===0?57:210,y2:63,class:'connection'}));}
 p.append(svg('rect',{x:12,y:63,width:90,height:35,rx:3,class:'stored'}),svg('text',{x:57,y:84,class:'plot-label','text-anchor':'middle'},'Loose A'),svg('rect',{x:112,y:63,width:196,height:35,rx:3,class:lost?'lost':'stored'}),svg('text',{x:210,y:84,class:'plot-label','text-anchor':'middle'},lost?'Pack P lost':'Pack P: B | C'));out.append(p);
 line(out,r.every(x=>x.available)?'All required bytes are accessible in this model; exact reconstruction still needs digest checks.':'Recipe cannot be reconstructed: one or more required chunks are missing.');};
 toggle(controls,'Lose primary pack P',lost,v=>{lost=v;draw();});toggle(controls,'Independent verified replica',replica,v=>{replica=v;draw();});draw();
}
function backups(host){
 const {controls,out}=setup(host);let stage=0,changed=false;
 const draw=()=>{out.replaceChildren();for(const [i,r] of recovery(stage,changed).entries()){const c=box(out,'div',undefined,'ladder '+stateTone(r.status));box(c,'span',String(i+1).padStart(2,'0'),'step');const t=box(c,'div');box(t,'strong',r.label);box(t,'small',r.status==='passed'?'Observed in simulation':r.status==='failed'?'Restored inventory differs':'Not performed');}line(out,stage===3&&!changed?'Comparison matched this synthetic inventory. This is stronger evidence, not a guarantee of all future restores.':'Recovery not yet independently demonstrated by this scenario.');};
 select(controls,'Last completed operation',[['0','Snapshot only'],['1','Repository check'],['2','Restore'],['3','Independent comparison']],'0',v=>{stage=+v;draw();});toggle(controls,'Inject changed restored bytes',changed,v=>{changed=v;draw();});draw();
}
function copies(host){
 const {controls,out}=setup(host);let site=false,cloud=false,key=false;
 const draw=()=>{out.replaceChildren();const r=topology(site,cloud,key),g=grid(out);card(g,'Accessible copies',r.copies.filter(c=>c.available).length,'Synthetic scenario');card(g,'Available domains',r.domains,'Distinct failure locations');const g2=grid(out);for(const c of r.copies)card(g2,c.zone,c.name,c.available?'Accessible':'Inaccessible',c.available?'success':'danger');line(out,'Correlated failures matter: a remote encrypted copy still needs recoverable access to its key.');};
 toggle(controls,'Local site unavailable',site,v=>{site=v;draw();});toggle(controls,'Cloud account unavailable',cloud,v=>{cloud=v;draw();});toggle(controls,'Recovery key inaccessible',key,v=>{key=v;draw();});draw();
}
function evacuate(host){
 const {controls,out}=setup(host);let mode='lifeboat',seconds=60,interruption=30,rate=4,capacity=350;
 const draw=()=>{out.replaceChildren();const r=evacuation({mode,seconds,rate,capacity});const completed=r.steps.filter(u=>u.end<=interruption);const g=grid(out);card(g,'Surviving units',completed.length+' / '+r.steps.length,'Verified completion assumed','success');card(g,'Surviving payload',completed.reduce((n,u)=>n+u.mb,0).toFixed(1)+' MB','Of '+r.bytes.toFixed(1)+' MB planned');card(g,'Estimated plan',r.elapsed.toFixed(1)+' s','Interrupted at '+interruption+' s');
 const chart=plot(320,Math.max(58,r.steps.length*30+26),'Estimated complete units in order, within the selected interruption horizon');
 chart.append(svg('line',{x1:130,y1:5,x2:130,y2:Math.max(25,r.steps.length*30),class:'connection'}));
 r.steps.forEach((u,i)=>{const y=i*30+8;chart.append(svg('text',{x:4,y:y+13,class:'plot-label small-label'},u.label),svg('rect',{x:130+175*u.start/seconds,y,width:Math.max(2,175*(u.end-u.start)/seconds),height:17,rx:3,fill:u.end>interruption?'#334952':u.tier>=3?'#80c9d8':u.tier>=2?'#a7c398':'#eab77e'}));});
 const cut=130+175*Math.min(interruption,seconds)/seconds;chart.append(svg('line',{x1:cut,y1:1,x2:cut,y2:Math.max(25,r.steps.length*30+3),class:'interruption'}));
 chart.append(svg('text',{x:130,y:r.steps.length*30+22,class:'plot-label'},'0 s'),svg('text',{x:305,y:r.steps.length*30+22,class:'plot-label','text-anchor':'end'},seconds+' s'));out.append(chart);
 const summary=box(out,'ol',undefined,'schedule');for(const u of r.steps)box(summary,'li',u.label+' · '+u.end.toFixed(1)+' s · '+(u.end<=interruption?'complete':'not completed'));
 box(out,'h4','Deferred, not lost','eyebrow');const list=box(out,'ul',undefined,'chips');for(const u of r.deferred)box(list,'li',u.label);if(!r.deferred.length)box(list,'li','All selected');line(out,'Illustrative greedy closure ranking, not the production planner. The dashed marker is the actual interruption; muted bars were planned but not completed. High-tier material is favored; continuity increases value of costly derivatives within a tier.');};
 select(controls,'Evacuation mode',[['lifeboat','Lifeboat'],['balanced','Balanced'],['continuity','Continuity']],mode,v=>{mode=v;draw();});range(controls,'Planning opportunity',1,180,1,seconds,v=>v+' s',v=>{seconds=v;draw();});range(controls,'Actual interruption',0,180,1,interruption,v=>v+' s',v=>{interruption=v;draw();});range(controls,'Sustained bandwidth',.5,20,.5,rate,v=>v+' MB/s',v=>{rate=v;draw();});range(controls,'Available storage',10,600,10,capacity,v=>v+' MB',v=>{capacity=v;draw();});draw();
}
function streaming(host){
 const {controls,out}=setup(host);let frame=5,arrived=3;
 const draw=()=>{out.replaceChildren();const r=stream(frame,arrived),g=grid(out);card(g,'Received bytes',r.delivered,'Illustrative 24-byte blob');card(g,'Verified logical prefix',r.prefix,'Complete 6-byte chunks','success');card(g,'Whole blob',r.complete?'Complete':'Incomplete','Model assumes valid received bytes');
 const p=plot(320,105,'Logical chunks and transport frame boundaries');
 for(let i=0;i<24;i++){p.append(svg('rect',{x:4+i*13,y:16,width:11,height:24,rx:1,fill:i<r.prefix?'#80c9d8':i<r.delivered?'#eab77e':'#334952'}));}
 for(let i=0;i<4;i++){p.append(svg('rect',{x:4+i*78,y:12,width:76,height:32,rx:2,class:'outline'}),svg('text',{x:41+i*78,y:9,class:'plot-label','text-anchor':'middle'},'Chunk '+(i+1)));}
 r.frames.forEach((f,i)=>{p.append(svg('rect',{x:4+13*f.start,y:64,width:13*(f.end-f.start)-2,height:25,rx:3,class:i<arrived?'stored':'lost'}));if(f.end-f.start>1)p.append(svg('text',{x:4+13*(f.start+f.end)/2,y:80,class:'plot-label','text-anchor':'middle'},String(i+1)));});out.append(p);line(out,'Upper row: logical chunk boundaries. Lower row: transport frames. Only complete verified logical chunks count toward this recovery prefix.');};
 range(controls,'Illustrative frame bytes',1,12,1,frame,v=>String(v),v=>{frame=v;const max=Math.ceil(24/frame);arrived=Math.min(arrived,max);arrival.max=max;arrival.value=arrived;arrival.dispatchEvent(new Event('input'));});const arrival=range(controls,'Frames received before interruption',0,Math.ceil(24/frame),1,arrived,v=>String(v),v=>{arrived=v;draw();});draw();
}
function forensics(host){
 const {controls,out}=setup(host);let altered=false,rehash=false,anchored=true,epoch=0;
 const original=['Acquire original','Verify identity','Independent restore'];
 const draw=async()=>{const mine=++epoch;const base=await hashChain(original);const changed=await hashChain([original[0],altered?'Changed claim':original[1],original[2]]);if(mine!==epoch)return;
 out.replaceChildren();const records=altered&&!rehash?base.map((r,i)=>i===1?{...r,text:'Changed claim'}:r):changed;for(const [i,r] of records.entries()){const valid=r.digest===changed[i].digest;const c=box(out,'div',undefined,'chain '+(valid?'success':'danger'));box(c,'span',String(i+1).padStart(2,'0'),'step');const body=box(c,'div');box(body,'strong',r.text);box(body,'code',r.digest.slice(0,24)+'…');box(body,'small',valid?'Digest matches record and predecessor':'Digest or predecessor mismatch');}
 const match=records.at(-1).digest===base.at(-1).digest;const g=grid(out);card(g,'External checkpoint',anchored?(match?'Matches':'Mismatch'):'Not available','Trusted original head',anchored?(match?'success':'danger'):'neutral');line(out,altered&&rehash&&!anchored?'A rewritten chain may look internally valid. Without independent evidence, alteration cannot be detected from this chain alone.':'Actual SHA-256; simplified educational chain, no signature or signer authority.');};
 const refresh=()=>draw().catch(()=>{out.textContent='Cryptographic demonstration unavailable in this browser context.';});toggle(controls,'Alter second observation',altered,v=>{altered=v;refresh();});toggle(controls,'Recompute entire chain',rehash,v=>{rehash=v;refresh();});toggle(controls,'Independent original checkpoint retained',anchored,v=>{anchored=v;refresh();});refresh();
}
function contracts(host){
 const {controls,out}=setup(host);let value='9007199254740993',projection='wit';
 const draw=()=>{out.replaceChildren();let v;try{v=offset(value);}catch{line(out,'Enter a canonical decimal unsigned 64-bit integer.');return;}const g=grid(out);card(g,'Exact decimal',v.exact,'u64 / BigInt');card(g,'JS Number',v.number,v.loss?'Precision lost':'Exact for this input',v.loss?'danger':'success');
 const formats={wit:'record range-request {\n  offset: u64,\n  length: u64,\n}',rust:'struct RangeRequest {\n    offset: u64,\n    length: u64,\n}',json:JSON.stringify({offset:v.exact,length:'1024'},null,2),typescript:'type RangeRequest = {\n  offset: bigint;\n  length: bigint;\n};\nconst offset = '+v.exact+'n;',gleam:'pub type RangeRequest {\n  RangeRequest(offset: String, length: String)\n}'};
 box(out,'pre',formats[projection]);line(out,'WIT defines a component interface. JSON, HTTP, IPC and language projections need explicit codecs and bindings; these snippets are educational.');};
 select(controls,'Projection',[['wit','WIT'],['rust','Rust'],['json','JSON decimal profile'],['typescript','TypeScript component API'],['gleam','Gleam JSON DTO']],projection,v=>{projection=v;draw();});const label=box(controls,'label',undefined,'select');label.append(el('span','Exact byte offset'));const input=el('input');input.type='text';input.inputMode='numeric';input.maxLength=20;input.value=value;label.append(input);input.addEventListener('input',()=>{value=input.value;draw();});draw();
}
const mounts={cas,placement:placements,backup:backups,topology:copies,evacuation:evacuate,stream:streaming,forensics,contracts};
for(const host of document.querySelectorAll('[data-lab]')){const id=host.dataset.lab;if(LAB_IDS.includes(id)&&Object.hasOwn(mounts,id)){try{mounts[id](host);host.dataset.ready='true';}catch{box(host,'p','Interactive view unavailable; explanatory text remains.','explain');}}}
const nav=[...document.querySelectorAll('nav a')];document.querySelector('nav')?.addEventListener('keydown',e=>{const index=nav.indexOf(document.activeElement);if(index<0)return;const next=webTabIndex(e.key,index,nav.length,true);if(next!==null){e.preventDefault();nav[next].focus();}});
if('IntersectionObserver' in window){const obs=new IntersectionObserver(entries=>{for(const entry of entries)if(entry.isIntersecting)for(const a of nav){if(a.hash==='#'+entry.target.id)a.setAttribute('aria-current','location');else a.removeAttribute('aria-current');}},{rootMargin:'-10% 0px -65% 0px'});for(const h of document.querySelectorAll('article h2[id]'))obs.observe(h);}
const status=document.querySelector('#offline-status');
if('serviceWorker' in navigator&&location.protocol!=='file:'){navigator.serviceWorker.register('./sw.js',{scope:'./'}).then(()=>navigator.serviceWorker.ready).then(reg=>{if(reg.scope===new URL('./',location.href).href)status.textContent='Offline edition ready';else status.textContent='Offline edition installing';}).catch(()=>{status.textContent='Online edition · offline unavailable';});navigator.serviceWorker.addEventListener('controllerchange',()=>{if(navigator.serviceWorker.controller?.scriptURL.endsWith('/preservation/sw.js'))status.textContent='Offline edition ready';});}else status.textContent='Offline install unavailable in this context';
