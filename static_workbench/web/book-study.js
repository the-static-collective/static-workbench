/* Text and user notes are evidence only, never HTML or Terminal actions. */
(function (root) {
  'use strict';
  const kinds = ['language', 'relationship', 'skill', 'other'];
  const stop = new Set('how can with only the what why this that when does from have they into was where could would should about find some something please'.split(' '));
  const key = 'human-terminal.book-study.notes.v1';
  function tokens(s) { return s.normalize('NFKC').toLowerCase().match(/[\p{L}\p{N}]+/gu) || []; }
  function queryKey(s) { return tokens(s).join(' '); }
  function search(book, query) {
    const want = new Set(tokens(query).filter(w => w.length > 1 && !stop.has(w)));
    if (!want.size) return [];
    const ranked = [];
    book.sections.forEach(({label, passages}, section) => passages.forEach((text, passage) => {
      const terms = new Set(tokens(text));
      const score = Array.from(want).filter(w => terms.has(w)).length;
      if (score) ranked.push({label, text, section, passage, score});
    }));
    ranked.sort((a,b) => b.score-a.score || a.section-b.section || a.passage-b.passage);
    const ids = new Set(), results = [];
    for (const hit of ranked) {
      if (results.length === 5) break;
      if (!ids.has(hit.section)) { results.push(hit); ids.add(hit.section); }
    }
    if (results.length < 3) {
      for (const hit of ranked) {
        if (results.length >= 3) break;
        if (!results.includes(hit)) results.push(hit);
      }
    }
    return results;
  }
  function updateNotes(notes, book, prompt, {kind, text, refs}) {
    const query = queryKey(prompt);
    const note = text.trim().slice(0,600);
    if (!query || !note || !kinds.includes(kind)) return notes;
    const found = new Set(book.sections.map(s => s.label));
    const previous = notes.filter(n => n.book !== book.id || n.query !== query || n.kind !== kind);
    return [{book:book.id, query, kind, text:note, refs:Array.from(new Set(refs.filter(r => found.has(r)))).slice(0,5)}, ...previous].slice(0,120);
  }
  function notesFor(notes, book, prompt) {
    return notes.filter(n => n.book === book.id && n.query === queryKey(prompt));
  }
  function readNotes() {
    try {
      const entries = JSON.parse(root.localStorage.getItem(key) || '[]');
      return Array.isArray(entries) ? entries.slice(0,120).filter(n => n && typeof n.text === 'string' && kinds.includes(n.kind) && Array.isArray(n.refs)) : [];
    } catch { return []; }
  }
  function mount(host) {
    if (!host) return;
    const $ = sel => host.querySelector(sel);
    const file = $('#study-file'), status = $('#study-status'), ask = $('#study-query-form'),
      query = $('#study-query'), results = $('#study-results'), edit = $('#study-note-form'),
      note = $('#study-note'), kind = $('#study-kind'), sourceDesk = $('#study-source-patterns'),
      sourceList = $('#study-source-list'), sourceDownload = $('#study-source-download');
    let book = null, serial = 0, activeQuery = '', hits = [], notes = readNotes();
    const cartridge = root.BookCartridge.mount($('#book-cartridge-desk'), () => ({book, question:activeQuery, hits}));
    function add(tag, text, parent=results) {
      const item = document.createElement(tag);
      item.textContent = text;
      parent.append(item);
      return item;
    }
    function save(next) {
      try { root.localStorage.setItem(key, JSON.stringify(next)); notes = next; return true; }
      catch { status.textContent = 'This browser could not save study notes.'; return false; }
    }
    function draw() {
      results.replaceChildren();
      const saved = notesFor(notes, book, activeQuery);
      for (const n of saved) {
        add('h3', n.kind === 'skill' ? 'Your skill note · not tested' : 'Your study note · ' + n.kind);
        add('p', n.text);
        if (n.refs.length) add('p', 'Reading context: ' + n.refs.join(', ') + '. These passages do not verify your note.');
      }
      add('h3', book.study_kind === 'source' ? 'Passages from the source' : 'Passages from the book');
      if (!hits.length) add('p', 'No matching text found. Try a name or phrase the author uses.');
      for (const hit of hits) {
        const item = add('figure', '');
        add('figcaption', hit.label + ' · passage ' + (hit.passage + 1), item);
        add('blockquote', hit.text, item);
      }
    }
    async function open(picked) {
      const sequence = ++serial;
      book = null; activeQuery = ''; hits = []; cartridge.reset();
      ask.hidden = true; edit.hidden = true; results.replaceChildren();
      sourceDesk.hidden = true; sourceList.replaceChildren();
      query.value = ''; note.value = '';
      const match = /\.(epub|pdf|py|zip)$/i.exec(picked?.name || '');
      if (!match) { status.textContent = 'Choose one EPUB, PDF, Python file or source ZIP.'; return; }
      const source = /^(py|zip)$/i.test(match[1]);
      if (!picked.size || picked.size > (source ? 1 : 20) * 1024 * 1024) { status.textContent = source ? 'Choose source under 1 MiB.' : 'Choose a book no larger than 20 MiB.'; return; }
      status.textContent = 'Reading ' + picked.name + ' on this computer…';
      try {
        const response = await fetch('/api/human-terminal/learn-book?kind=' + match[1].toLowerCase(), {
          method:'POST', mode:'same-origin', cache:'no-store', headers:{'Content-Type':'application/octet-stream','X-Workbench-Study':'book/v1'},
          body:picked, signal:AbortSignal.timeout(25000)
        });
        const data = await response.json();
        if (!response.ok) throw Error(typeof data.detail==='string' ? data.detail : 'Could not read this book.');
        if (sequence !== serial || !host.isConnected) return;
        book = data;
        const count = data.sections.length - data.no_text.length;
        const skipped = data.no_text.length
          ? ' No extractable text in ' + data.no_text.slice(0,10).join(', ') + (data.no_text.length > 10 ? ' and ' + (data.no_text.length - 10) + ' more' : '') + '. Scans need OCR.'
          : '';
        status.textContent = picked.name + ': ' + count + ' of ' + data.sections.length + ' ' + (data.kind === 'pdf' ? 'pages' : 'sections') + ' with text.' + skipped;
        ask.hidden = !count;
        if (data.study_kind === 'source') {
          sourceDesk.hidden = false;
          status.textContent = picked.name + ': ' + data.source_files.length + ' Python file(s) read without running.';
          for (const entry of data.source_files) {
            if (entry.scan !== 'STATIC_SYNTAX_ONLY') add('li', entry.file + ': syntax could not be parsed. Text only.', sourceList);
          }
          for (const group of data.pattern_cartridge.patterns) {
            const refs = group.evidence.slice(0, 4).map(e => e.file + ':' + e.line).join(', ');
            add('li', group.pattern + ' · ' + group.variants.join(' / ') + ' · ' +
                group.distinct_file_contents + ' distinct file contents · ' + refs, sourceList);
          }
          const leads = data.pattern_cartridge.syntax_leads || [];
          for (const lead of leads.slice(0, 4)) {
            add('li', lead.file + ':' + lead.line +
                ' · Looks like a Click switch, but the import could not be confirmed here. Not counted.', sourceList);
          }
          if (leads.length > 4) add('li', (leads.length - 4) + ' more unconfirmed leads in the download.', sourceList);
          if (!data.pattern_cartridge.patterns.length && !leads.length) {
            add('li', 'No supported structural patterns found.', sourceList);
          }
          if (data.pattern_cartridge.truncated) add('li', 'Observation limit reached; some occurrences are not shown.', sourceList);
        }
      } catch (error) {
        if (sequence === serial) status.textContent = error.message || 'Could not read this book.';
      }
    }
    sourceDownload.addEventListener('click', () => {
      if (book?.study_kind !== 'source') return;
      const blob = new Blob([JSON.stringify(book.pattern_cartridge,null,2)+'\n'], {type:'application/json'});
      const link = document.createElement('a');
      const url = URL.createObjectURL(blob);
      link.href = url; link.download = 'source-pattern-cartridge.json'; link.click();
      setTimeout(() => URL.revokeObjectURL(url),1000);
    });
    file.addEventListener('change', () => { const picked=file.files[0]; if(picked) open(picked); file.value=''; });
    host.addEventListener('dragover', e => { if(Array.from(e.dataTransfer.types).includes('Files')) e.preventDefault(); });
    host.addEventListener('drop', e => {
      if (!e.dataTransfer.files.length) return;
      e.preventDefault(); host.querySelector('details').open = true;
      if (e.dataTransfer.files.length !== 1) {
        status.textContent = 'Choose one book at a time.'; return;
      }
      open(e.dataTransfer.files[0]);
    });
    ask.addEventListener('submit', e => {
      e.preventDefault();
      if (!book || !queryKey(query.value)) return;
      activeQuery = query.value.trim();
      hits = search(book,activeQuery);
      note.value = ''; draw(); edit.hidden = false; cartridge.refresh();
    });
    edit.addEventListener('submit', e => {
      e.preventDefault();
      if (!book || !activeQuery || !note.value.trim()) return;
      if (save(updateNotes(notes, book, activeQuery,{kind:kind.value,text:note.value,refs:hits.map(x=>x.label)}))) {
        note.value = ''; draw(); status.textContent = 'Saved to this browser for this book and question.';
      }
    });
    $('#study-forget').addEventListener('click', () => {
      if (book && save(notes.filter(n=>n.book!==book.id))) {
        draw();status.textContent = 'Forgot your study notes for this book.';
      }
    });
  }
  const api = {search, updateNotes, notesFor, mount};
  if (typeof module === 'object' && module.exports) module.exports = api;
  else root.BookStudy = api;
})(globalThis);
