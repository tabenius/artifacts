import {createWorkspace,validateWorkspace,layoutRects,assertTiling,migrateLegacy,sourceDocument,LAYOUTS} from './contracts.mjs';
import {parseStandardMidi,polyphonyDocument,flattenedPolyphonicNotes,validatePolyphony} from './midi-import.mjs';
const $=s=>document.querySelector(s),storeKey='ragbaz.creator.workspace.v2';
let workspace;try{workspace=migrateLegacy(JSON.parse(localStorage.getItem(storeKey)||'null'));}catch{workspace=createWorkspace()}
const geometry=()=>workspace.geometry,docs=()=>workspace.documents.documents;
const doc=id=>docs().find(d=>d.id===id);
let ctx=null,clock=null,position=0,liveNotes=[];
const text=(s)=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function inline(s){return text(s).replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>').replace(/\*([^*]+)\*/g,'<em>$1</em>').replace(/`([^`]+)`/g,'<code>$1</code>')}
function markup(src){let out=[],acc=[];const flush=()=>{if(acc.length){out.push(`<p>${inline(acc.join(' '))}</p>`);acc=[]}};for(const line of src.split(/\r?\n/)){if(!line.trim()){flush();continue}if(/^#{1,3} /.test(line)){flush();const l=line.match(/^#+/)[0].length;out.push(`<h${l}>${inline(line.slice(l+1))}</h${l}>`)}else if(/^> /.test(line)){flush();out.push(`<blockquote>${inline(line.slice(2))}</blockquote>`)}else if(/^[*-] /.test(line)){flush();out.push(`<p>• ${inline(line.slice(2))}</p>`)}else acc.push(line)}flush();return out.join('')}
function noteData(){try{const a=JSON.parse(doc('doc:music').content);return {midi:a.midi.filter(n=>Number.isInteger(n)&&n>=0&&n<=127).slice(0,128),bpm:Math.max(30,Math.min(200,+a.bpm||76))}}catch{return {midi:[],bpm:76}}}
function names(n){return ['C','C♯','D','E♭','E','F','F♯','G','A♭','A','B♭','B'][n%12]+(Math.floor(n/12)-1)}
function sound(n,d=.27){try{ctx ||= new (window.AudioContext||window.webkitAudioContext)();ctx.resume();let o=ctx.createOscillator(),gain=ctx.createGain();o.type='triangle';o.frequency.value=440*2**((n-69)/12);gain.gain.setValueAtTime(.0001,ctx.currentTime);gain.gain.exponentialRampToValueAtTime(.08,ctx.currentTime+.015);gain.gain.exponentialRampToValueAtTime(.0001,ctx.currentTime+d);o.connect(gain);gain.connect(ctx.destination);o.start();o.stop(ctx.currentTime+d+.015)}catch(e){setStatus(e.message)}}
function stop(){if(clock)clearInterval(clock);clock=null;position=0;document.querySelectorAll('.step').forEach(e=>e.classList.remove('active'))}
function play(){stop();const {midi,bpm}=noteData();if(!midi.length)return;let step=0;const tick=()=>{document.querySelectorAll('.step').forEach(e=>e.classList.toggle('active',+e.dataset.step===step));sound(midi[step],Math.min(.4,60/bpm*.45));step++;if(step>=midi.length)stop()};tick();clock=setInterval(tick,60000/bpm/2)}
const LAYER_NAMES={content:'Content',teaching:'Teaching',source:'Source',annotations:'Annotations',evidence:'Evidence'};
function content(p){const d=doc(p.documentId);if(!d)return '<div class="error">Missing document</div>';switch(p.kind){
case 'lesson':return `<div class="rendered" data-preview="${text(d.id)}">${markup(d.content)}</div>`;
case 'source':return `<p class="tiny">One document identity, multiple projections. Edits immediately update lesson previews.</p><textarea data-editor="${text(d.id)}" aria-label="Markdoc source">${text(d.content)}</textarea><button data-bold="${text(d.id)}">Bold selection</button>`;
case 'notation':{let imported;try{imported=JSON.parse(d.content)}catch{}
if(imported?.schema==='ragbaz.polyphony/v1'){
 try{validatePolyphony(imported)}catch(err){return `<p class="error">${text(err.message)}</p>`;}
 const notes=flattenedPolyphonicNotes(imported);
 const lo=notes.length?Math.min(...notes.map(n=>n.pitch)):60;
 const hi=notes.length?Math.max(...notes.map(n=>n.pitch)):72;
 const pitchSpan=Math.max(1,hi-lo+1),height=Math.max(40,Math.min(300,pitchSpan*8+8));
 const scale=Math.min(8,(height-8)/pitchSpan),maxTick=Math.max(1,...imported.tracks.map(t=>t.endTick));
 const roll=notes.slice(0,2000).map(n=>`<rect x="${Math.max(0,Math.min(599,n.startTick/maxTick*599))}" y="${(hi-n.pitch)*scale+4}" width="${Math.max(1,Math.min(600,n.durationTicks/maxTick*600))}" height="${Math.max(1,Math.min(7,scale-1))}" fill="var(--accent)"><title>Track ${n.track+1}, channel ${n.channel+1}, MIDI ${n.pitch}, velocity ${n.velocity}</title></rect>`).join('');
 return `<h2>Imported polyphonic MIDI</h2><p class="tiny">${text(imported.summary.notes)} notes in ${text(imported.summary.tracks)} tracks · PPQ ${text(imported.source.ppq)} · ${text(imported.tempo.length)} tempo event(s)</p><svg class="pianoroll" viewBox="0 0 600 ${height}" role="img" aria-label="Imported notes overlap on a multi-voice piano roll">${roll}</svg><p class="tiny">Read-only polyphonic projection; original tick timing and controllers are retained in the document. Audio playback and editable voice assignment are subsequent features.</p>${imported.warnings.length?`<p class="warn">${text(imported.warnings.length)} MIDI import warning(s); see document source</p>`:''}`;
}
const {midi,bpm}=noteData();return `<h2>Original piano miniature</h2><p class="tiny">16-step pedagogical composition; NOT a transcription of Flyktsoda.</p><div class="score">${midi.map((n,i)=>`<button class="step" data-step="${i}" data-midi="${n}">${names(n)} · ${i+1}</button>`).join('')}</div><button data-action="play">▶ Play</button> <button data-action="stop">■ Stop</button><label> BPM <input data-bpm type="number" min="30" max="200" value="${bpm}"></label><svg class="pianoroll" viewBox="0 0 640 120" role="img" aria-label="Original piano roll with sixteen note events">${Array.from({length:6},(_,k)=>`<path d="M0 ${10+k*20} H640" stroke="var(--edge)"/>`).join('')}${midi.map((n,i)=>`<rect x="${i*640/midi.length+2}" y="${100-(n-55)*5}" width="${640/midi.length-4}" height="9" rx="2" fill="var(--accent)"/>`).join('')}</svg>`}
case 'diagnostics':{const rects=layoutRects(geometry());let tiling='Valid';try{assertTiling(rects)}catch(e){tiling=e.message}return `<h2>Diagnostics</h2><p class="success">✓ Independent contracts validated</p><p class="success">✓ Pane tiling: ${text(tiling)}</p><p class="warn">⚠ Proposed fleet integration is not operational</p><p class="warn">⚠ No licensed song material supplied</p><div class="mini-grid"><span>Visible</span><strong>${rects.length}</strong><span>Pane count</span><strong>${geometry().panes.length}</strong><span>Document identities</span><strong>${docs().length}</strong><span>Layout</span><strong>${geometry().layout}</strong></div>`}
case 'annotations':{let a=[];try{a=JSON.parse(d.content)}catch{}return `<h2>Editorial annotations</h2>${a.map(n=>`<div class="note">${text(n)}</div>`).join('')}<textarea data-annotation aria-label="New annotation" placeholder="Add annotation..." style="min-height:70px"></textarea><button data-action="add-note">Add annotation</button>`}
case 'seed':return `<h2>Seedling / portable projection</h2><p class="tiny">RBQ: receipts · Nostoi: lineage · Sylvae: environment · Mneme: selective memory · Hypomnema: evacuation.</p><pre style="white-space:pre-wrap;overflow-wrap:anywhere">${text(JSON.stringify({document_id:d.id,provenance:d.provenance,kind:d.kind,workspace_schema:workspace.schema},null,2))}</pre><p class="warn">Proposed adapters only: nothing is synchronized or signed.</p>`
}}
function extraLayer(layer,p){const d=doc(p.documentId);switch(layer){case 'teaching':return '<div class="note">Teaching goal: compare listening criteria, not copyrighted musical sequences. The same source can be viewed in more than one pane.</div>';case 'source':return `<pre style="white-space:pre-wrap;overflow-wrap:anywhere">${text(d.content.slice(0,1000))}</pre>`;case 'annotations':return '<div class="note">Annotations should refer to document ID and stable range anchors, not pane coordinates.</div>';case 'evidence':return `<div class="tiny">Document: ${text(d.id)} · Provenance: ${text(d.provenance)} · No attestations or recovery receipts generated.</div>`;default:return content(p)}}
function render(){validateWorkspace(workspace);const rects=layoutRects(geometry());assertTiling(rects);$('#layout').value=geometry().layout;$('#count').value=geometry().panes.length;$('#theme').value=workspace.presentation.theme;document.body.dataset.theme=workspace.presentation.theme;$('#maskbar').innerHTML=geometry().panes.map((p,i)=>`<label><input type="checkbox" data-visible="${p.id}" ${p.visible?'checked':''}> p${i+1} <small>${p.kind}</small></label>`).join('');$('#canvas').innerHTML=rects.map(rect=>{const p=geometry().panes.find(x=>x.id===rect.id),layers=workspace.layers.panes[p.id],scale=(n)=>`${(n*100).toFixed(7)}%`;const names=layers.order.filter(k=>layers.enabled[k]);return `<article class="tile ${p.id===geometry().focusId?'focused':''}" data-pane="${p.id}" style="left:${scale(rect.x)};top:${scale(rect.y)};width:${scale(rect.w)};height:${scale(rect.h)}"><div class="tile-head"><span>${p.id} / ${p.kind}</span><select data-kind="${p.id}" aria-label="Pane kind">${['lesson','source','notation','diagnostics','annotations','seed'].map(k=>`<option value="${k}" ${p.kind===k?'selected':''}>${k}</option>`).join('')}</select><button data-focus="${p.id}" aria-label="Focus pane">${p.id===geometry().focusId?'◉':'◎'}</button><button data-overlap="${p.id}" title="Allow this pane layers to overlap">${layers.overlap?'⊞':'▤'}</button></div><div class="tile-body"><div class="stack-controls">${layers.order.map(k=>`<label><input type="checkbox" data-layer="${p.id}:${k}" ${layers.enabled[k]?'checked':''}>${LAYER_NAMES[k]}</label>`).join('')}</div><div class="stack ${layers.overlap?'overlap':''}">${names.map((k,i)=>`<section class="layer" style="--z:${i}"><strong>${LAYER_NAMES[k]} ${k==='content'?'· '+p.documentId:''}</strong>${extraLayer(k,p)}</section>`).join('')}</div></div></article>`}).join('');$('#status').textContent=`P=${geometry().panes.length} · p=(${geometry().panes.map(p=>+p.visible).join(',')}) · p·1=${geometry().panes.filter(p=>p.visible).length} · ${geometry().layout} · ${docs().length} canonical documents · local edits only`}
function setStatus(message){$('#status').textContent=message}
function save(){try{localStorage.setItem(storeKey,JSON.stringify(workspace))}catch(e){setStatus(`Warning: browser storage unavailable (${e.message}). Export JSON to retain work.`)}}
function change(cb){try{cb();validateWorkspace(workspace);save();render()}catch(e){setStatus(`Error: ${e.message}`)}}
function updatePaneKind(p,kind){p.kind=kind;p.documentId=kind==='lesson'||kind==='source'?'doc:lesson':kind==='notation'?'doc:music':kind==='annotations'?'doc:notes':'doc:evidence'}
$('#maskbar').addEventListener('change',e=>{if(e.target.dataset.visible)change(()=>{geometry().panes.find(p=>p.id===e.target.dataset.visible).visible=e.target.checked})});
$('#canvas').addEventListener('change',e=>{if(e.target.dataset.kind)change(()=>{updatePaneKind(geometry().panes.find(p=>p.id===e.target.dataset.kind),e.target.value)});if(e.target.dataset.layer){const [pane,layer]=e.target.dataset.layer.split(':');change(()=>workspace.layers.panes[pane].enabled[layer]=e.target.checked)}if(e.target.dataset.bpm!==undefined)change(()=>{const data=noteData();data.bpm=Math.max(30,Math.min(200,+e.target.value||76));doc('doc:music').content=JSON.stringify(data)})});
$('#canvas').addEventListener('input',e=>{if(e.target.dataset.editor){
 const id=e.target.dataset.editor, value=e.target.value, current=doc(id);
 if(!current)return;
 if(value.length>250000){setStatus('Maximum document size: 250,000 characters. Shorten your text before saving.');return;}
 current.content=value;
 document.querySelectorAll('textarea[data-editor]').forEach(other=>{
  if(other!==e.target&&other.dataset.editor===id){const start=other.selectionStart,end=other.selectionEnd;other.value=value;other.setSelectionRange(Math.min(start,value.length),Math.min(end,value.length));}
 });
 document.querySelectorAll('[data-preview]').forEach(x=>{if(x.dataset.preview===id)x.innerHTML=markup(value)});
 save();
}});
$('#canvas').addEventListener('click',e=>{const el=e.target;if(el.dataset.focus)change(()=>geometry().focusId=el.dataset.focus);if(el.dataset.overlap)change(()=>{const l=workspace.layers.panes[el.dataset.overlap];l.overlap=!l.overlap});if(el.dataset.midi){sound(+el.dataset.midi)}if(el.dataset.action==='play')play();if(el.dataset.action==='stop')stop();if(el.dataset.action==='add-note'){const t=el.closest('.tile').querySelector('[data-annotation]');if(!t?.value.trim())return;change(()=>{const d=doc('doc:notes');d.content=JSON.stringify([...JSON.parse(d.content),t.value.trim()])})}if(el.dataset.bold){const ta=el.closest('.tile').querySelector('textarea[data-editor]');if(!ta)return;const [a,b]=[ta.selectionStart,ta.selectionEnd];if(a===b)return;change(()=>{const d=doc(el.dataset.bold);d.content=ta.value.slice(0,a)+'**'+ta.value.slice(a,b)+'**'+ta.value.slice(b)})}});
$('#layout').addEventListener('change',e=>change(()=>geometry().layout=e.target.value));$('#theme').addEventListener('change',e=>change(()=>workspace.presentation.theme=e.target.value));$('#count').addEventListener('change',e=>resize(+e.target.value));$('#addpane').onclick=()=>resize(geometry().panes.length+1);
function resize(n){n=Math.min(12,Math.max(1,n||1));change(()=>{const panes=geometry().panes;while(panes.length<n){const id=`pane-${panes.length+1}`;panes.push({id,kind:'lesson',visible:true,documentId:'doc:lesson'});workspace.layers.panes[id]={overlap:false,order:['content','teaching','source','annotations','evidence'],enabled:{content:true,teaching:false,source:false,annotations:false,evidence:false}}}if(panes.length>n){for(const p of panes.splice(n))delete workspace.layers.panes[p.id];if(!panes.some(p=>p.id===geometry().focusId))geometry().focusId=panes[0].id}})}
$('#export').onclick=()=>{const blob=new Blob([JSON.stringify(workspace,null,2)],{type:'application/json'}),url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download='ragbaz-creator-workspace-v2.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),2000)};
$('#import').onclick=()=>$('#file').click();$('#file').onchange=async e=>{const f=e.target.files[0];if(!f)return;if(f.size>1000000){setStatus('Import refused: file exceeds 1 MB');return}try{const candidate=migrateLegacy(JSON.parse(await f.text()));validateWorkspace(candidate);stop();const previous=workspace;workspace=candidate;try{render();save();setStatus('Imported and validated workspace; no external service was contacted.')}catch(err){workspace=previous;render();throw err}}catch(err){setStatus(`Import refused: ${err.message}`)}e.target.value=''};
$('#import-midi').onclick=()=>$('#midi-file').click();
$('#midi-file').onchange=async e=>{
 const file=e.target.files?.[0];e.target.value='';if(!file)return;
 if(file.size>2000000){setStatus('MIDI file exceeds 2 MB import limit.');return;}
 try{
  const bytes=new Uint8Array(await file.arrayBuffer());
  const parsed=parseStandardMidi(bytes);
  const digest=await crypto.subtle.digest('SHA-256',bytes);
  const sha256=[...new Uint8Array(digest)].map(n=>n.toString(16).padStart(2,'0')).join('');
  const id='doc:midi-'+sha256.slice(0,24);
  const title=file.name.replace(/[<>]/g,'').slice(0,120)||'Imported MIDI';
  const imported=polyphonyDocument(parsed,{id,title,sha256});
  if(imported.content.length>250000)throw Error('Parsed polyphony exceeds document size limit; use a smaller MIDI file.');
  const candidate=structuredClone(workspace);
  if(!candidate.documents.documents.some(d=>d.id===id))candidate.documents.documents.push(imported);
  let pane=candidate.geometry.panes.find(p=>p.documentId===id);
  if(!pane){
   if(candidate.geometry.panes.length<12){
    const number=Math.max(0,...candidate.geometry.panes.map(p=>Number(p.id.split('-')[1])))+1;
    const paneId='pane-'+number;
    pane={id:paneId,kind:'notation',visible:true,documentId:id};
    candidate.geometry.panes.push(pane);
    candidate.layers.panes[paneId]={overlap:false,order:['content','teaching','source','annotations','evidence'],enabled:{content:true,teaching:false,source:false,annotations:false,evidence:false}};
   }else{
    pane=candidate.geometry.panes.find(p=>p.kind==='notation')||candidate.geometry.panes[0];
    pane.kind='notation';pane.visible=true;pane.documentId=id;
   }
  }
  pane.visible=true;candidate.geometry.focusId=pane.id;
  validateWorkspace(candidate);
  const old=workspace;workspace=candidate;
  try{render();save();setStatus(`Imported ${parsed.summary.notes} polyphonic MIDI notes from ${parsed.summary.tracks} tracks. Original MIDI digest: ${sha256.slice(0,16)}…`);}
  catch(err){workspace=old;render();throw err}
 }catch(err){setStatus('MIDI import refused: '+err.message)}
};
$('#reset').onclick=()=>{if(!confirm('Reset local workspace? Export if you want to preserve your edits.'))return;stop();workspace=createWorkspace();save();render()};
window.addEventListener('keydown',e=>{if(e.ctrlKey||e.altKey||e.metaKey||['INPUT','TEXTAREA','SELECT'].includes(document.activeElement.tagName))return;const visible=geometry().panes.filter(p=>p.visible);if('hjkl'.includes(e.key)&&visible.length){const ix=visible.findIndex(p=>p.id===geometry().focusId);change(()=>geometry().focusId=visible[(Math.max(0,ix)+('hk'.includes(e.key)?-1:1)+visible.length)%visible.length].id)}if('1234'.includes(e.key))change(()=>geometry().layout=LAYOUTS[Number(e.key)-1])});
render();
