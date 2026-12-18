// Explicit capabilities of the selected implementation, not storage availability,
// authorization, quota reservation or evidence of independent recovery.
export function declareCapabilities(spec) {
 const required=['atomicCreateIfAbsent','durablePublication','boundedRangeRead','transactions','maximumObjectBytes','encryptedAtRest','independentRecovery','resumable'];
 for(const key of required) {
  if(!Object.hasOwn(spec,key))throw Error('missing substrate capability: '+key);
  if(key==='maximumObjectBytes'){
   if(spec[key]!==null&&(typeof spec[key]!=='bigint'||spec[key]<0n))throw Error('invalid object limit');
  }else if(typeof spec[key]!=='boolean')throw Error('invalid substrate capability: '+key);
 }
 return Object.freeze({schema:'ragbaz.substrate-capabilities/1',...spec});
}
export const browserSourceCapabilities=declareCapabilities({
 atomicCreateIfAbsent:true,durablePublication:false,boundedRangeRead:false,transactions:true,
 maximumObjectBytes:32n*1024n*1024n,encryptedAtRest:false,independentRecovery:false,resumable:true,
 scope:'IndexedDB source archive; atomic chunks, recipes, root and selection; verified restore while origin survives',
 rangeMode:'none',recovery:'verified-local-restore',sessionPersistence:true,atomicRootCommit:true,externalBackup:false
});
export const browserInboxCapabilities=declareCapabilities({
 atomicCreateIfAbsent:true,durablePublication:false,boundedRangeRead:false,transactions:true,
 maximumObjectBytes:256n*1024n,encryptedAtRest:false,independentRecovery:false,resumable:true,
 scope:'IndexedDB canonical event/state JSON; receipt plus waiting, replay and acknowledgement',
 rangeMode:'none',recovery:'local-replay'
});
export const buildJobCapabilities=declareCapabilities({
 atomicCreateIfAbsent:true,durablePublication:false,boundedRangeRead:false,transactions:true,
 maximumObjectBytes:32n*1024n*1024n,encryptedAtRest:false,independentRecovery:false,resumable:true,
 scope:'IndexedDB source and output ZIP payload; atomic job/inbox transitions; Web Locks required to resume',
 rangeMode:'none',recovery:'manual-retry-and-verified-output'
});
