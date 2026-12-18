import {makeSubstrateReport} from '../contracts/vendor/common/substrate-report.js';
import {browserSourceCapabilities,browserInboxCapabilities,buildJobCapabilities} from './capabilities.js';
const row=(id,c,configured)=>({id,configured,atomic_create_if_absent:c.atomicCreateIfAbsent,durable_publication:c.durablePublication,range_reads:c.boundedRangeRead,range_mode:c.rangeMode,transactions:c.transactions,maximum_object_bytes:c.maximumObjectBytes===null?null:String(c.maximumObjectBytes),encrypted_at_rest:c.encryptedAtRest,independent_recovery:c.independentRecovery,resumable:c.resumable});
export function builderReport({vfs,hosted=false}={}){
 const rows=[row('indexeddb-source',browserSourceCapabilities,hosted?false:null),row('indexeddb-inbox',browserInboxCapabilities,hosted?false:null),row('indexeddb-jobs',buildJobCapabilities,hosted?false:null)];
 if(vfs)rows.unshift(row('memory-vfs',vfs.capabilities,true));
 return makeSubstrateReport('artifact-builder',rows);
}
