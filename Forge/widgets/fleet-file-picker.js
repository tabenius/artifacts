import {mountFleetObservations} from './fleet-widget.js';
/** Explicit local JSON selection, never reads a URL, uploads or persists.
 * Replacing or clearing the selection invalidates asynchronous reads. */
export function mountFleetFilePicker(root){
 const doc=root.ownerDocument,wrap=doc.createElement('section'),label=doc.createElement('label');
 label.textContent='Select local CI, Forge, outputs or Akka JSON reports ';
 const input=doc.createElement('input');input.type='file';input.accept='.json,application/json';input.multiple=true;label.append(input);
 const clear=doc.createElement('button');clear.type='button';clear.textContent='Clear reports';
 const status=doc.createElement('p');status.setAttribute('role','status');
 const results=doc.createElement('div');wrap.append(label,clear,status,results);root.replaceChildren(wrap);
 let generation=0,dispose=()=>{};
 function reset(){generation++;dispose();dispose=()=>{};results.replaceChildren();input.value='';status.textContent='No reports loaded. Nothing is uploaded or saved.';}
 async function load(){
  const files=Array.from(input.files||[]);const request=++generation;dispose();dispose=()=>{};results.replaceChildren();
  status.textContent='Reading local reports…';
  try{
   if(files.length>64||files.some(f=>!Number.isSafeInteger(f.size)||f.size<0)||files.reduce((sum,f)=>sum+f.size,0)>2*1024*1024)throw Error('limit');
   const docs=[];
   for(const file of files){
    const raw=await file.text();if(request!==generation)return;
    const value=JSON.parse(raw);
    for(const entry of Array.isArray(value)?value:[value]){
     if(docs.length>=256)throw Error('limit');docs.push(entry);
    }
   }
   if(request!==generation)return;
   dispose=mountFleetObservations(results,docs);status.textContent='Local JSON loaded; observations are untrusted claims.';
  }catch{if(request===generation){results.replaceChildren();status.textContent='Reports refused: invalid JSON or selection exceeds limits.';}}
  finally{if(request===generation)input.value='';}
 }
 input.addEventListener('change',load);clear.addEventListener('click',reset);reset();
 return ()=>{reset();input.removeEventListener('change',load);clear.removeEventListener('click',reset);if(wrap.parentNode===root)root.replaceChildren();};
}
