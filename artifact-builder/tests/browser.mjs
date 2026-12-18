import assert from 'node:assert/strict';
import {chromium} from 'playwright-core';
import {build} from 'esbuild';
import {readFile,mkdtemp,rm} from 'node:fs/promises';
import {existsSync} from 'node:fs';
import {tmpdir} from 'node:os';
import {join,resolve} from 'node:path';
import {createServer} from 'node:http';
const dir=process.env.BUILDER_OUTPUT;assert.ok(dir);
const tmp=await mkdtemp(join(tmpdir(),'builder-browser-'));
await build({entryPoints:['tests/browser-probe.mjs'],bundle:true,format:'esm',platform:'browser',outfile:join(tmp,'probe.js')});
const mime={html:'text/html',js:'text/javascript',css:'text/css',json:'application/json',webmanifest:'application/manifest+json',png:'image/png'};
const server=createServer(async(req,res)=>{try{
 const path=new URL(req.url,'http://localhost').pathname;
 if(path==='/probe/'){res.setHeader('content-type','text/html');res.end('<!doctype html><script type="module" src="/probe/probe.js"></script>');return;}
 if(path==='/probe/probe.js'){res.setHeader('content-type','text/javascript');res.end(await readFile(join(tmp,'probe.js')));return;}
 const mount=path.startsWith('/artifact-builder/')?'/artifact-builder/':'/builder/';
 const name=path===mount?'index.html':path.slice(mount.length);
 if(!path.startsWith(mount)||!/^(?:META-INF\/)?[a-zA-Z0-9][a-zA-Z0-9.-]*$/.test(name)){res.writeHead(404).end();return;}
 res.setHeader('content-type',mime[name.split('.').at(-1)]||'application/octet-stream');res.end(await readFile(join(dir,name)));
 }catch{res.writeHead(404).end();}});
let browser;
try{
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 const executable=['/usr/bin/google-chrome','/usr/bin/chromium','/usr/bin/chromium-browser'].find(existsSync);assert.ok(executable,'CI requires Chromium');
 browser=await chromium.launch({executablePath:executable,headless:true,args:['--no-sandbox']});
 const context=await browser.newContext({viewport:{width:390,height:844},serviceWorkers:'allow'}),page=await context.newPage();
 const origin='http://127.0.0.1:'+server.address().port;const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.goto(origin+'/probe/');await page.waitForFunction(()=>typeof globalThis.probe==='function');assert.equal(await page.evaluate(()=>globalThis.probe()),'passed');
 await page.goto(origin+'/builder/');await page.getByRole('button',{name:'Stage embedded Atlas example'}).click();await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('Source staged'));
 await page.getByRole('button',{name:'Save staged source locally'}).click();await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('transaction committed'));
 await page.waitForFunction(()=>navigator.serviceWorker.controller?.scriptURL.endsWith('/builder/sw.js'));await context.setOffline(true);
 await page.reload();await page.getByRole('button',{name:'Restore saved source'}).click();await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('recovered'));
 await page.getByRole('button',{name:'Build and retain job locally'}).click();await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('Derived archive ready'));
 const digest=await page.locator('#output').innerText();await page.reload();
 await page.getByRole('button',{name:'List retained jobs'}).click();await page.waitForFunction(()=>document.querySelector('#saved-jobs').options.length===2);
 await page.locator('#saved-jobs').selectOption({index:1});await page.getByRole('button',{name:'Resume or retrieve job'}).click();await page.waitForFunction(()=>document.querySelector('#status').textContent.includes('Derived archive ready'));
 assert.equal(await page.locator('#output').innerText(),digest);
 assert.equal(await page.locator('#downloads a').count(),4);assert.ok(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));assert.deepEqual(errors,[]);
 await context.setOffline(false);
 const hostedContext=await browser.newContext({acceptDownloads:true});
 await hostedContext.addInitScript(()=>{IDBFactory.prototype.open=function(){throw Error('Dash shared mount attempted retained storage');};});
 const hosted=await hostedContext.newPage();await hosted.goto(origin+'/artifact-builder/');
 assert.equal(await hosted.locator('#source-retention').isVisible(),false);assert.equal(await hosted.locator('#job-retention').isVisible(),false);
 await hosted.locator('#manuscript').setInputFiles({name:'piece.mdoc',mimeType:'text/markdown',buffer:Buffer.from('# A selected manuscript\n')});
 await hosted.locator('#manuscript-load').click();await hosted.waitForFunction(()=>document.querySelector('#status').textContent.includes('Source staged'));
 assert.ok(JSON.parse(await hosted.locator('#substrate-capabilities').textContent()).substrates.filter(s=>s.id.startsWith('indexeddb')).every(s=>s.configured===false));
 const downloaded=hosted.waitForEvent('download');await hosted.locator('#export-capsule').click();assert.equal((await downloaded).suggestedFilename(),'source-capsule.zip');
 await hostedContext.close();
 console.log('Browser persistence, inbox transactions, rollback, corruption refusal and offline build passed');
}finally{await browser?.close();await new Promise(resolve=>server.close(resolve));await rm(tmp,{recursive:true,force:true});}
