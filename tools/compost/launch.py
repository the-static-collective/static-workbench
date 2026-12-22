import os
from pathlib import Path
import sys
import tkinter as tk
from tkinter import filedialog,messagebox
import compost as c

def launch():
    os.umask(0o077)
    w=tk.Tk()
    w.title('Static Compost 004')
    w.configure(bg='#173f34')
    w.resizable(False,False)
    choice=[]
    def choose(op):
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
    tk.Label(w,text='STATIC COLLECTIVE    /    004',font=('Arial',10,'bold'),fg='#f1c678',bg='#173f34').pack(pady=(26,2))
    tk.Label(w,text='Compost',font=('Georgia',30),bg='#173f34',fg='white').pack(pady=(0,16))
    for op,title in [('import','Import or resume a backup'),('desk','Open my private desk'),('demo','Try the separate demo')]:
        tk.Button(w,text=title,font=('Arial',12),command=lambda op=op:choose(op),width=31,pady=7,bg='#f1c678' if op=='import' else '#fffef9',fg='#173f34').pack(pady=4,padx=28)
    tk.Label(w,text='Offline   /   No account or API key',font=('Arial',10),fg='white',bg='#173f34').pack(pady=20)
    w.mainloop()
    if not choice:
        return
    arg=choice[0]
    if arg not in ('demo','desk'):
        db=c.connect(c.DEFAULT)
        try:
            print(c.ingest(db,arg),flush=True)
        finally:
            db.close()
        arg='desk'
    sys.argv=[sys.argv[0],arg]
    c.main()

if __name__=='__main__':
    launch()
