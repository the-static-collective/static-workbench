import os
from pathlib import Path
import sys
import json
import intake
import catalog
import tkinter as tk
from tkinter import filedialog,messagebox
import compost as c

def launch():
    os.umask(0o077)
    w=tk.Tk()
    w.title('Static Compost 008')
    w.configure(bg='#173f34')
    w.resizable(False,False)
    choice=[]
    def add_source():
        menu=tk.Toplevel(w)
        menu.title('Choose a local source')
        menu.resizable(False,False)
        def add(kind,folder,label):
            picker=filedialog.askdirectory if folder else filedialog.askopenfilename
            path=picker(parent=menu,title=label)
            if not path:
                return
            config=None
            if kind=='catalog':
                fields=catalog.shape(Path(path))
                preview=json.dumps(fields.get('mapping') or fields,indent=2,ensure_ascii=False)
                if {'id','title'}.issubset(fields.get('mapping',{})):
                    decision=messagebox.askyesnocancel('Music field preview',
                        preview[:900]+'\n\nYes uses the detected fields. No lets you choose a custom JSON mapping.',
                        parent=menu)
                else:
                    if not messagebox.askokcancel('Choose a song list and columns',
                            preview[:900]+'\n\nChoose a JSON mapping with one song list, an ID and a title. See INTAKE.md.',parent=menu):
                        return
                    decision=False
                if decision is None:
                    return
                if not decision:
                    filename=filedialog.askopenfilename(parent=menu,title='Choose field mapping JSON')
                    if not filename:
                        return
                    config=json.loads(Path(filename).read_text(encoding='utf-8-sig'))
                    mapped=catalog.shape(Path(path),config)
                    if 'mapping' not in mapped:
                        raise ValueError('Choose a single catalog member and list in the mapping.')
                    if not messagebox.askokcancel('Check custom mapping',
                            json.dumps(mapped['mapping'],indent=2,ensure_ascii=False)[:900],parent=menu):
                        return
            if messagebox.askokcancel('Track local source',f'{label}\n{path}\n\nIndex this source now and include it in future refreshes? Historical copies remain in your local store.',parent=menu):
                choice.append((kind,path,config))
                w.destroy()
        for kind,folder,label in [
            ('backup',True,'Folder of ChatGPT ZIPs'),
            ('documents',True,'Folder of documents or code'),
            ('documents',False,'Document or GitBook export ZIP'),
            ('git',True,'Local Git repository or bare mirror'),
            ('catalog',False,'Song catalog or music export ZIP'),
            ('returns',True,'Folder of discovery returns')]:
            tk.Button(menu,text=label,width=39,pady=6,
                      command=lambda k=kind,f=folder,l=label:add(k,f,l)).pack(padx=18,pady=4)
        menu.transient(w)
        menu.grab_set()

    def choose(op):
        if op=='add':
            add_source()
            return
        if op=='import':
            path=filedialog.askopenfilename(title='Choose your original ZIP, JSON, JSONL or Black Star database')
            if not path:
                return
            info,items,other=c.src.inventory(Path(path))
            mb=sum(i[1] for i in items)/2**20
            if not messagebox.askokcancel('Local import',f'{info}  /  {len(items)} part(s)  /  {mb:,.1f} MiB before indexing\n{other} other entries left in place.\n\nPrivate index location\n{c.DEFAULT}\n\nLeave the console open while it runs. Select this file again to resume.'):
                return
            choice.append(path)
        else:
            choice.append(op)
        w.destroy()
    def handler(*args):
        messagebox.showerror('Please check the file',str(args[1]))
    w.report_callback_exception=handler
    tk.Label(w,text='STATIC COLLECTIVE    /    008',font=('Arial',10,'bold'),fg='#f1c678',bg='#173f34').pack(pady=(26,2))
    tk.Label(w,text='Compost',font=('Georgia',30),bg='#173f34',fg='white').pack(pady=(0,16))
    for op,title in [('import','Import or resume a backup'),('desk','Open my private desk'),('add','Add a source to track'),('refresh','Refresh tracked sources'),('watch','Watch sources every 5 minutes'),('demo','Try the separate demo')]:
        tk.Button(w,text=title,font=('Arial',12),command=lambda op=op:choose(op),width=31,pady=7,bg='#f1c678' if op=='import' else '#fffef9',fg='#173f34').pack(pady=4,padx=28)
    tk.Label(w,text='Offline   /   No account or API key',font=('Arial',10),fg='white',bg='#173f34').pack(pady=20)
    w.mainloop()
    if not choice:
        return
    arg=choice[0]
    if arg=='watch':
        sys.argv=[sys.argv[0],'watch']
        c.main()
        return
    if arg not in ('demo','desk'):
        db=c.connect(c.DEFAULT)
        try:
            if isinstance(arg,tuple):
                print(intake.register(db,*arg),flush=True)
            elif arg=='refresh':
                results=intake.refresh(db)
                print(results,flush=True)
                errors=[r for r in results if 'error' in r]
                if errors:
                    messagebox.showwarning('Some sources could not refresh',str(errors)[:900])
            else:
                print(c.ingest(db,arg),flush=True)
        finally:
            db.close()
        arg='desk'
    sys.argv=[sys.argv[0],arg]
    c.main()

if __name__=='__main__':
    launch()
