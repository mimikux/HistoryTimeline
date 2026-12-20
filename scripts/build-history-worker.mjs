#!/usr/bin/env node
// Rebuild the exact advanced-mode Pages Worker from the archived HTML.
import fs from 'node:fs';
import path from 'node:path';

const root=process.cwd();
const html=fs.readFileSync(path.join(root,'index.html'),'utf8');
const match=html.match(/<script>([\s\S]*?)<\/script>/);
const version=html.match(/<meta name="history-build" content="([^"]+)">/)?.[1];
if(!match||!version||!/^v9\.2-cloud-[0-9]+(?:\.[0-9]+)*$/.test(version))throw Error('Missing inline script or build marker');
const client=match[1];
const worker=`const HISTORY_DOCUMENT=${JSON.stringify(html)};\nfunction __compile_client_script_without_execution__(){\n${client}\n}\nexport default {async fetch(request){const headers=new Headers({'content-type':'text/html; charset=utf-8','cache-control':'no-store, max-age=0','x-content-type-options':'nosniff','x-history-build':'${version}'});if(request.method!=='GET'&&request.method!=='HEAD')return new Response('Method Not Allowed',{status:405,headers:{'Allow':'GET, HEAD'}});return new Response(request.method==='HEAD'?null:HISTORY_DOCUMENT,{status:200,headers});}};`;
const canonical=fs.readFileSync(path.join(root,'deployment/_worker.js'),'utf8');
if(worker!==canonical)throw Error('deployment/_worker.js is not in sync with index.html; do not deploy until rebuilt and reviewed.');
if(process.argv.includes('--stage')){
 const dir=path.join(root,'dist');
 fs.mkdirSync(dir,{recursive:true});
 fs.writeFileSync(path.join(dir,'index.html'),html);
 fs.writeFileSync(path.join(dir,'_worker.js'),canonical);
 console.log('Staged advanced-mode Pages Worker + matching HTML to dist/');
}else{
 console.log('Exact HTML/Worker pairing validated: '+version);
}
