import test from 'node:test';
import assert from 'node:assert/strict';
import {builderReport} from '../src/substrate-report.js';
import {VFS} from '../src/vfs.js';
import {projectSubstrateReport} from '../contracts/vendor/common/substrate-report.js';
test('hosted capability declaration refuses to advertise retained stores as configured',()=>{
 const vfs=new VFS({budget:128});
 const report=builderReport({vfs,hosted:true});assert.equal(report.substrates[0].maximum_object_bytes,'128');
 assert.ok(report.substrates.slice(1).every(s=>s.configured===false));
 assert.equal(projectSubstrateReport(report).length,4);
 assert.ok(builderReport().substrates.every(s=>s.configured===null));
});
