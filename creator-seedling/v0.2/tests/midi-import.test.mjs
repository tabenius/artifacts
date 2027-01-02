import test from 'node:test';
import assert from 'node:assert/strict';
import {parseStandardMidi,polyphonyDocument,flattenedPolyphonicNotes,validatePolyphony} from '../src/midi-import.mjs';
import {validateDocumentIndex} from '../src/contracts.mjs';
const u16=n=>[(n>>8)&255,n&255],u32=n=>[(n>>>24)&255,(n>>>16)&255,(n>>>8)&255,n&255];
const vlq=n=>{const a=[n&127];while(n>>=7)a.unshift((n&127)|128);return a};
const bytes=s=>[...s].map(c=>c.charCodeAt(0));
function smf(format,ppq,tracks){return Uint8Array.from([...bytes('MThd'),...u32(6),...u16(format),...u16(tracks.length),...u16(ppq),...tracks.flatMap(t=>[...bytes('MTrk'),...u32(t.length),...t])])}
const end=[0,255,47,0];
test('type 0 simultaneous triad stays three overlapping notes',()=>{
 const track=[0,0x90,60,90,0,64,100,0,67,110,...vlq(480),0x80,60,0,0,64,0,0,67,0,...end];
 const p=parseStandardMidi(smf(0,480,[track]));
 assert.equal(p.summary.notes,3);
 assert.deepEqual(p.tracks[0].notes.map(n=>[n.pitch,n.startTick,n.durationTicks]),[[60,0,480],[64,0,480],[67,0,480]]);
 assert.equal(flattenedPolyphonicNotes(p)[2].durationQuarter,1);
});
test('type 1 tracks, channel identity, tempo and controllers preserved',()=>{
 const tempo=[0,255,81,3,7,161,32,...end];
 const first=[0,0xc0,10,0,0x90,60,70,...vlq(120),0x80,60,10,...end];
 const second=[...vlq(60),0x91,72,100,0,0xb1,64,127,...vlq(120),0x81,72,0,...end];
 const p=parseStandardMidi(smf(1,240,[tempo,first,second]));
 assert.equal(p.summary.notes,2);assert.equal(p.tempo[0].usPerQuarter,500000);
 assert.equal(p.tracks[1].programs[0].program,10);
 assert.equal(p.tracks[2].controlChanges[0].controller,64);
 assert.equal(p.tracks[2].notes[0].startTick,60);
 assert.equal(p.tracks[2].notes[0].durationTicks,120);
 const entry=polyphonyDocument(p,{id:'doc:imported',title:'Example MIDI'});
 assert.equal(validateDocumentIndex({schema:'ragbaz.document-index/v1',documents:[entry]}),true);
});
test('overlapping same-pitch events are deterministically paired FIFO',()=>{
 const t=[0,0x90,60,80,...vlq(10),60,100,...vlq(10),0x80,60,0,...vlq(10),60,0,...end];
 const p=parseStandardMidi(smf(0,480,[t]));
 assert.deepEqual(p.tracks[0].notes.map(n=>n.durationTicks),[20,20]);
});
test('malformed, unsupported and truncated inputs fail',()=>{
 assert.throws(()=>parseStandardMidi(new Uint8Array(8)),/size/);
 assert.throws(()=>parseStandardMidi(smf(2,480,[end])),/format/);
 assert.throws(()=>parseStandardMidi(smf(0,0,[end])),/ticks/);
 const broken=smf(0,480,[[0,0x90,60]]);
 assert.throws(()=>parseStandardMidi(broken),/truncated|malformed/);
});
test('note-on velocity zero closes note and running status works',()=>{
 const t=[0,0x90,60,80,...vlq(240),60,0,...end];
 const p=parseStandardMidi(smf(0,480,[t]));assert.equal(p.tracks[0].notes[0].durationTicks,240);
});

test('reject imported workspace polyphony with forged HTML summary',()=>{
 const p=parseStandardMidi(smf(0,480,[[0,0x90,60,90,...vlq(480),0x80,60,0,...end]]));
 assert.equal(validatePolyphony(p),true);
 p.summary.notes='<img src=x onerror=alert(1)>';
 assert.throws(()=>validatePolyphony(p),/summary/);
});
test('reject malicious or nonsensical note timing and pitch',()=>{
 const p=parseStandardMidi(smf(0,480,[[0,0x90,60,90,...vlq(480),0x80,60,0,...end]]));
 p.tracks[0].notes[0].pitch='70" onmouseover="alert(1)';
 assert.throws(()=>validatePolyphony(p),/note/);
 p.tracks[0].notes[0].pitch=60;
 p.tracks[0].notes[0].durationTicks=Infinity;
 assert.throws(()=>validatePolyphony(p),/note/);
});
test('polyphonic validator accepts a document spanning the full MIDI pitch range',()=>{
 const t=[0,0x90,0,80,0,127,80,...vlq(480),0x80,0,0,0,127,0,...end];
 const p=parseStandardMidi(smf(0,480,[t]));
 assert.equal(validatePolyphony(p),true);
 assert.equal(p.tracks[0].notes[0].pitch,0);
 assert.equal(p.tracks[0].notes[1].pitch,127);
});
