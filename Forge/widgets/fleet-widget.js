import {projectFleetDocuments} from './fleet-observations.js';

/** Shared DOM widget; caller supplies an authorized, already bounded document set.
 * No global listeners, network, storage, links or mutations. */
export function mountFleetObservations(root, documents) {
  const doc=root.ownerDocument;
  const make=(tag,value,cls)=>{const el=doc.createElement(tag);if(value!==undefined)el.textContent=value;if(cls)el.className=cls;return el;};
  let rows;
  try {rows=projectFleetDocuments(documents);}catch{root.replaceChildren(make('p','Fleet observation rejected. No status inferred.','fleet-empty'));return ()=>root.replaceChildren();}
  const view=make('section',undefined,'fleet-observations');
  view.setAttribute('aria-label','Fleet observations');
  view.append(make('p','Reported observations only. Availability, test outcome, storage integrity and authority are separate. No actions are enabled.','fleet-notice'));
  const label=make('label','Filter observations ');
  const filter=make('input');filter.type='search';filter.placeholder='Repository, workflow or state';label.append(filter);view.append(label);
  const status=make('p');status.setAttribute('role','status');view.append(status);
  const list=make('div',undefined,'fleet-list');view.append(list);
  const render=()=>{
    const query=filter.value.trim().toLowerCase();
    const shown=rows.filter(r=>[r.kind,r.title,r.state,...r.fields.flat()].some(v=>v.toLowerCase().includes(query)));
    list.replaceChildren();status.textContent=shown.length+' of '+rows.length+' observations';
    for(const r of shown){
      const card=make('article',undefined,'fleet-card');
      card.append(make('h3',r.title),make('p',r.kind+' · '+r.state,'fleet-state'));
      const dl=make('dl');
      for(const [name,value] of r.fields){dl.append(make('dt',name),make('dd',value));}
      card.append(dl);list.append(card);
    }
    if(!shown.length)list.append(make('p','No matching observations.','fleet-empty'));
  };
  filter.addEventListener('input',render);root.replaceChildren(view);render();
  return ()=>{filter.removeEventListener('input',render);if(view.parentNode===root)root.replaceChildren();};
}
