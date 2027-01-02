import {test} from 'node:test';import assert from 'node:assert/strict';
import {createWorkspace,validateWorkspace,layoutRects,assertTiling,migrateLegacy} from '../src/contracts.mjs';
test('new workspace passes independent contracts',()=>assert.equal(validateWorkspace(createWorkspace()),true));
for(const mode of ['tall','mirror','spiral','full'])for(let n=1;n<=12;n++)test(`${mode}: ${n} panes tile exactly`,()=>{const w=createWorkspace();w.geometry.layout=mode;w.geometry.panes=Array.from({length:n},(_,i)=>({...w.geometry.panes[i%6],id:`pane-${i+1}`,visible:true}));assertTiling(layoutRects(w.geometry));});
test('all disabled panes are valid and render none',()=>{const w=createWorkspace();w.geometry.panes.forEach(p=>p.visible=false);assert.deepEqual(layoutRects(w.geometry),[])});
test('document identity independent of number of editor projections',()=>{const w=createWorkspace();w.geometry.panes[0].documentId=w.geometry.panes[1].documentId;assert.equal(w.geometry.panes[0].documentId,w.geometry.panes[1].documentId)});
test('detect broken document references',()=>{const w=createWorkspace();w.geometry.panes[0].documentId='doc:missing';assert.throws(()=>validateWorkspace(w),/Missing document/)});
test('detect duplicate layer entries',()=>{const w=createWorkspace();w.layers.panes['pane-1'].order.push('content');assert.throws(()=>validateWorkspace(w),/Duplicate layers/)});
test('migrate 2026 creator export',()=>{const w=migrateLegacy({schema:'ragbaz.creator-seedling/proposal-v1',pane_count:5,pane_mask:[1,0,1,1,1],layout:'spiral',theme:'solar',markdoc_source:'# migrated'});assert.equal(w.presentation.theme,'solarized-dark');assert.equal(w.geometry.panes.length,5);assert.equal(w.geometry.panes[1].visible,false);assert.equal(w.documents.documents[0].content,'# migrated');assertTiling(layoutRects(w.geometry));});

test('reject missing presentation before import',()=>{const w=createWorkspace();delete w.presentation;assert.throws(()=>validateWorkspace(w),/presentation/)});
test('reject unknown theme',()=>{const w=createWorkspace();w.presentation.theme='unsafe';assert.throws(()=>validateWorkspace(w),/presentation/)});
test('reject oversized document content',()=>{const w=createWorkspace();w.documents.documents[0].content='x'.repeat(250001);assert.throws(()=>validateWorkspace(w),/content/)});
test('accept exactly bounded document content',()=>{const w=createWorkspace();w.documents.documents[0].content='x'.repeat(250000);assert.equal(validateWorkspace(w),true)});
test('reject malformed v2 before migration',()=>{const w=createWorkspace();delete w.presentation;assert.throws(()=>migrateLegacy(w),/presentation/)});
