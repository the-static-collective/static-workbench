/* Separate tentative model output from manually approved cartridge labels. */
(function (root) {
  'use strict';
  async function local(operation, body) {
    const response = await fetch('/api/human-terminal/book-study/' + operation,{
      method:'POST', mode:'same-origin', cache:'no-store',
      headers:{'Content-Type':'application/json','X-Workbench-Study':'book/v1'},
      signal:AbortSignal.timeout(25000), body:JSON.stringify(body),
    });
    const data=await response.json();
    if (!response.ok) throw Error(typeof data.detail==='string' ? data.detail : 'Book Study request failed.');
    return data;
  }
  function mount(host,state) {
    const $ = sel => host.querySelector(sel);
    const status=$('#study-cartridge-status'), model=$('#study-model-result'), compare=$('#study-compare');
    const ref=$('#study-claim-ref'), quote=$('#study-claim-quote'), list=$('#study-claims');
    const term=$('#study-claim'), kind=$('#study-claim-kind'), sign=$('#study-claim-sign');
    const download=$('#study-export-cartridge'), form=$('#study-claim-form');
    let claims=[], request=0;
    const display = ({section,passage}) => state().book.sections[section].label + ' · passage ' + (passage+1);
    function showQuote() {
      const hit=ref.value===''?null:state().hits[Number(ref.value)];
      quote.textContent=hit?.text || '';
    }
    function drawClaims() {
      list.replaceChildren();
      claims.forEach((c,index)=>{
        const li=document.createElement('li');
        li.textContent=c.kind + ': ' + c.term + ' · ' + (c.sign==='YES'?'supports':'opposes') + ' · ' + display(c.excerpt) + ' ';
        const button=document.createElement('button');
        button.type='button'; button.className='quiet-button';button.textContent='Remove';
        button.onclick=()=>{claims.splice(index,1);drawClaims();};
        li.append(button);list.append(li);
      });
      download.disabled=claims.length===0;
    }
    function reset() {
      request++;claims=[];term.value='';status.textContent='';model.textContent='';
      host.hidden=true;drawClaims();
    }
    function refresh() {
      const {hits,book}=state();
      request++;status.textContent='';model.textContent='';form.hidden=!hits.length;
      host.hidden=!hits.length&&!claims.length;
      compare.hidden=book?.study_kind === 'source';
      compare.disabled=compare.hidden || new Set(hits.map(h=>h.section)).size<2;
      ref.replaceChildren();
      hits.forEach((hit,index)=>{
        const opt=document.createElement('option');
        opt.value=String(index);
        opt.textContent=display(hit);
        ref.append(opt);
      });
      showQuote();drawClaims();
    }
    ref.addEventListener('change',showQuote);
    compare.addEventListener('click',async()=>{
      const {question,hits,book}=state();
      if (!book || compare.disabled) return;
      const now=++request;
      compare.disabled=true;
      model.textContent='Checking a tentative reading with the local model…';
      try {
        const result=await local('compare',{question,excerpts:hits.map(({section,passage,text})=>({section,passage,text}))});
        if (request!==now || !host.isConnected) return;
        model.replaceChildren();
        if (result.status==='insufficient') { model.textContent='The local model did not find enough evidence.'; return; }
        const p=document.createElement('p');
        p.textContent='Tentative reading, not verified: ' + result.answer;
        model.append(p);
        const ul=document.createElement('ul');
        for (const c of result.citations) {
          const li=document.createElement('li');
          li.textContent=display(c) + ': “' + c.quote + '”';
          ul.append(li);
        }
        model.append(ul);
      } catch (error) {
        if (request===now) model.textContent=error.message;
      } finally {
        if (request===now) compare.disabled=false;
      }
    });
    form.addEventListener('submit',event=>{
      event.preventDefault();
      const {hits}=state();
      const hit=ref.value===''?null:hits[Number(ref.value)];
      if (!hit || !term.value.trim()) return;
      if(claims.length>=24){status.textContent='A cartridge holds up to 24 reviewed claims.';return;}
      const {section,passage,text}=hit;
      claims.push({term:term.value.trim(),kind:kind.value,sign:sign.value,excerpt:{section,passage,text}});
      status.textContent='Added your reviewed claim. Nothing was executed.';
      drawClaims();
    });
    download.addEventListener('click',async()=>{
      const {book}=state();
      if (!book || !claims.length) return;
      const id=book.id;
      const payload={book_id:id,reviewed:true,claims:claims.map(x=>({...x}))};
      try {
        const packet=await local('compile',payload);
        if (!host.isConnected || state().book?.id!==id) return;
        const link=document.createElement('a');
        const blob=URL.createObjectURL(new Blob([JSON.stringify(packet,null,2)+'\n'],{type:'application/json'}));
        link.href=blob;link.download='motif-book-cartridge.json';link.click();
        setTimeout(()=>URL.revokeObjectURL(blob),1000);
        status.textContent='Downloaded a read-only cartridge. Its claim labels are yours; the book’s passages are not included.';
      } catch (error) {
        if (host.isConnected && state().book?.id===id) status.textContent=error.message;
      }
    });
    return {reset,refresh};
  }
  root.BookCartridge={mount};
})(globalThis);
