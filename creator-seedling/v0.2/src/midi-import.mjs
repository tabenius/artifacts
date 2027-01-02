/** Standard MIDI File 0/1 to portable polyphonic document data.
 * Pure JS, bounded, no dependencies or MIDI hardware required.
 * Temporal truth remains integer ticks, not floating-point audio seconds.
 * SMF type 2, SMPTE division, and proprietary SysEx playback are deliberately unsupported.
 */
const reject = m => {throw new Error('MIDI import: '+m)};
const MAX_BYTES=2_000_000, MAX_TRACKS=128, MAX_EVENTS=250_000;
const decodeMidiText=(bytes)=>new TextDecoder('utf-8',{fatal:false}).decode(bytes);
export function parseStandardMidi(input){
 const b=input instanceof Uint8Array?input:new Uint8Array(input);
 if(b.byteLength<14||b.byteLength>MAX_BYTES)reject('file size must be 14 bytes to 2 MB');
 const view=new DataView(b.buffer,b.byteOffset,b.byteLength);let pos=0,events=0;
 const need=(n,end=b.byteLength)=>{if(n<0||pos+n>end)reject('truncated or malformed input')};
 const u8=(end)=>{need(1,end);return b[pos++]};
 const u16=(end)=>{need(2,end);const x=view.getUint16(pos);pos+=2;return x};
 const u32=(end)=>{need(4,end);const x=view.getUint32(pos);pos+=4;return x};
 const tag=()=>{need(4);const x=String.fromCharCode(...b.subarray(pos,pos+4));pos+=4;return x};
 const vlq=(end)=>{let n=0;for(let i=0;i<4;i++){const c=u8(end);n=n*128+(c&127);if(!(c&128))return n;}reject('VLQ exceeds 4 bytes')};
 if(tag()!=='MThd')reject('missing MThd');
 const hlen=u32();if(hlen<6||hlen>1024)reject('invalid header length');
 const hEnd=pos+hlen;need(hlen);
 const format=u16(hEnd),count=u16(hEnd),division=u16(hEnd);pos=hEnd;
 if(![0,1].includes(format))reject('only Standard MIDI File format 0 and 1 supported');
 if(count<1||count>MAX_TRACKS||(format===0&&count!==1))reject('invalid track count');
 if(division&0x8000||division===0)reject('SMPTE timing unsupported; expected positive ticks per quarter note');
 const tracks=[],tempo=[],timeSignatures=[],warnings=[];
 for(let track=0;track<count;track++){
  if(tag()!=='MTrk')reject('expected MTrk chunk');
  const len=u32(),end=pos+len;need(len);
  let tick=0,running=null,ended=false,name='Track '+(track+1),programs=[],controlChanges=[],pitchBends=[],notes=[],active=new Map();
  const key=(channel,pitch)=>channel+':'+pitch;
  const off=(channel,pitch,velocity)=>{
   const k=key(channel,pitch),stack=active.get(k);
   if(!stack?.length){warnings.push('Unpaired note-off on track '+track+' channel '+channel+' pitch '+pitch);return}
   // FIFO pairing makes simultaneous same-pitch notes deterministic; the original event sequence is retained.
   const n=stack.shift();n.durationTicks=Math.max(0,tick-n.startTick);n.releaseVelocity=velocity;
   if(!stack.length)active.delete(k);
  };
  while(pos<end){
   if(++events>MAX_EVENTS)reject('event limit exceeded');
   tick+=vlq(end);if(!Number.isSafeInteger(tick))reject('time overflow');
   let status=u8(end),first=null;
   if(status<128){if(running===null)reject('running status with no previous channel message');first=status;status=running}
   else if(status<240)running=status;
   else running=null;
   if(status===0xff){
    const type=u8(end),size=vlq(end);need(size,end);
    const raw=b.subarray(pos,pos+size);pos+=size;
    if(type===0x2f){ended=true;if(pos!==end)warnings.push('Trailing bytes after track end '+track);pos=end;break}
    if(type===0x51){if(size!==3)reject('invalid tempo event');const us=raw[0]*65536+raw[1]*256+raw[2];if(!us)reject('zero tempo');tempo.push({tick,usPerQuarter:us,track})}
    if(type===0x58&&size===4)timeSignatures.push({tick,numerator:raw[0],denominator:2**raw[1],track});
    if(type===0x03)name=decodeMidiText(raw).slice(0,200);
    continue;
   }
   if(status===0xf0||status===0xf7){const size=vlq(end);need(size,end);pos+=size;warnings.push('SysEx skipped on track '+track);continue}
   if(status>=0xf0)reject('unsupported system message');
   const channel=status&0x0f,kind=status>>4;
   if(kind<8||kind>14)reject('unknown channel status');
   const a=first??u8(end),oneByte=kind===12||kind===13,bv=oneByte?0:u8(end);
   if(a>=128||(!oneByte&&bv>=128))reject('invalid channel data byte');
   if(kind===9&&bv>0){
    const n={id:'n'+track+'-'+notes.length,track,channel,pitch:a,velocity:bv,startTick:tick,durationTicks:null};
    notes.push(n);const k=key(channel,a);if(!active.has(k))active.set(k,[]);active.get(k).push(n);
   }else if(kind===8||(kind===9&&bv===0))off(channel,a,kind===8?bv:0);
   else if(kind===12)programs.push({tick,channel,program:a});
   else if(kind===11)controlChanges.push({tick,channel,controller:a,value:bv});
   else if(kind===14)pitchBends.push({tick,channel,value:a+(bv<<7)-8192});
  }
  if(pos!==end)reject('track parse mismatch');
  if(!ended)warnings.push('No end-of-track marker on track '+track);
  for(const stack of active.values())for(const n of stack){n.durationTicks=Math.max(0,tick-n.startTick);n.unterminated=true;warnings.push('Unterminated note '+n.id)}
  tracks.push({id:'track-'+track,index:track,name,endTick:tick,notes,programs,controlChanges,pitchBends});
 }
 if(pos<b.byteLength)warnings.push('Trailing bytes after declared tracks');
 tempo.sort((a,b)=>a.tick-b.tick||a.track-b.track);
 timeSignatures.sort((a,b)=>a.tick-b.tick||a.track-b.track);
 const totalNotes=tracks.reduce((n,t)=>n+t.notes.length,0);
 return {schema:'ragbaz.polyphony/v1',source:{format,ppq:division,byteLength:b.byteLength},tempo:tempo.length?tempo:[{tick:0,usPerQuarter:500000,track:0,default:true}],timeSignatures,tracks,summary:{tracks:tracks.length,notes:totalNotes},warnings};
}
/** A document entry suitable for ragbaz.document-index/v1; digest is caller supplied. */
export function polyphonyDocument(parsed,{id,title='Imported MIDI',sha256}={}){
 if(parsed?.schema!=='ragbaz.polyphony/v1'||!Array.isArray(parsed.tracks))reject('invalid parsed polyphony');
 if(typeof id!=='string'||!/^[a-z0-9][a-z0-9._:-]{0,127}$/i.test(id))reject('invalid document ID');
 return {id,kind:'music',title,provenance:'referenced',content:JSON.stringify(parsed),sourceDigest:sha256||null};
}
/** Derive note start/end in quarter-note units without rounding away ticks. */
export function flattenedPolyphonicNotes(parsed){
 if(parsed?.schema!=='ragbaz.polyphony/v1')reject('not a polyphonic document');
 return parsed.tracks.flatMap(t=>t.notes.map(n=>({...n,quarter:n.startTick/parsed.source.ppq,durationQuarter:n.durationTicks/parsed.source.ppq})))
 .sort((a,b)=>a.startTick-b.startTick||a.track-b.track||a.channel-b.channel||a.pitch-b.pitch);
}

