(function(){
  'use strict';
  const exactPlan = p => p.status==='planned' && p.scope==='photos' &&
    p.goals.length===1 && p.goals[0]==='duplicates' &&
    p.steps.join(',')==='inventory,hash,duplicates';

  function offer(question,owner,ready){
    if(!String(question).trim())return {status:'no-action'};
    if(!owner)return {status:'missing'};
    const plan=owner.infer(question);
    if(!exactPlan(plan))return {status:'no-action'};
    if(owner.firstResponse(plan,{digestAvailable:ready}).next!=='primary')return {status:'blocked'};
    return {status:'ready',plan};
  }

  async function scan(action,owner,files,subtle){
    if(action.status!=='ready'||!exactPlan(action.plan)||!subtle)
      throw Error('No supported local photo check is ready.');
    const result=await owner.execute(action.plan,files,[],'photos',async file=>
      Array.from(new Uint8Array(await subtle.digest('SHA-256',await file.arrayBuffer())),
                 x=>x.toString(16).padStart(2,'0')).join(''));
    return {checked:result.inventory.length,groups:result.duplicates};
  }

  const api={offer,scan};
  if(typeof module!=='undefined'&&module.exports)module.exports=api;
  if(typeof window!=='undefined')window.CompostActionShelf=api;
})();
