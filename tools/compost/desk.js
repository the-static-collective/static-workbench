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
  const versions=el('div',null,'',article);
  if(s.complete&&!d.flag){
    const navigation=el('div',null,'action',versions);
    button('Archaeology',()=>explore(s.occurrence),navigation,'green');
    if(s.stamp&&s.branch!=='alternate')button('Check this idea',()=>openGarden(s.occurrence),navigation);
  }
  api('lineage',{occ:s.occurrence}).then(info=>{
    if(info.newest){
      const actions=el('div',null,'action',versions);
      el('small',info.kind+' · '+(info.current?'Latest tracked version':'Earlier version'),'eyebrow',actions);
      button('See revisions',()=>{
        $('feedPanel').hidden=false;
        sourceEvents('history',{revision:info.newest});
        $('feedPanel').scrollIntoView({block:'start'});
      },actions);
      for(const relative of info.related)
        button(relative.relation+' · '+relative.title,()=>openCard(relative.id,relative.occurrence),actions);
    }else if(info.reused){
      el('p','Reused in '+info.reused+' additional export records.','dim',versions);
    }
  });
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
    if(s.complete&&!d.flag){
      button('Cross-pollinate ↗',()=>weave('all'),actions,'gold');
    }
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
  if(s.complete&&!d.flag){
    const history=el('div',null,'',article);
    api('returns',{occ:s.occurrence}).then(rows=>{
      if(rows.length)renderReturns(rows,history);
    });
  }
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