/** Validate polyphony imported through workspace JSON before any HTML projection. */
export function validatePolyphony(parsed){
 const bad=message=>{throw new Error('Invalid polyphonic MIDI document: '+message)};
 const integer=(n,min=0,max=Number.MAX_SAFE_INTEGER)=>Number.isSafeInteger(n)&&n>=min&&n<=max;
 if(!parsed||typeof parsed!=='object'||parsed.schema!=='ragbaz.polyphony/v1')bad('schema');
 if(!parsed.source||![0,1].includes(parsed.source.format)||!integer(parsed.source.ppq,1,32767))bad('source');
 if(!Array.isArray(parsed.tracks)||parsed.tracks.length>128||!Array.isArray(parsed.tempo)||parsed.tempo.length>250000)bad('tracks or tempo');
 if(!parsed.summary||!integer(parsed.summary.notes,0,250000)||!integer(parsed.summary.tracks,0,128)||parsed.summary.tracks!==parsed.tracks.length)bad('summary');
 let total=0;
 for(const track of parsed.tracks){
  if(!track||!integer(track.index,0,127)||!integer(track.endTick)||!Array.isArray(track.notes)||track.notes.length>250000)bad('track');
  total+=track.notes.length;if(total>250000)bad('note limit');
  for(const note of track.notes){
   if(!note||!integer(note.pitch,0,127)||!integer(note.channel,0,15)||!integer(note.velocity,0,127)||!integer(note.startTick)||!integer(note.durationTicks)||note.startTick+note.durationTicks>Number.MAX_SAFE_INTEGER)bad('note');
   if(note.track!==track.index)bad('note track mismatch');
  }
 }
 if(total!==parsed.summary.notes)bad('note count mismatch');
 for(const tempo of parsed.tempo)if(!tempo||!integer(tempo.tick)||!integer(tempo.usPerQuarter,1,0xffffff))bad('tempo');
 if(!Array.isArray(parsed.warnings)||parsed.warnings.length>250000)bad('warnings');
 return true;
}
