"use strict";
const file=document.getElementById("review-file"),status=document.getElementById("status"),result=document.getElementById("result");
let generation=0;
function validate(r){
  const n=r?.native;
  if(r?.schema!=="graft.battlestar-review/v1"||r.authority!=="NONE"||r.decision!=="HOLD"||r.canon_selected!==false||
      n?.schema!=="cannon.branch-work-receipt/v0"||n.disposition!=="HOLD"||n.remote_effects!==0||
      n.owner_operational_permission!==false||n.external_owner_identity_authenticated!==false||
      n.public_service_deployed!==false||n.ghot_operation!=="system.hash"||
      !/^fgp:sha256:[a-f0-9]{64}$/.test(r.fleet_packet||"")||
      !Number.isSafeInteger(r.fleet_sources)||r.fleet_sources<1||
      !Number.isSafeInteger(r.fleet_relations)||r.fleet_relations<0||
      typeof n.crossing_id!=="string"||n.crossing_id.length>180)throw Error("Not a supported HOLD review");
  return [["Fleet packet",r.fleet_packet],["Source records",r.fleet_sources],["Relations",r.fleet_relations],
    ["Claimed operation",n.ghot_operation],["Reported receiver decision","HOLD"],["Reported remote effects",0],
    ["Reported signature verification",n.receipt_signatures_cold_verified===true?"Claimed by imported report; not checked here":"Not established"],
    ["Crossing reference",n.crossing_id],["Authority","None; import grants no permission"]];
}
file.addEventListener("change",async()=>{
  const g=++generation;result.replaceChildren();const selected=file.files?.[0];
  if(!selected){status.textContent="No receipt selected.";return}
  status.textContent="Reading local receipt…";
  try{
    if(selected.size>131072)throw Error("Receipt exceeds 128 KiB");
    const rows=validate(JSON.parse(await selected.text()));
    if(g!==generation)return;
    for(const [name,value] of rows){
      const dt=document.createElement("dt"),dd=document.createElement("dd");dt.textContent=name;dd.textContent=String(value);result.append(dt,dd)
    }
    status.textContent="UNVERIFIED IMPORT — HOLD. Format checked only. No signature, identity, execution or canon verified by Workbench.";
  }catch(e){if(g===generation)status.textContent="Cannot review: "+e.message}
});
