"""Session playlist. Keep stable track identity when reordering the list."""
import random
import tkinter as tk
from tkinter import ttk
from desktop import TrackList

MODES = ("顺序播放","列表循环","单曲循环","随机播放")


class Playlist:
    def __init__(self,player,frame,button,label):
        self.player = player
        self.items = []
        self.current = None
        self.failed = set()
        self.header = label(frame,"播放列表  ·  0",14,"#222328")
        self.header.pack(fill="x",pady=9)
        add = button(frame,"＋ 加入左侧选中项",self.add,False)
        add.pack(side="top",fill="x",pady=(0,8))
        self.mode = ttk.Combobox(frame,values=MODES,state="readonly")
        self.mode.current(0)
        self.mode.pack(fill="x",ipady=4,pady=(0,8))
        bottom = tk.Frame(frame,bg=frame["bg"])
        bottom.pack(side="bottom",fill="x",pady=6)
        for text,fn in (("播放",self.choose),("置顶",self.top),("移除",self.remove)):
            button(bottom,text,fn).pack_configure(expand=True,fill="x")
        self.detail = tk.Message(frame,width=268,bg=frame["bg"],fg="#696e77",
            text="添加曲目后，双击开始连播。")
        self.detail.pack(side="bottom",fill="x",pady=9)
        self.box = TrackList(frame)
        self.box.pack(fill="both",expand=True)
        self.box.bind("<Double-1>",lambda e:self.choose() if self.box.identify_row(e.y) else None)
        self.box.bind("<Return>",self.choose)
        self.box.bind("<Delete>",self.remove)
        self.box.bind("<<ListboxSelect>>",self.describe)

    def index(self):
        selection = self.box.curselection()
        return selection[0] if selection else 0

    def describe(self,event=None):
        self.detail.configure(text=self.items[self.index()][0][:140] if self.items else "播放列表为空")

    def refresh(self,index=None):
        if index is None: index = self.index()
        self.header.config(text=f"播放列表  ·  {len(self.items)}")
        self.box.reset()
        for i,(name,url,_) in enumerate(self.items):
            self.box.append(i,name,url==self.current)
        if self.items:
            index = min(index,len(self.items)-1)
            self.box.selection_set(index)
            self.box.activate(index)
            self.box.see(str(index))
        self.describe()

    def add(self):
        p = self.player
        rows = [p.rows[i] for i in p.list.curselection()]
        if not rows:
            p.note.config(text="请先在左侧选择音频")
            return
        known = {url for _,url,_ in self.items}
        before = len(self.items)
        for name,url in rows:
            if url not in known:
                self.items.append((name,url,p.result_query))
                known.add(url)
        self.refresh(before)
        p.note.config(text=f"已加入 {len(self.items)-before} 首，重复项已跳过")

    def top(self):
        if self.items:
            self.items.insert(0,self.items.pop(self.index()))
            self.refresh(0)

    def remove(self,event=None):
        if self.items:
            i = self.index()
            self.items.pop(i)
            self.refresh(i)

    def choose(self,event=None):
        if self.items:
            self.player.play(*self.items[self.index()])

    def step(self,direction=1,automatic=False,failed=False):
        links = [row[1] for row in self.items]
        if not links or (automatic and self.current not in links):
            if automatic: self.player.stop()
            return
        if not automatic or not failed: self.failed.clear()
        if failed: self.failed.add(self.current)
        mode = self.mode.current()
        if self.current not in links:
            target = self.index()
        else:
            i = links.index(self.current)
            if automatic and mode==2 and not failed:
                target = i
            elif mode==3:
                options = [n for n,url in enumerate(links) if url not in self.failed and n!=i]
                target = random.choice(options) if options else i
            else:
                target = i+direction
                if automatic and mode==0 and target>=len(links):
                    self.player.stop()
                    return
                target %= len(links)
        if failed and links[target] in self.failed:
            self.player.stop()
            return
        self.player.play(*self.items[target],advancing=True)
