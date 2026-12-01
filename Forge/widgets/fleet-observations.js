/** Read-only projection of Forge's existing v1 documents. Never fetch, dispatch,
 * resolve storage keys, trust a manifest, or render credentials/URLs. Host owns
 * selection and authorization. The UI projection is not a full schema validator. */
const AV=['available','missing','unsupported','unavailable'];
const ST=['queued','in_progress','completed','waiting','pending','requested','unknown'];
const CO=['passed','failed','cancelled','skipped','neutral','action_required','stale','timed_out','startup_failure','unknown'];
const HEX=/^[a-f0-9]{64}$/;
const COMMIT=/^[a-f0-9]{40}(?:[a-f0-9]{24})?$/;
const plain=x=>x!==null&&typeof x==='object'&&!Array.isArray(x);
const text=(x,n=255)=>typeof x==='string'&&x.length>0&&x.length<=n&&!/[\x00-\x1f\x7f]/.test(x);
const count=x=>Number.isSafeInteger(x)&&x>=0;
const time=x=>text(x,40)&&/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z$/.test(x)&&Number.isFinite(Date.parse(x));
const repo=x=>plain(x)&&typeof x.forge==='string'&&/^[a-z0-9][a-z0-9.-]{0,62}$/.test(x.forge)&&[x.owner,x.name].every(v=>typeof v==='string'&&/^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/.test(v));
const label=x=>x.forge+': '+x.owner+'/'+x.name;
const reject=()=>{throw new TypeError('Invalid fleet observation');};
const row=(kind,title,state,fields)=>({kind,title,state,fields});
const key=x=>text(x,1024)&&!/^\/|\s|(^|\/)\.\.?(\/|$)/.test(x);
function observed(d){
 if(!AV.includes(d.availability)||!time(d.observed_at))reject();
 if(d.availability!=='available'&&!text(d.reason,500))reject();
}
export function projectFleetDocument(d){
 if(!plain(d))reject();
 switch(d.schema){
 case 'ragbaz.ci.run-observation/1': {
  if(!repo(d.repository)||!text(d.workflow))reject(); observed(d);
  const fields=[['Repository',label(d.repository)],['Observed UTC',d.observed_at]];
  if(d.availability!=='available'){
   if(Object.hasOwn(d,'run'))reject();
   return row('ci',d.workflow,d.availability,fields);
  }
  const r=d.run;
  if(!plain(r)||!text(r.id,64)||!ST.includes(r.status)||typeof r.commit!=='string'||!COMMIT.test(r.commit)||
     (r.status==='completed'?!CO.includes(r.conclusion):Object.hasOwn(r,'conclusion')))reject();
  fields.push(['Run',r.id],['Commit',r.commit],['Status',r.status]);
  if(r.status==='completed')fields.push(['Conclusion',r.conclusion]);
  if(Object.hasOwn(d,'commit')){
   if(typeof d.commit!=='string'||!COMMIT.test(d.commit))reject();
   fields.push(['Requested commit',d.commit],['Commit match',d.commit===r.commit?'matches':'different']);
  }
  return row('ci',d.workflow,r.status==='completed'?r.conclusion:r.status,fields);
 }
 case 'ragbaz.ci.placement/1':
  if(!repo(d.repository)||!['github','local','both'].includes(d.target)||!time(d.updated_at)||(d.target!=='github'&&!repo(d.local)))reject();
  return row('placement',label(d.repository),d.target,[['Configured target',d.target],['Reported UTC',d.updated_at],...(d.target==='github'?[]:[['Local mirror',label(d.local)]])]);
 case 'ragbaz.ci.outputs/1': {
  if(!repo(d.repository)||!text(d.run_id,64)||!text(d.workflow)||typeof d.commit!=='string'||!COMMIT.test(d.commit)||!time(d.created_at)||!Array.isArray(d.objects)||d.objects.length>10000)reject();
  let total=0;const keys=new Set();
  for(const o of d.objects){
   if(!plain(o)||!key(o.key)||keys.has(o.key)||typeof o.sha256!=='string'||!HEX.test(o.sha256)||!count(o.size)||!Number.isSafeInteger(total+o.size))reject();
   keys.add(o.key);total+=o.size;
  }
  for(const field of ['sbom','provenance'])if(Object.hasOwn(d,field)&&!keys.has(d[field]))reject();
  const fields=[['Repository',label(d.repository)],['Run',d.run_id],['Commit',d.commit],['Reported UTC',d.created_at],['Objects',String(keys.size)],['Declared bytes',String(total)],['SBOM reference',d.sbom?'present':'not reported'],['Provenance reference',d.provenance?'present':'not reported'],['Integrity','not independently checked']];
  return row('artifacts',d.workflow,'reported',fields);
 }
 case 'ragbaz.forge.mirror-observation/1': {
  if(!repo(d.source)||!repo(d.destination)||!['pull-mirror','host-push'].includes(d.mode))reject(); observed(d);
  const fields=[['Source',label(d.source)],['Destination',label(d.destination)],['Mode',d.mode],['Observed UTC',d.observed_at]];
  if(d.availability==='available'){
   if(typeof d.verified!=='boolean'||typeof d.refs_sha256!=='string'||!HEX.test(d.refs_sha256)||!count(d.ref_count))reject();
   fields.push(['Refs',String(d.ref_count)],['Refs match',d.verified?'reported match':'reported mismatch']);
  }
  if(d.bundle!==undefined&&d.availability==='available'){
   if(!plain(d.bundle)||typeof d.bundle.sha256!=='string'||!HEX.test(d.bundle.sha256)||!count(d.bundle.size)||typeof d.bundle.restored!=='boolean')reject();
   fields.push(['Bundle bytes',String(d.bundle.size)],['Bundle restoration',d.bundle.restored?'reported restored':'not verified']);
  }
  return row('forge',label(d.destination),d.availability,fields);
 }
 case 'ragbaz.forge.endpoint/1': {
  if(typeof d.id!=='string'||!(/^[a-z0-9][a-z0-9.-]{0,62}$/).test(d.id)||!['github','forgejo','gitea'].includes(d.dialect)||!plain(d.capabilities))reject();
  const names=['workflow_runs','workflow_dispatch','variables','pull_mirrors','oci_registry'];
  if(names.some(k=>typeof d.capabilities[k]!=='boolean'))reject();
  return row('forge',d.id,'configured',[['Dialect',d.dialect],...names.map(k=>[k,d.capabilities[k]?'supported':'unsupported']),['Authority','not established']]);
 }
 case undefined: {
  // Akka's exact unsigned in-toto/SLSA build or act observation, not arbitrary SLSA.
  if(d._type!=='https://in-toto.io/Statement/v1'||d.predicateType!=='https://slsa.dev/provenance/v1'||!Array.isArray(d.subject)||d.subject.length>10000)reject();
  const b=d.predicate?.buildDefinition,r=d.predicate?.runDetails;
  if(!plain(b)||!plain(r)||!['https://ragbaz.cc/akka/build/v1','https://ragbaz.cc/akka/ci/v1'].includes(b.buildType))reject();
  const target=b.internalParameters?.target;
  if(!['core','desktop','docs','android','full','runner'].includes(target)||r.builder?.id!=='https://ragbaz.cc/akka/'+target)reject();
  if(!time(r.metadata?.startedOn)||!time(r.metadata?.finishedOn)||Date.parse(r.metadata.finishedOn)<Date.parse(r.metadata.startedOn))reject();
  const names=new Set();
  for(const s of d.subject){if(!plain(s)||!key(s.name)||names.has(s.name)||typeof s.digest?.sha256!=='string'||!HEX.test(s.digest.sha256))reject();names.add(s.name);}
  if(!Array.isArray(r.byproducts)||r.byproducts.length>64)reject();
  const outcomes=r.byproducts.filter(x=>x?.name==='outcome');
  if(outcomes.length!==1||typeof outcomes[0].content!=='string'||!/^success$|^failure(?: \\(act exit -?\\d+\\))?$/.test(outcomes[0].content))reject();
  if(!Array.isArray(b.resolvedDependencies)||b.resolvedDependencies.length>256)reject();
  const dep=b.resolvedDependencies.filter(x=>x?.uri==='oci://ragbaz-akka:'+target);
  if(dep.length>1||dep.some(x=>typeof x.digest?.sha256!=='string'||!HEX.test(x.digest.sha256)))reject();
  return row('akka',target+' · '+b.buildType.split('/').at(-2),outcomes[0].content==='success'?'reported success':'reported failure',[
   ['Started UTC',r.metadata.startedOn],['Finished UTC',r.metadata.finishedOn],['Declared outputs',String(names.size)],
   ['Builder image',dep.length?'sha256:'+dep[0].digest.sha256:'not reported'],['Signature','not verified'],['Output integrity','not independently checked']]);
 }
 default: reject();
 }
}
export function projectFleetDocuments(documents){
 if(!Array.isArray(documents)||documents.length>256)reject();
 return documents.map(projectFleetDocument);
}
