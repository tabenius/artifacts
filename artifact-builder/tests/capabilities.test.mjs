import test from 'node:test';
import assert from 'node:assert/strict';
import {VFS} from '../src/vfs.js';
import {createScopedContent} from '../src/content-session.js';
import {declareCapabilities,browserSourceCapabilities,browserInboxCapabilities,buildJobCapabilities} from '../src/capabilities.js';
test('each substrate exposes its own conservative guarantees',()=>{
 const vfs=new VFS({budget:1024});
 const {reader,writer}=createScopedContent(vfs,{stageBudget:512});
 assert.equal(vfs.capabilities.boundedRangeRead,false);
 assert.equal(vfs.capabilities.maximumObjectBytes,1024n);
 assert.equal(reader.capabilities().maximumObjectBytes,512n);
 assert.equal(reader.capabilities().boundedRangeRead,true);
 assert.equal(writer.capabilities(),reader.capabilities());
 for(const c of [vfs.capabilities,reader.capabilities(),browserSourceCapabilities,browserInboxCapabilities,buildJobCapabilities]){
  assert.equal(c.durablePublication,false); assert.equal(c.encryptedAtRest,false);
  assert.equal(c.independentRecovery,false); assert.equal(Object.isFrozen(c),true);
 }
 assert.equal(browserInboxCapabilities.transactions,true);
 assert.equal(browserSourceCapabilities.boundedRangeRead,false);
 assert.throws(()=>declareCapabilities({atomicCreateIfAbsent:true}),/missing/);
});
