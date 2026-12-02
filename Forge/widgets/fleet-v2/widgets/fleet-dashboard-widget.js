import {projectCiSnapshot,projectEvidenceDocument,projectDependencyGraph,fleetSnapshotMarkdoc} from './fleet-dashboard.js';

/** Same-origin host supplies bounded authorized documents; no network or writes. */
export function mountFleetDashboard(root, documents) {
 const d=root.ownerDocument;
 const make=(tag,text,cls)=>{const e=d.createElement(tag);if(text!==undefined)e.textContent=text;if(cls)e.className=cls;return e;};
 let rows=[],snapshots=[],graphs=[];
 try{
  if(!Array.isArray(documents)||documents.length>256)throw Error('limit');
  for(const doc of documents){
   if(doc?.schema==='ragbaz.ci.snapshot/1')snapshots.push({report:projectCiSnapshot(doc),source:doc});
   else{
    rows.push(...projectEvidenceDocument(doc));
    if(doc?.bomFormat==='CycloneDX'||doc?.schemaVersion==='ragbaz.oci-inspection/v1'||doc?._type==='https://in-toto.io/Statement/v1')graphs.push(projectDependencyGraph(doc));
   }
   if(rows.length>512||snapshots.length>16||graphs.length>32)throw Error('limit');
  }
 }catch{const e=make('p','Fleet dashboard refused an invalid or oversized document. No status inferred.');root.replaceChildren(e);return ()=>{if(e.parentNode===root)root.replaceChildren();};}
 const view=make('section',undefined,'fleet-observations');
 view.setAttribute('aria-label','Fleet dashboard');
 view.append(make('p','Reported observations, not independent signatures or authority. No dispatch, upload, download or publication is enabled.','fleet-notice'));
 const listeners=[];
 function provider(cell,p){
  if(!p){cell.textContent='not configured';return;}
  cell.append(make('strong',p.qualification),make('p','Observed UTC: '+p.observed_at));
  if(p.run)cell.append(make('p','Run '+p.run.id+' · '+p.run.status+(p.run.conclusion?' · '+p.run.conclusion:'')),make('code',p.run.commit));
 }
 for(const {report,source} of snapshots){
  const section=make('section');
  section.append(make('h3','Exact-commit CI comparison'),make('p','Snapshot: '+report.observed_at+' · '+report.freshness));
  for(const p of report.pairs){
   const item=make('article',undefined,'fleet-card');
   item.append(make('h4',p.repository+' · '+p.workflow),make('p','Requested commit'),make('code',p.commit));
   const columns=make('div',undefined,'fleet-list');
   for(const [name,value] of [['GitHub',p.github],['Local Forge',p.local]]){
    const cell=make('section',undefined,'fleet-card');cell.append(make('h5',name));provider(cell,value);columns.append(cell);
   }
   item.append(columns);section.append(item);
  }
  const exportButton=make('button','Prepare portable Markdoc');exportButton.type='button';
  const output=make('textarea');output.readOnly=true;output.hidden=true;output.rows=10;output.setAttribute('aria-label','Portable private Markdoc snapshot');
  const prepare=()=>{output.value=fleetSnapshotMarkdoc(source);output.hidden=false;};
  exportButton.addEventListener('click',prepare);listeners.push(()=>{exportButton.removeEventListener('click',prepare);output.value='';});
  section.append(exportButton,output);view.append(section);
 }
 const filter=make('input');filter.type='search';filter.placeholder='Repository, workflow or state';
 const label=make('label','Filter evidence and inventories ');label.append(filter);view.append(label);
 const list=make('div',undefined,'fleet-list'),status=make('p');status.setAttribute('role','status');view.append(status,list);
 function render(){
  const q=filter.value.trim().toLowerCase();
  const shown=rows.filter(r=>[r.kind,r.title,r.state,...r.fields.flat()].some(v=>v.toLowerCase().includes(q)));
  list.replaceChildren();status.textContent=shown.length+' of '+rows.length+' evidence/inventory observations';
  for(const r of shown){
   const card=make('article',undefined,'fleet-card');card.append(make('h3',r.title),make('p',r.kind+' · '+r.state));
   const dl=make('dl');
   for(const [k,v] of r.fields)dl.append(make('dt',k),make('dd',v));
   card.append(dl);list.append(card);
  }
 }
 filter.addEventListener('input',render);listeners.push(()=>filter.removeEventListener('input',render));render();
 for(const graph of graphs){
  const details=make('details');details.append(make('summary',graph.kind+' graph · '+graph.nodes.length+' nodes · '+graph.edges.length+' edges'));
  details.append(make('p','Declared/reported relationships only; '+graph.unresolved+' unresolved references.'));
  // Accessible edge-list projection; cap displayed edges without dropping count.
  const nodes=new Map(graph.nodes.map(n=>[n.id,n.name]));
  const ol=make('ol');
  for(const edge of graph.edges.slice(0,200))ol.append(make('li',nodes.get(edge.from)+' → '+edge.relation+' → '+nodes.get(edge.to)));
  if(graph.edges.length>200)details.append(make('p','Showing first 200 edges.'));
  details.append(ol);view.append(details);
 }
 root.replaceChildren(view);
 return ()=>{for(const cleanup of listeners)cleanup();if(view.parentNode===root)root.replaceChildren();};
}

export function mountFleetDashboardPicker(root){
 const d=root.ownerDocument,wrap=d.createElement('section'),label=d.createElement('label');
 label.textContent='Select local fleet JSON reports ';
 const input=d.createElement('input');input.type='file';input.accept='.json,application/json';input.multiple=true;label.append(input);
 const clear=d.createElement('button');clear.type='button';clear.textContent='Clear reports';
 const status=d.createElement('p');status.setAttribute('role','status');
 const results=d.createElement('div');wrap.append(label,clear,status,results);root.replaceChildren(wrap);
 let generation=0,dispose=()=>{};
 function reset(){generation++;dispose();dispose=()=>{};results.replaceChildren();input.value='';status.textContent='No reports loaded. Nothing is uploaded or saved.';}
 async function load(){
  const files=Array.from(input.files||[]),request=++generation;dispose();dispose=()=>{};results.replaceChildren();
  status.textContent='Reading local reports…';
  try{
   if(files.length>64||files.some(f=>!Number.isSafeInteger(f.size)||f.size<0)||files.reduce((sum,f)=>sum+f.size,0)>2*1024*1024)throw Error('limit');
   const docs=[];
   for(const file of files){const raw=await file.text();if(request!==generation)return;const value=JSON.parse(raw);
    for(const entry of Array.isArray(value)?value:[value]){if(docs.length>=256)throw Error('limit');docs.push(entry);}
   }
   if(request!==generation)return;
   dispose=mountFleetDashboard(results,docs);status.textContent='Local JSON loaded; observations are untrusted claims.';
  }catch{if(request===generation){results.replaceChildren();status.textContent='Reports refused: invalid JSON or selection exceeds limits.';}}
  finally{if(request===generation)input.value='';}
 }
 input.addEventListener('change',load);clear.addEventListener('click',reset);reset();
 return ()=>{reset();input.removeEventListener('change',load);clear.removeEventListener('click',reset);if(wrap.parentNode===root)root.replaceChildren();};
}