const projects={terminal:'Human Terminal',motif:'MOTIF',humkin:'HUMKIN',workbench:'Workbench',library:'Static Library'};
function renderReturns(rows,box){
  el('small','Returned discoveries · unverified','eyebrow',box);
  if(!rows.length)el('p','No discoveries have been returned yet.','dim',box);
  for(const r of rows){
    el('p',projects[r.consumer]+' · '+r.created+' UTC · '+r.refs.length+' sources','dim',box);
    el('p',r.note,'excerpt',box);
    const links=el('div',null,'action',box);
    r.links.forEach((source,i)=>button('Source '+(i+1),async()=>{
      await openCard(source.id,source.occurrence);
      $('reader').scrollIntoView({block:'start'});
    },links));
  }
}
function showAnswer(result,box){
  const count=result.items.length;
  el('h2',projects[result.consumer],'',box);
  el('p',count?'Possible matches from '+(result.scope==='archive'?'the private archive':'saved cards')+'. Check the original messages before reuse.':'No matches in this sample. Try a shorter phrase or another view.','dim',box);
  for(const entry of result.items){
    const group=el('section',null,'pair',box);
    el('h3',entry.heading,'',group);
    if(entry.concepts?.length)el('small',entry.concepts.join(' · '),'eyebrow',group);
    const grid=el('div',null,'citations',group);
    for(const source of entry.sources){
      const part=el('div',null,'citation',grid);
      el('small',[source.role,source.kind,source.branch,source.date].filter(Boolean).join(' · '),'eyebrow',part);
      if(source.title)el('p',source.title,'dim',part);
      el('p',source.excerpt+(source.clipped?'…':''),'excerpt',part);
      button('Read source',async()=>{
        await openCard(source.id,source.occurrence);
        $('reader').scrollIntoView({block:'start'});
      },part);
    }
    for(const k of ['brief','question','check'])if(entry[k])el('p',entry[k],'question',group);
    if(entry.more_replies)el('p','Some replies are omitted.','dim',group);
    const actions=el('div',null,'action',group);
    if(entry.case)button('Copy MOTIF case',async()=>{
      await navigator.clipboard.writeText(JSON.stringify(entry.case,null,2));
      notice('Copied a comparison case without conversation text.');
    },actions);
    const form=el('div',null,'',group);form.hidden=true;
    button('Return a discovery',()=>{form.hidden=!form.hidden},actions,'green');
    const note=el('textarea',null,'',form);
    note.rows=3;note.maxLength=2000;note.placeholder='What did you make, try or learn from these sources?';
    el('p','Private note linked to these excerpts. Excluded from source search and exported packs.','dim',form);
    const saveNote=button('Record locally',async()=>{
      saveNote.disabled=true;
      try{
        const response=await api('record',{schema:'static.discovery/1',consumer:result.consumer,
          refs:entry.sources.map(s=>s.ref),note:note.value});
        note.value='';form.hidden=true;
        el('p',response.created?'Recorded as a derived note.':'This discovery was already recorded.','dim',group);
      }finally{saveNote.disabled=false}
    },form,'green');
  }
  if(count&&result.markdown)button('Copy private reading draft',async()=>{
    await navigator.clipboard.writeText(result.markdown);
    notice('Reading excerpts copied to your clipboard.');
  },box,'gold');
}
let asking=0;
function clearAnswer(){
  asking++;$('answers').replaceChildren();
  const local=$('localAction');local.replaceChildren();local.hidden=true;
}
function localStep(action,req){
  const box=$('localAction');box.hidden=false;
  const card=el('section',null,'pair',box);
  el('h2','What you can use','',card);
  if(action.status==='missing'||action.status==='ready'){
    const source=el('a','Workbench source','',card);
    source.href='https://github.com/the-static-collective/static-workbench/blob/9a077ba1daee5cceb14e95b5673997109661bb88/static_workbench/web/living-lexicon.js';
    source.target='_blank';source.rel='noopener noreferrer';
  }
  if(action.status!=='ready'){
    el('p',action.status==='missing'?'The local checker is missing or does not match. Reopen a complete Compost checkout to try it.':
      action.status==='blocked'?'This browser cannot run the local folder check.':
      'No checked local action for this question.','dim',card);
    return;
  }
  el('h3','Find exact copies of photos','',card);
  el('p','Checks file bytes, not visual similarity. Nothing is changed, deleted or uploaded.','dim',card);
  const label=el('label','Choose a folder','',card);
  const picker=el('input',null,'',label);
  picker.type='file';picker.multiple=true;picker.setAttribute('webkitdirectory','');
  const status=el('p',null,'dim',card);status.setAttribute('role','status');
  const out=el('div',null,'',card);
  const run=button('Find exact copies',async()=>{
    const files=Array.from(picker.files);
    if(!files.length||run.disabled||req!==asking)return;
    run.disabled=true;picker.disabled=true;out.replaceChildren();
    status.textContent='Checking selected photos locally…';
    try{
      const result=await window.CompostActionShelf.scan(action,window.LivingLexicon,files,globalThis.crypto?.subtle);
      if(req!==asking)return;
      status.textContent=result.checked+' photo file(s) checked; '+result.groups.length+' identical group(s).';
      for(const paths of result.groups){
        const list=el('ul',null,'',out);
        for(const path of paths)el('li',path,'',list);
      }
    }catch(e){if(req===asking)status.textContent=e.message}
    finally{picker.disabled=false;run.disabled=!picker.files.length}
  },card,'gold');
  run.disabled=true;
  picker.onchange=()=>{out.replaceChildren();status.textContent='';run.disabled=!picker.files.length};
}
async function ask(){
  clearAnswer();
  const req=asking,box=$('answers'),question=$('question').value;
  const args={consumer:$('consumer').value,question,scope:$('scope').value};
  const probe=document.createElement('input');
  const action=window.CompostActionShelf.offer(question,window.LivingLexicon,
    'webkitdirectory' in probe && !!globalThis.crypto?.subtle);
  el('p','Searching selected sources…','dim',box);
  try{
    let result=await api('ask',args),fallback=false;
    if(asking!==req)return;
    if(!result.items.length&&action.status==='ready'){
      result=await api('ask',{...args,question:'duplicate'});fallback=true;
    }
    if(asking!==req)return;
    box.replaceChildren();
    el('small',fallback?'What we know · related archive search: duplicate':'What we know','eyebrow',box);
    showAnswer(result,box);
  }catch(e){
    if(asking===req)box.textContent=e.message;
  }
  if(asking===req&&question.trim())localStep(action,req);
}
$('askOpen').onclick=()=>{$('askPanel').hidden=false;$('question').focus();$('askPanel').scrollIntoView({block:'start'})};
$('askClose').onclick=()=>{$('askPanel').hidden=true;clearAnswer()};
$('askGo').onclick=ask;
$('question').onkeydown=e=>{if(e.key==='Enter')ask()};
$('question').oninput=clearAnswer;
for(const [target,label,q] of [['auto','Find exact photo copies','I think I’ve got the same photos in here twice.'],
  ['terminal','Previous fixes','resume'],['motif','Compare ideas','checkpoint'],['humkin','Verse + refrain','neglected'],
  ['workbench','Revisit an idea','resume'],['library','Reading draft','']]){
  button(label,()=>{$('consumer').value=target;$('question').value=q;ask()},$('examples'));
}
button('Recent discoveries',async()=>{
  clearAnswer();const req=asking,rows=await api('returns');
  if(req===asking)renderReturns(rows,$('answers'));
},$('examples'));
for(const name of ['consumer','scope'])$(name).onchange=clearAnswer;

