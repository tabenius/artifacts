// Portable substrate declaration. No credentials, paths, URLs, source IDs,
// permissions, health checks or independent verification belong to this record.
const schema='ragbaz.substrate-report/1';
const keys=['id','configured','atomic_create_if_absent','durable_publication','range_reads','range_mode','transactions','maximum_object_bytes','encrypted_at_rest','independent_recovery','resumable'];
const flags=['atomic_create_if_absent','durable_publication','range_reads','transactions','encrypted_at_rest','independent_recovery','resumable'];
const modes=['none','direct','buffered-verified','clamped','unspecified'];
const slug=x=>typeof x==='string'&&/^[a-z][a-z0-9-]{0,63}$/.test(x);
const object=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const exact=(x,fields)=>object(x)&&Object.keys(x).length===fields.length&&fields.every(k=>Object.hasOwn(x,k));
const bad=()=>{throw new TypeError('Invalid substrate declaration');};
const max=x=>x===null||typeof x==='string'&&/^(0|[1-9][0-9]{0,19})$/.test(x)&&BigInt(x)<=18446744073709551615n;
export function validateSubstrateReport(value){
 if(!exact(value,['schema','producer','substrates'])||value.schema!==schema||!slug(value.producer)||!Array.isArray(value.substrates)||!value.substrates.length||value.substrates.length>32)bad();
 const seen=new Set();
 const substrates=value.substrates.map(s=>{
  if(!exact(s,keys)||!slug(s.id)||seen.has(s.id)||!(s.configured===null||typeof s.configured==='boolean')||flags.some(k=>typeof s[k]!=='boolean')||!max(s.maximum_object_bytes)||!modes.includes(s.range_mode)||s.range_reads!==['direct','buffered-verified','clamped'].includes(s.range_mode))bad();
  seen.add(s.id);
  return Object.fromEntries(keys.map(k=>[k,s[k]]));
 });
 return {schema,producer:value.producer,substrates};
}
export function makeSubstrateReport(producer,substrates){return validateSubstrateReport({schema,producer,substrates});}
export function projectSubstrateReport(raw){
 const value=validateSubstrateReport(raw), flag=v=>v?'declared':'not guaranteed', configured=v=>v===null?'not assessed':v?'configured (not health)':'not configured';
 return value.substrates.map(s=>({kind:'substrate',title:value.producer+' · '+s.id,state:'implementation declaration',fields:[
  ['Configuration',configured(s.configured)],['Atomic creation',flag(s.atomic_create_if_absent)],['Durable publication',flag(s.durable_publication)],
  ['Range access',s.range_reads?s.range_mode:'not guaranteed'],['Transactions',flag(s.transactions)],
  ['Maximum logical object bytes',s.maximum_object_bytes??'unspecified (not unlimited)'],
  ['Encryption at rest',flag(s.encrypted_at_rest)],['Independent recovery',flag(s.independent_recovery)],['Resumability',flag(s.resumable)],
  ['Evidence','not independently verified; no caller authorization implied']
 ]}));
}
