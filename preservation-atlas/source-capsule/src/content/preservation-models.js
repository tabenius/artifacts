// Pure educational models: no network, file access, credential handling or production authority.
export const LAB_IDS = Object.freeze(['cas','placement','backup','topology','evacuation','stream','forensics','contracts']);
export function dedup(shared, edit) {
  const versions = [['A','B','C','D'], ['A', edit ? 'E':'B','C','D']];
  const physical = shared ? new Set(versions.flat()).size : versions.reduce((sum,v)=>sum+new Set(v).size,0);
  return {versions, physical, logical:8, saved:8-physical};
}
export function placement(packLost, replica) {
  return ['A','B','C'].map((id,i)=>({id,primary:i===0?'Loose object':'Pack P',available:i===0||!packLost||replica,via:i===0?'Loose object':!packLost?'Pack P':replica?'Independent replica':'Missing'}));
}
export function recovery(stage, changed) {
  const labels=['Snapshot recorded','Repository checked','Restored to empty destination','Compared to expected inventory'];
  return labels.map((label,i)=>({label,status:i>stage?'pending':i===3&&changed?'failed':'passed'}));
}
export const DESTINATIONS = [
  {id:'laptop',name:'Laptop',zone:'Local site',encrypted:false},
  {id:'phone',name:'Phone',zone:'Local site',encrypted:false},
  {id:'usb',name:'USB at another site',zone:'Remote physical site',encrypted:true},
  {id:'remote',name:'Encrypted S3/R2',zone:'Cloud account',encrypted:true},
];
export function topology(site, cloud, key) {
  const copies=DESTINATIONS.map(d=>({...d,available:!(site&&d.zone==='Local site')&&!(cloud&&d.id==='remote')&&!(key&&d.encrypted)}));
  return {copies,domains:new Set(copies.filter(d=>d.available).map(d=>d.zone)).size};
}
export const UNITS = Object.freeze([
  {id:'seed',label:'Recovery seed',mb:.5,tier:4,value:100,rebuild:0,requires:[]},
  {id:'ontology',label:'Contracts & ontology',mb:2,tier:4,value:98,rebuild:0,requires:['seed']},
  {id:'decisions',label:'Original decisions',mb:4,tier:4,value:100,rebuild:0,requires:['ontology']},
  {id:'design',label:'Original designs',mb:25,tier:3,value:94,rebuild:0,requires:['ontology']},
  {id:'source',label:'Source & build recipes',mb:48,tier:2,value:92,rebuild:120,requires:['ontology']},
  {id:'binary',label:'Costly compiled binary',mb:110,tier:1,value:75,rebuild:14400,requires:['source']},
  {id:'oci',label:'OCI image',mb:250,tier:1,value:60,rebuild:720,requires:['source']},
  {id:'cache',label:'Preview cache',mb:80,tier:0,value:15,rebuild:15,requires:[]}
]);
export function evacuation({mode, seconds, rate, capacity}) {
  const lookup=new Map(UNITS.map(x=>[x.id,x]));
  const selected=new Set(),steps=[];let elapsed=0,bytes=0;
  const closure=(id, out=new Set())=>{for(const dep of lookup.get(id).requires)closure(dep,out);out.add(id);return out;};
  const score=u=>u.value*100+(mode==='continuity'?Math.min(u.rebuild,525600):mode==='balanced'?Math.min(u.rebuild,1440)/60:0);
  while(true){
    const choices=UNITS.filter(u=>!selected.has(u.id)).map(u=>{
      const remaining=[...closure(u.id)].filter(id=>!selected.has(id));
      const size=remaining.reduce((n,id)=>n+lookup.get(id).mb,0);
      const time=remaining.reduce((n,id)=>n+lookup.get(id).mb/rate+.35,0);
      return {u,remaining,size,time};
    }).filter(x=>x.size+bytes<=capacity&&x.time+elapsed<=seconds)
      .sort((a,b)=>b.u.tier-a.u.tier||score(b.u)/b.time-score(a.u)/a.time||a.u.id.localeCompare(b.u.id));
    if(!choices.length)break;
    for(const id of choices[0].remaining){
      const u=lookup.get(id);const start=elapsed;elapsed+=u.mb/rate+.35;bytes+=u.mb;selected.add(id);
      steps.push({...u,start,end:elapsed});
    }
  }
  return {steps,elapsed,bytes,deferred:UNITS.filter(u=>!selected.has(u.id))};
}
export function stream(frame, arrived) {
  const size=24,logical=6;const frames=Array.from({length:Math.ceil(size/frame)},(_,i)=>({start:i*frame,end:Math.min(size,(i+1)*frame)}));
  const delivered=Math.min(size,frames.slice(0,arrived).at(-1)?.end||0);
  return {frames,delivered,prefix:Math.floor(delivered/logical)*logical,complete:delivered===size};
}
export async function hashChain(records) {
  let prev='0'.repeat(64);const out=[];
  for(const [index,text] of records.entries()){
    const preimage=JSON.stringify(['atlas.chain.demo/1',index,prev,text]);
    const bytes=await crypto.subtle.digest('SHA-256',new TextEncoder().encode(preimage));
    const digest=[...new Uint8Array(bytes)].map(x=>x.toString(16).padStart(2,'0')).join('');
    out.push({index,text,prev,digest});prev=digest;
  }
  return out;
}
export function offset(value) {
  if(!/^(0|[1-9][0-9]{0,19})$/.test(value)||BigInt(value)>18446744073709551615n)throw Error('Not a canonical u64');
  return {exact:BigInt(value).toString(),number:String(Number(value)),loss:BigInt(Number(value))!==BigInt(value)};
}