let feedRequest=0;
async function sourceEvents(op,params){
  const v=++feedRequest,box=$('events');
  const rows=await api(op,params);
  if(v!==feedRequest)return;
  box.replaceChildren();
  el('small',op==='history'?'Revision history':'Recent changes','eyebrow',box);
  if(!rows.length)el('p','No changes recorded yet.','dim',box);
  for(const row of rows){
    const group=el('section',null,'pair',box);
    el('small','#'+row.id+' · '+row.state+' · '+row.at+' UTC','eyebrow',group);
    el('p',row.item,'',group);
    const links=el('div',null,'action',group);
    if(row.occurrence)button('Read version',async()=>{
      await openCard(row.card,row.occurrence);
      $('reader').scrollIntoView({block:'start'});
    },links,'green');
    if(row.previous&&op!=='history')
      button('Earlier versions',()=>sourceEvents('history',{revision:row.id}),links);
    const details=el('details',null,'',group);
    el('summary','Source record','',details);
    el('pre',JSON.stringify(row,null,2),'',details);
  }
  box.scrollTop=0;
}
$('feedsOpen').onclick=async()=>{
  const panel=$('feedPanel'),buttons=$('feeds');
  panel.hidden=false;panel.scrollIntoView({block:'start'});
  buttons.replaceChildren();
  const feeds=await api('feeds');
  if(!feeds.length)el('p','No tracked sources. In the launcher, choose Add a source to track.','dim',buttons);
  for(const feed of feeds){
    const counts=Object.entries(feed.last.counts||{}).map(([k,n])=>n+' '+k).join(', ');
    const skipped=Object.values(feed.last.skipped||{}).reduce((sum,x)=>sum+x,0);
    button((feed.enabled?'':'Paused · ')+feed.kind+' / '+feed.name+' · '+(counts||'No changes')+
      (skipped?' · '+skipped+' skipped':''),()=>sourceEvents('changes',{fid:feed.id}),buttons);
  }
  await sourceEvents('changes',{});
};
$('feedsClose').onclick=()=>{$('feedPanel').hidden=true};

let pastRequest=0;
$('closePast').onclick=()=>{pastRequest++;$('past').hidden=true};
async function explore(occ,mode='all'){
  const request=++pastRequest,panel=$('past'),rows=$('pastRows'),opts=$('pastOptions');
  panel.hidden=false;
  opts.replaceChildren();
  rows.replaceChildren();
  $('pastTitle').textContent='Follow an idea';
  el('p','Looking for connections in this archive…','dim',rows);
  panel.scrollIntoView({block:'start'});
  let data;
  try{
    data=await api('archaeology',{occ,mode});
  }catch(err){
    if(request===pastRequest)rows.textContent=err.message;
    return;
  }
  if(request!==pastRequest)return;
  const entries=data.entries;
  const byStep=new Map(entries.map(e=>[e.step,e]));
  const seed=byStep.get(1);
  $('pastTitle').textContent=seed.title;
  for(const [value,label] of [['all','Include possible links'],['recorded','Recorded only']]){
    const b=button(label,()=>explore(occ,value),opts,value===mode?'green':'');
    b.setAttribute('aria-pressed',String(value===mode));
  }
  el('span',entries.length+' entries · '+new Set(entries.map(e=>e.medium)).size+' formats · bounded search','dim',opts);
  rows.replaceChildren();
  el('p',entries.length===1?'No other connections found in this view.':
     'Dates run from earliest to latest in UTC. Numbers point back to the chosen source at #1. A match alone cannot establish influence.','dim',rows);
  const nodes=new Map();
  let undated=false;
  for(const e of entries){
    if(!e.date&&!undated){
      el('h3','Undated sources','section',rows);
      undated=true;
    }
    const group=el('section',null,'moment'+(e.step===1?' seed':e.possible?' possible':''),rows);
    nodes.set(e.step,group);
    group.tabIndex=-1;
    const line=el('div',null,'when',group);
    el('b',e.date||'Undated','',line);
    el('small',e.date_basis||'No source time','dim',line);
    const box=el('div',null,'',group);
    el('small',['#'+e.step,e.medium,e.language,e.role,e.branch].filter(Boolean).join(' · '),'eyebrow',box);
    el('h3',e.title,'',box);
    if(!e.via)el('strong','Your starting point','',box);
    else{
      const via=e.via,other=byStep.get(via.step);
      const basis=via.evidence==='match'?'Possible link':e.possible?'Recorded link on a possible path':'Recorded link';
      el('b',basis+' · '+via.relation,'',box);
      if(via.clues.length)el('p',via.clues.map(x=>'“'+x+'”').join(' · '),'clue',box);
      button('Via #'+via.step+' · '+other.medium,()=>{
        const target=nodes.get(via.step);
        target.focus({preventScroll:true});
        target.scrollIntoView({block:'center'});
      },box,'jump');
      if(via.only_via.length||via.only_here.length){
        const delta=el('details',null,'',box);
        el('summary','Compare wording','',delta);
        for(const [step,words] of [[via.step,via.only_via],[e.step,via.only_here]]){
          if(words.length)el('p','Only in #'+step+' · '+words.join(', '),'',delta);
        }
        el('p','Selected words from the first 10,000 characters of each source.','dim',delta);
      }
    }
    el('p',e.excerpt+(e.clipped?'…':''),'excerpt',box);
    const actions=el('div',null,'action',box);
    button('Read source',async()=>{
      await openCard(e.id,e.occurrence);
      $('reader').scrollIntoView({block:'start'});
    },actions,'green');
    if(e.step!==1)button('Start here',()=>explore(e.occurrence,mode),actions);
  }
  rows.scrollTop=0;
}

