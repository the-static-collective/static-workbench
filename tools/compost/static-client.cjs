'use strict';
// Local Node adapter. Only the named harvest is passed to Compost. No shell or server.
const {execFile}=require('node:child_process');
const {promisify}=require('node:util');
const path=require('node:path');
const run=promisify(execFile);
const consumers=['terminal','humkin','workbench','motif','library','auto'];
async function ask(pack,consumer,question='',limit=4){
  if(!consumers.includes(consumer)||typeof question!=='string'||question.length>500||
      !Number.isInteger(limit)||limit<1||limit>8||typeof pack!=='string'||!pack.trim()){
    throw Error('Supply a local pack, consumer, question and result limit (1–8).');
  }
  const win=process.platform==='win32';
  const args=[...(win?['-3']:[]),path.join(__dirname,'compost.py'),'ask','--pack',
              path.resolve(pack),'--limit',String(limit),'--',consumer,question];
  const {stdout}=await run(win?'py':'python3',args,{maxBuffer:2097152,windowsHide:true});
  return JSON.parse(stdout);
}
function askTerminal(pack,receipt){
  if(receipt?.schema!=='static.human-terminal-receipt/v1'||receipt.status!=='complete'||
     typeof receipt.request!=='string')throw Error('Expected a completed Human Terminal receipt.');
  // Never pass a file manifest or perform the historical request.
  return ask(pack,'terminal',receipt.request);
}
function discovery(response,index,note){
  const item=response?.items?.[index];
  if(response?.schema!=='static.circulation/1'||!item||typeof note!=='string'||!note.trim()||note.length>2000)
    throw Error('Choose one result and enter a short note.');
  return {schema:'static.discovery/1',consumer:response.consumer,refs:item.sources.map(s=>s.ref),note};
}
async function archaeology(pack,card,mode='all'){
  if(typeof pack!=='string'||!pack.trim()||typeof card!=='string'||!/^([a-f0-9]{64})$/.test(card)||
     !['all','recorded'].includes(mode))throw Error('Choose a pack, card hash and trail mode.');
  const win=process.platform==='win32';
  const args=[...(win?['-3']:[]),path.join(__dirname,'compost.py'),'archaeology',card,
              '--pack',path.resolve(pack),'--mode',mode];
  const {stdout}=await run(win?'py':'python3',args,{maxBuffer:2097152,windowsHide:true});
  return JSON.parse(stdout);
}
async function germinate(pack,query='',since=''){
  if(typeof pack!=='string'||!pack.trim()||typeof query!=='string'||query.length>240||
      typeof since!=='string'||(since&&!/^\d{4}-\d{2}-\d{2}$/.test(since)))throw Error('Choose a pack, optional query and date.');
  const win=process.platform==='win32';
  const args=[...(win?['-3']:[]),path.join(__dirname,'compost.py'),'germinate',
              '--pack',path.resolve(pack),'--query='+query,'--since='+since];
  const {stdout}=await run(win?'py':'python3',args,{maxBuffer:4194304,windowsHide:true});
  return JSON.parse(stdout);
}
module.exports={ask,askTerminal,discovery,archaeology,germinate};
