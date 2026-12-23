const {test} = require('node:test');
const assert = require('node:assert/strict');
const {webcrypto} = require('node:crypto');
const owner = require('./vendor/living-lexicon.js');
const shelf = require('./action-shelf.js');
const exact = "I think I’ve got the same photos in here twice.";

test('only one supported, ready action for the direct question', () => {
  assert.equal(shelf.offer(exact, owner, true).status, 'ready');
  assert.equal(shelf.offer(exact, null, true).status, 'missing');
  assert.equal(shelf.offer(exact, owner, false).status, 'blocked');
  for (const question of ['find similar photos', 'delete duplicate photos', 'count duplicate photos',
                          'duplicate books', 'what are duplicate photos?', 'radio checkpoint']) {
    assert.equal(shelf.offer(question, owner, true).status, 'no-action', question);
  }
});

test('owner check identifies exact copies only and reports paths without hashes', async () => {
  let reads = 0;
  const file = (path, value) => {
    const bytes = new TextEncoder().encode(value);
    return {name: path, size: bytes.length, webkitRelativePath: 'folder/' + path,
            async arrayBuffer(){ reads++; return bytes.buffer; }};
  };
  const files = [file('a.jpg','abc'), file('sub/b.jpg','abc'), file('c.jpg','abd'),
                 file('notes.txt','abc')];
  const offer = shelf.offer(exact, owner, true);
  assert.equal(reads, 0);
  assert.deepEqual(await shelf.scan(offer, owner, files, webcrypto.subtle),
                   {checked:3,groups:[['a.jpg','sub/b.jpg']]});
  assert.equal(reads, 3);
  await assert.rejects(shelf.scan({status:'ready',plan:owner.infer('duplicate books')},
                                 owner, files, webcrypto.subtle));
  assert.equal(reads, 3);
});

test('Ask Compost keeps archive leads separate from an explicitly run local check', async () => {
  const fs = require('node:fs');
  const vm = require('node:vm');
  class Element {
    constructor(tag, text=''){this.tagName=tag;this.textContent=text;this.children=[];
      this.selectedOptions=[{textContent:'Least seen'}];this.value='';this.disabled=false;this.files=[];if(tag==='input')this.webkitdirectory=false;}
    append(...items){this.children.push(...items)}
    replaceChildren(...items){this.children=items}
    setAttribute(key,value){this[key]=value}
    scrollIntoView(){}
  }
  const ids = new Map();
  const get = id => {if(!ids.has(id))ids.set(id,new Element('div'));return ids.get(id)};
  const desc = n => [n,...n.children.flatMap(desc)];
  const calls = [], old = 'We tried a duplicate-photo inventory last spring.';
  const window={LivingLexicon:owner,CompostActionShelf:shelf};
  const document={getElementById:get,createElement:t=>new Element(t)};
  const fetch = async (url,opts) => {
    const input=JSON.parse(opts.body);calls.push([url,input]);
    const result= input.op==='stats' ? {threads:1,cards:1,saved:0,tags:{}} :
      input.op==='search' ? [] :
      {consumer:'terminal',scope:'archive',items:[{heading:'Old attempt',
        sources:[{excerpt:old,role:'assistant'}]}]};
    return {ok:true,json:async()=>result};
  };
  vm.runInNewContext(fs.readFileSync('desk.js','utf8'),{window,document,location:{hash:'#demo'},
    crypto:webcrypto,fetch,console,URL,Array,setTimeout,clearTimeout});
  get('question').value=exact;
  await get('askGo').onclick();
  assert.ok(desc(get('answers')).some(el=>el.textContent===old));
  const picker=desc(get('localAction')).find(el=>el.tagName==='input');
  const run=desc(get('localAction')).find(el=>el.textContent==='Find exact copies');
  const file={name:'a.jpg',size:1,async arrayBuffer(){reads++;return new Uint8Array([5]).buffer}};
  let reads=0;
  assert.equal(run.disabled,true);
  picker.files=[file,{...file,name:'b.jpg'}];
  picker.onchange();
  assert.equal(reads,0);
  const networkBefore=calls.length;
  await run.onclick();
  assert.equal(reads,2);
  assert.equal(calls.length,networkBefore);
  assert.ok(desc(get('localAction')).some(el=>el.textContent==='a.jpg'));
  assert.ok(calls.every(([url])=>url==='/api'));
  get('question').value='delete duplicate photos';get('question').oninput();
  assert.equal(get('localAction').children.length,0);
  await get('askGo').onclick();
  assert.equal(desc(get('localAction')).some(el=>el.tagName==='input'),false);
  window.LivingLexicon=null;
  get('question').value=exact;
  await get('askGo').onclick();
  assert.equal(desc(get('localAction')).some(el=>el.tagName==='input'),false);
});
