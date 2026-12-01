import {ZipReader,ZipWriter,Uint8ArrayReader,Uint8ArrayWriter} from '@zip.js/zip.js';
import {VFS,check,safePath,concat} from './vfs.js';
export const DEFAULT_POLICY=Object.freeze({archive:32*1024*1024,expanded:64*1024*1024,entry:16*1024*1024,entries:512});
export async function readZip(bytes,policy=DEFAULT_POLICY,options={}){
 check(bytes instanceof Uint8Array&&bytes.length<=policy.archive,'ZIP input exceeds budget');
 const reader=new ZipReader(new Uint8ArrayReader(bytes),{useWebWorkers:false,strictness:'strict'});
 try{
  const entries=await reader.getEntries();check(entries.length<=policy.entries,'too many entries');
  let total=0;const paths=new Set();
  for(const e of entries){
   const path=safePath(e.directory?e.filename.replace(/\/$/,''):e.filename);
   const name=path.toLowerCase();check(!paths.has(name),'duplicate ZIP path');paths.add(name);
   const type=(e.externalFileAttributes>>>16)&0o170000;
   check(!e.encrypted&&!e.symbolicLink&&(!type||type===(e.directory?0o040000:0o100000)),'unsupported ZIP entry type');
   check(Number.isSafeInteger(e.uncompressedSize)&&e.uncompressedSize>=0&&e.uncompressedSize<=policy.entry,'ZIP entry exceeds budget');
   total+=e.uncompressedSize;check(total<=policy.expanded,'ZIP expansion exceeds budget');
   if(e.directory)check(e.uncompressedSize===0,'directory with data');
  }
  const vfs=new VFS({...options,budget:policy.expanded});
  for(const e of entries){if(e.directory)continue;const parts=[];let size=0;
   const writer=new WritableStream({write(chunk){size+=chunk.length;check(size<=e.uncompressedSize&&size<=policy.entry,'ZIP actual expansion exceeds budget');parts.push(chunk.slice());}});
   await e.getData(writer,{checkCrc32:true,useWebWorkers:false,strictness:'strict'});check(size===e.uncompressedSize,'ZIP size mismatch');await vfs.put(e.filename,concat(parts));
  }
  return vfs;
 }finally{await reader.close();}
}
export async function writeZip(files){
 const writer=new ZipWriter(new Uint8ArrayWriter(),{useWebWorkers:false});
 // Store only; deterministic metadata; no local time, compression or runtime-specific codec.
 for(const path of [...files.keys()].sort()){safePath(path);await writer.add(path,new Uint8ArrayReader(files.get(path)),{level:0,lastModDate:new Date(2000,0,1,0,0,0),extendedTimestamp:false,unixMode:0o100644,dataDescriptor:false});}
 return writer.close();
}
