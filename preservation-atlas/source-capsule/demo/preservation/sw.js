// Scope-local immutable educational assets; never cache private manuscripts.
const RELEASE=/*RELEASE*/null;
const ASSETS=/*ASSETS*/{};
const SCOPE=self.registration.scope;
const CACHE='ragbaz-atlas-'+encodeURIComponent(SCOPE)+'-'+RELEASE;
const prefix='ragbaz-atlas-'+encodeURIComponent(SCOPE)+'-';
async function digest(response){return [...new Uint8Array(await crypto.subtle.digest('SHA-256',await response.clone().arrayBuffer()))].map(x=>x.toString(16).padStart(2,'0')).join('');}
self.addEventListener('install',event=>event.waitUntil((async()=>{if(!RELEASE)throw Error('Unbuilt atlas');const cache=await caches.open(CACHE);try{for(const [name,expected] of Object.entries(ASSETS)){if(!/^[a-z0-9][a-z0-9.-]*$/.test(name))throw Error('Invalid asset');const url=new URL(name,SCOPE);const response=await fetch(url,{credentials:'omit',cache:'reload',redirect:'error'});if(!response.ok||await digest(response)!==expected)throw Error('Asset integrity mismatch');await cache.put(url,response);}}catch(error){await caches.delete(CACHE);throw error;}})()));
self.addEventListener('activate',event=>event.waitUntil((async()=>{for(const name of await caches.keys())if(name.startsWith(prefix)&&name!==CACHE)await caches.delete(name);await self.clients.claim();})()));
self.addEventListener('fetch',event=>{const req=event.request,u=new URL(req.url);if(req.method!=='GET'||req.headers.has('authorization')||!u.href.startsWith(SCOPE)||u.search)return;const name=u.href===SCOPE?'index.html':u.href.slice(SCOPE.length);if(!Object.hasOwn(ASSETS,name))return;event.respondWith((async()=>{const cache=await caches.open(CACHE);const hit=await cache.match(new URL(name,SCOPE));if(hit)return hit;const response=await fetch(req);if(!response.ok||await digest(response)!==ASSETS[name])return new Response('Atlas release asset unavailable',{status:503});return response;})());});