let germRequest=0,germSeed=null;
function openGarden(occ=null){
  germSeed=occ;
  $('garden').hidden=false;
  $('germQuery').value=$('germNeeds').value=$('germSince').value='';
  $('germQuery').disabled=occ!==null;
  $('germQuery').placeholder=occ===null?'Project or words':'Selected card';
  $('garden').scrollIntoView({block:'start'});
  return grow();
}
$('germOpen').onclick=$('germAll').onclick=()=>openGarden();
$('germClose').onclick=()=>{germRequest++;$('garden').hidden=true};
$('germGo').onclick=grow;
for(const id of ['germQuery','germNeeds','germSince'])$(id).onkeydown=e=>{if(e.key==='Enter')grow()};
async function grow(){
  const request=++germRequest,box=$('germResults');
  box.replaceChildren();
  el('p','Checking dated sources…','dim',box);
  const needs=$('germNeeds').value.split(',').map(x=>x.trim()).filter(Boolean);
  let result;
  try{
    result=await api('germinate',{occ:germSeed,query:$('germQuery').value,
      needs:needs.length?needs:null,since:$('germSince').value});
  }catch(err){
    if(request===germRequest)box.textContent=err.message;
    return;
  }
  if(request!==germRequest)return;
  box.replaceChildren();
  box.scrollTop=0;
  el('p',result.examined+' ideas checked · '+result.skipped+' skipped · bounded search','dim',box);
  if(!result.items.length)el('p','No new leads in this sample. Try another project, an earlier date or a specific card.','section',box);
  for(const item of result.items)renderIdea(item,box,{needs:needs.length?needs:null,since:$('germSince').value});
}
function sourceButton(label,src,parent){
  button(label,async()=>{
    await openCard(src.id,src.occurrence);
    $('reader').scrollIntoView({block:'start'});
  },parent);
}
function renderIdea(item,box,settings){
  const group=el('section',null,'pair',box);
  el('small',item.idea.date+' · '+item.idea.basis+' · '+item.idea.role,'eyebrow',group);
  el('h3',item.idea.title,'',group);
  el('p',item.idea.excerpt,'excerpt',group);
  const nav=el('div',null,'action',group);
  sourceButton('Original idea',item.idea,nav);
  button('Edit needs',()=>{
    germSeed=item.idea.occurrence;
    $('germQuery').value='';$('germQuery').disabled=true;$('germQuery').placeholder='Selected card';
    $('germNeeds').value=item.requirements.map(r=>r.need).join(', ');
    $('germNeeds').focus();
    $('garden').scrollIntoView({block:'start'});
  },nav);
  const seedBox=el('div',null,'seedBox',group);
  if(item.total){
    button('Seed Factory',()=>previewSeed({occ:item.idea.occurrence,...settings},seedBox),nav,'green');
    el('b',item.before+' of '+item.total+' had leads by '+item.baseline+'  →  '+item.covered+' now','growth',group);
    if(item.latest_gain)el('p','Most recent gain · '+item.latest_gain,'dim',group);
    el('p',item.gained+' newly matched · '+item.distinct_cards+' distinct supporting cards · compatibility untested','dim',group);
  }
  if(item.more_needs)el('p','Showing the first eight needs. Edit the list to focus on others.','dim',group);
  const grid=el('div',null,'gardenGrid',group);
  const states={new:'New lead',earlier:'Earlier lead',review:'Check failure',undated:'Undated',missing:'No match'};
  for(const row of item.requirements){
    const tile=el('section',null,'need '+row.status,grid);
    el('small',states[row.status],'eyebrow',tile);
    el('h4',row.need,'',tile);
    if(row.clues.length)el('p','From “'+row.clues.join('”, “')+'”','dim',tile);
    const lead=row.lead;
    if(lead){
      el('p',lead.source.title,'question',tile);
      el('p',[lead.date||'No usable date',lead.basis,lead.source.kind].join(' · '),'dim',tile);
      el('p','Matched “'+lead.terms.join('”, “')+'”','dim',tile);
      el('p',lead.source.excerpt,'excerpt',tile);
      const actions=el('div',null,'action',tile);
      sourceButton('Read source',lead.source,actions);
      if(lead.reply)sourceButton('Reply · '+lead.signal,lead.reply,actions);
    }
    const trial=el('details',null,'',tile);
    el('summary','Small test','',trial);
    el('p',row.trial,'',trial);
  }
  el('p','Try first','eyebrow section',group);
  el('p',item.next_test,'',group);
  const form=el('details',null,'section',group);
  el('summary','Record a private test result','',form);
  el('p','Link a note to the idea and any leads you tried. The note stays separate from the evidence.','dim',form);
  const choices=[];
  for(const row of item.requirements){
    if(!row.lead)continue;
    const pick=el('label',null,'trialPick',form);
    const check=el('input',null,'',pick);check.type='checkbox';
    el('span',row.need+' · '+row.lead.source.title,'',pick);
    choices.push([check,row.lead.source.ref]);
  }
  const note=el('textarea',null,'',form);
  note.maxLength=2000;note.rows=3;note.placeholder='What did you try, and what happened?';
  const status=el('p','','dim',form);
  const saveResult=button('Record result',async()=>{
    const refs=new Map([item.idea.ref,...choices.filter(([box])=>box.checked).map(([,ref])=>ref)]
      .map(ref=>[ref.locator,ref]));
    if(refs.size>8){status.textContent='Select up to seven distinct leads per note.';return}
    saveResult.disabled=true;
    try{
      const result=await api('record',{schema:'static.discovery/1',consumer:'workbench',
        refs:Array.from(refs.values()),note:note.value});
      note.value='';status.textContent=result.created?'Recorded. See Recent discoveries in Ask Compost.':'Already recorded.';
    }catch(err){status.textContent=err.message}
    finally{saveResult.disabled=false}
  },form,'green');
}

