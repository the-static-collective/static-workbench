'use strict';
const $=id=>document.getElementById(id), key=location.hash.slice(1), page=25;
let label='',offset=0,active=0,revision=0,opening=0,typing;
function el(tag,text,cls,parent){
  let n=document.createElement(tag);
  if(text!=null)n.textContent=text;
  if(cls)n.className=cls;
  if(parent)parent.append(n);
  return n;
}
function button(text,action,parent,cls){
  const b=el('button',text,cls,parent);b.onclick=action;return b;
}
function notice(text){
  $('notice').textContent=text;$('notice').hidden=!text;
  if(text)$('notice').scrollIntoView({block:'nearest'});
}
async function api(op,params={}){
  let res=await fetch('/api',{method:'POST',headers:{'X-Key':key,'Content-Type':'application/json'},body:JSON.stringify({op,...params})});
  let value=await res.json();
  if(!res.ok)throw Error(value.error||'Reopen the private link from the launcher.');
  return value;
}
window.onunhandledrejection=e=>notice(e.reason.message);
const fmt=x=>x.toLocaleString();
async function metrics(){
  let s=await api('stats');
  $('metrics').textContent=fmt(s.threads)+' threads  /  '+fmt(s.cards)+' cards';
  $('basket').textContent='Saved · '+fmt(s.saved);
  $('pack').disabled=!s.saved;
  if(s.unfinished)notice('An import is incomplete. Run the importer on the same source to resume. Counts include partial records.');
  $('tags').replaceChildren();
  for(let [tag,n] of [['',s.cards],...Object.entries(s.tags)]){
    const b=button((tag||'All')+'  '+fmt(n),()=>{ label=tag;reset(); for(const x of $('tags').children)x.className=''; b.className='chosen'; },$('tags'),tag===label?'chosen':'');
  }
}
function item(r,parent){
  const b=button('',()=>openCard(r.id,r.occurrence),parent,'item'+(active===r.occurrence?' active':''));
  b.dataset.card=r.occurrence;
  if(['history','feedback','loose'].includes($('order').value)){
    const dt=typeof r.stamp==='number'?new Date(r.stamp*1000).toLocaleDateString():'Undated';
    el('div',dt+' · '+r.branch+' · occurrence '+r.occurrence,'dim',b);
  }
  el('small',(r.saved?'★  ':'')+(r.lang||r.tags.join(' · '))+'   /   '+r.role,'eyebrow',b);
  el('b',r.title,'',b);el('p',r.preview,'',b);
}
async function refresh(){
  const v=++revision;
  const order=$('order').value;
  const dig=['history','feedback','loose'].includes(order);
  const params={q:$('q').value,tag:label,role:$('role').value,branch:$('branch').value,limit:page+1,offset};
  const rows=dig?await api('dig',{...params,mode:order}):await api('search',{...params,order});
  if(v!==revision)return;
  $('heading').textContent=$('order').selectedOptions[0].textContent+'   /   '+(rows.length?fmt(offset+1)+'–'+fmt(offset+Math.min(rows.length,page)):'0');
  $('prev').disabled=!offset;$('next').disabled=rows.length<=page;
  $('results').replaceChildren();
  if(!rows.length)el('p','No matches. Try fewer words or clear a filter.','dim',$('results'));
  for(const row of rows.slice(0,page))item(row,$('results'));
}
function reset(){offset=0;$('list').scrollTop=0;refresh()}
function context(name,rows,parent){
  if(!rows.length)return;
  const details=el('details',null,'',parent);
  el('summary',name+' ('+rows.length+')',null,details);
  rows.forEach(r=>{el('small',r.role,'eyebrow',details);el('p',r.body,'excerpt',details);button('Open this message',()=>openCard(r.id,r.occurrence),details)});
}
async function openCard(i,occ){
  const v=++opening;
  const d=await api('detail',{i,occ});
  if(v!==opening)return;
  active=d.source.occurrence;
  document.querySelectorAll('#results button').forEach(b=>b.classList.toggle('active',Number(b.dataset.card)===active));
  const article=$('reader'),s=d.source;
  article.replaceChildren();article.scrollTop=0;
  button('↑ Back to list',()=>$('list').scrollIntoView(),article,'back');
  let dt=typeof s.stamp==='number'?new Date(s.stamp*1000).toLocaleDateString():'';
  el('small',[d.lang||d.tags.join(' · '),s.role,dt,s.branch].filter(Boolean).join('   /   '),'eyebrow',article);
  el('h2',s.title,'',article);
  el('p','Card '+i+'   ·   '+fmt(d.count)+' occurrence'+(d.count===1?'':'s')+'   ·   Unverified excerpt','dim',article);
  if(d.flag)el('p','Possible secret detected. This card cannot be packed.','warning',article);
  if(!s.complete)el('p','Partial import. Resume before packing.','warning',article);
  el('div',d.body,'body'+(d.kind==='code'?' code':''),article);
  let note=el('textarea',null,'',article);
  note.value=d.note;note.placeholder='What could this become? Optional note included in the pack.';note.maxLength=4000;note.rows=2;
  const actions=el('div',null,'action',article);
  async function change(selected){
    await api('save',{i,occ:s.occurrence,note:note.value,selected});
    d.saved=selected;d.pick=selected?s.occurrence:null;
    controls();if(s.complete)button('Trace this reply',showTrail,actions);await metrics();await refresh();
  }
  function controls(){
    actions.replaceChildren();
    button(d.saved?(d.pick===s.occurrence?'Update saved card':'Save this origin instead'):'★ Save card',()=>change(true),actions,'green');
    if(d.saved)button('Remove',()=>change(false),actions);
    let copy=button('Copy text',async()=>{await navigator.clipboard.writeText(d.body);copy.textContent='Copied'},actions);
    if(s.complete&&!d.flag)button('Cross-pollinate ↗',()=>weave('all'),actions,'gold');
    button('Shared words',async()=>{
      const request=++run;
      const result=await api('related',{i,occ:s.occurrence});
      if(request!==run)return;
      side.replaceChildren();
      el('p',result.rows.length?'Other threads matching one or more words from this card. Search terms include '+result.terms.join(', ')+'.':'No shared terms found in other threads.','dim section',side);
      for(const r of result.rows)item(r,side);
      side.scrollIntoView({block:'nearest'});
    },actions);
  }
  controls();
  const trailBox=el('div',null,'',article);
  async function showTrail(){
    const trace=await api('trail',{occ:s.occurrence});
    trailBox.replaceChildren();
    el('h3','Path to this reply','section',trailBox);
    el('p','One branch · '+trace.boundary+' · Suggested labels only. Review each message.','dim',trailBox);
    for(const step of trace.steps){
      const group=el('div',null,'section',trailBox);
      el('small',[step.stage,step.signal,step.role].filter(Boolean).join(' / '),'eyebrow',group);
      el('p',step.preview,'excerpt',group);
      const links=el('div',null,'action',group);
      if(step.occurrence!==s.occurrence)button('Read message',()=>openCard(step.id,step.occurrence),links);
      for(const snippet of step.code)button('Code · '+(snippet.lang||'text'),()=>openCard(snippet.id,snippet.occurrence),links);
    }
    if(trace.steps.at(-1)?.reply_to){
      button('Copy MOTIF case',async()=>{
        const data=await api('motif',{occ:s.occurrence});
        const body=JSON.stringify(data,null,2);
        try{
          await navigator.clipboard.writeText(body);
          notice('MOTIF case copied. It contains fingerprints and a tentative outcome. No conversation text.');
        }catch{
          el('pre',body,'',trailBox);
        }
      },trailBox,'green');
    }
  }
  if(s.complete){
    button('Trace this reply',showTrail,actions);
    if($('order').value==='feedback')showTrail();
  }
  const side=el('div',null,'',article);
  let run=0;
  async function weave(scope){
    const request=++run;
    side.replaceChildren();
    el('p','Looking across completed imports…','dim',side);
    const data=await api('weave',{occ:s.occurrence,scope});
    if(request!==run)return;
    side.replaceChildren();
    const filter=el('div',null,'action',side);
    for(const [k,title] of [['all','All threads'],['projects','Other named projects'],['current','Current paths']])
      button(title,()=>weave(k),filter,k===scope?'green':'');
    const msg=data.links.length?'Possible connections, one per thread. The labels and reported outcomes need review.':'No matching pairs in this sample. Try All threads or Shared words.';
    el('p',msg,'dim',side);
    for(const link of data.links){
      const group=el('section',null,'pair',side),t=link.target;
      el('small',link.labels.join(' · '),'eyebrow',group);
      el('h3',t.title,'',group);
      el('div',[t.date||'Undated',t.role,t.branch,link.cross_project?data.seed.project+' → '+t.project:''].filter(Boolean).join(' · '),'dim',group);
      el('p',t.preview,'excerpt',group);
      for(const c of link.concepts)el('p',c.concept+'  ·  '+c.left.join(', ')+' → '+c.right.join(', '),'dim',group);
      if(link.terms.length)el('p','Shared words · '+link.terms.join(', '),'dim',group);
      el('p',link.question,'question',group);
      const buttons=el('div',null,'action',group);
      button('Open source',()=>openCard(t.id,t.occurrence),buttons,'green');
      for(const r of link.replies)
        button('Reply · '+r.signal+' · '+r.branch,()=>openCard(r.id,r.occurrence),buttons);
      if(link.partial)el('p','Some replies omitted.','dim',group);
      button('Copy MOTIF pair',async()=>{
        const data=await api('pair',{occ:s.occurrence,other:t.occurrence});
        const body=JSON.stringify(data,null,2);
        try{
          await navigator.clipboard.writeText(body);
          notice('Pair copied with fingerprints and proposed questions. No archive prose included.');
        }catch{
          el('pre',body,'',group);
        }
      },buttons);
    }
    side.scrollIntoView({block:'start'});
  }
  el('hr',null,'',article);
  el('small','Thread & origin','',article);
  if(d.count>1){
    let sel=el('select',null,'section',article);
    for(let h of d.origins){
      let o=el('option',h.title+' / '+h.role+' / '+h.branch+' / '+h.occurrence,'',sel);
      o.value=h.occurrence;o.selected=h.occurrence===s.occurrence;
    }
    sel.onchange=()=>openCard(i,Number(sel.value));
    if(d.count>50)el('p','Showing the first 50 occurrences and the current selection.','dim',article);
  }
  context('Earlier on this branch · excerpts',d.before,article);
  context('Direct replies · separate paths',d.after,article);
  const origin=el('details',null,'',article);
  el('summary','Source location and fingerprints','',origin);
  el('pre',JSON.stringify(s,null,2),'',origin);
  if(innerWidth<=850)article.scrollIntoView();
}
$('prev').onclick=()=>{offset=Math.max(0,offset-page);refresh();$('list').scrollTop=0};
$('next').onclick=()=>{offset+=page;refresh();$('list').scrollTop=0};
$('q').oninput=()=>{clearTimeout(typing);typing=setTimeout(reset,230)};
for(const k of ['role','branch','order'])$(k).onchange=reset;
$('basket').onclick=()=>{
  $('order').value=$('order').value==='saved'?'rotate':'saved';
  $('role').value=$('branch').value=$('q').value=label='';metrics();reset();
};
$('pack').onclick=async()=>{
  if(!confirm('Write ALL saved cards and their notes to a private local folder? Filters do not limit the pack. Check for personal information before sharing.'))return;
  const out=await api('export');
  notice(out.cards+' saved to '+out.directory+'\nNo uploads. Click here to dismiss.');
};
$('notice').onclick=()=>notice('');
metrics();refresh();
