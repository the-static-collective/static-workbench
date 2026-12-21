const {test} = require('node:test');
const assert = require('node:assert/strict');
const {search, updateNotes, notesFor} = require('../static_workbench/web/book-study.js');
const book = {id:'a'.repeat(64),sections:[
  {label:'Page 1', passages:['Mara holds the glass key.', 'The water is cold.']},
  {label:'Page 2', passages:[]},
  {label:'Page 3', passages:['Only the glass key opens the north gate.']},
]};
test('source search returns two exact passages from separate pages',()=>{
  const found = search(book,'How can Mara open the north gate with the glass key?');
  assert.deepEqual(new Set(found.map(x=>x.label)),new Set(['Page 1','Page 3']));
  for(const hit of found) assert.equal(book.sections[hit.section].passages[hit.passage],hit.text);
  assert.deepEqual(search(book,'something about zebras'),[]);
});
test('a user correction is scoped to one question and book without changing source',()=>{
  const query='How can Mara open the north gate with the glass key?';
  const sources=search(book,query);
  const notes=updateNotes([],book,query,{kind:'relationship',text:'She has the key; the book does not say she opened the gate.',refs:sources.map(x=>x.label)});
  assert.equal(notesFor(notes,book,query.toUpperCase())[0].text,notes[0].text);
  assert.equal(notesFor(notes,{...book,id:'b'.repeat(64)},query).length,0);
  assert.equal(notesFor(notes,book,'A different question').length,0);
  assert.equal(book.sections[2].passages[0],'Only the glass key opens the north gate.');
  assert.equal(updateNotes(notes,book,query,{kind:'relationship',text:'Another note',refs:['Page 99']})[0].refs.length,0);
});