async function previewSeed(options,box){
  const panel=document.createElement('div');
  box.replaceChildren();
  box.append(panel);
  el('p','Checking the current source selection…','dim',panel);
  box.scrollIntoView({block:'nearest'});
  let plan;
  try{plan=await api('seed_preview',options)}
  catch(error){panel.textContent=error.message;return}
  panel.replaceChildren();
  const line=el('div',null,'row',panel);
  el('small','Seed Factory / 008','eyebrow',line);
  button('Close',()=>box.replaceChildren(),line);
  el('h3',plan.adapter==='jukebox'?'Pocket jukebox experiment':'New experiment','',panel);
  const code=plan.sources.filter(x=>x.kind==='code');
  el('p',plan.sources.length+' full cards · '+code.length+' code excerpts · '+plan.tests+
     ' acceptance checks · '+fmt(plan.bytes)+' bytes','',panel);
  el('p',plan.native?'MOTIF suggests checking '+(plan.probe||'the plan')+' first.':'MOTIF case included for local planning.','dim',panel);
  el('p',plan.adapter==='jukebox'?'A reviewed sample adapter is included.':
    'The adapter starts empty. Tests stay pending until you connect an implementation and supply any missing examples.','dim',panel);
  const details=el('details',null,'',panel);
  el('summary','Files, import hints and open questions','',details);
  for(const row of plan.sources){
    el('p',row.path+' · '+row.role+' · '+fmt(row.bytes)+' bytes','',details);
    if(row.dependencies)el('p',row.dependencies.status+' · '+(row.dependencies.imports.join(', ')||'No imports detected'),'dim',details);
  }
  for(const question of plan.questions)el('p',question,'section',details);
  el('p','This writes full source text and a Human Terminal receipt to a new private folder. Review the files before sharing. No recovered code runs during creation.','section',panel);
  const actions=el('div',null,'action',panel);
  const status=el('div',null,'',panel);
  const create=button('Create local project',async()=>{
    create.disabled=true;
    try{
      const created=await api('seed_create',{...options,expected:plan.id});
      el('b','Project created','',status);
      el('pre',created.directory,'',status);
      el('p','Open the project folder and read README.md. Check its baseline from that folder with the command below.','dim',status);
      el('pre','python -I -B lab.py verify','',status);
      status.scrollIntoView({block:'nearest'});
    }catch(error){status.textContent=error.message+' Preview the selection again.'}
  },actions,'green');
}
