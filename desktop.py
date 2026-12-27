"""Shared desktop styling and hand-drawn player controls."""
import tkinter as tk
from tkinter import ttk

BG = "#ffffff"
PANEL = "#f3f4f6"
TEXT = "#222328"
ACCENT = "#d44032"
MUTED = "#696e77"
LINE = "#e6e7ea"
RAIL = "#f8f8f9"
SELECT = "#fbe7e3"
FONT = "Microsoft YaHei UI"


def setup(root):
    root.option_add("*Font", "{Microsoft YaHei UI} 10")
    root.option_add("*Listbox.Font", "{Microsoft YaHei UI} 11")
    root.option_add("*Checkbutton.activeBackground",BG)
    root.option_add("*Checkbutton.activeForeground",TEXT)
    root.option_add("*Checkbutton.highlightThickness",0)
    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".",font=(FONT,10),foreground=TEXT,background=BG,
                    bordercolor=LINE,lightcolor=BG,darkcolor=BG,focuscolor=LINE)
    style.configure("TCombobox",padding=4,arrowsize=11,arrowcolor=MUTED)
    style.map("TCombobox",fieldbackground=[("readonly",BG)],foreground=[("readonly",TEXT)],
              selectbackground=[("readonly",BG)],selectforeground=[("readonly",TEXT)])
    style.configure("TButton",padding=(10,6))
    style.configure("Treeview",rowheight=34,fieldbackground=BG)
    style.map("Treeview",background=[("selected",SELECT)],foreground=[("selected",TEXT)])
    style.configure("Vertical.TScrollbar",arrowsize=10,background="#d7d9de",troughcolor=RAIL)
    style.configure("Horizontal.TProgressbar",background=ACCENT,troughcolor=PANEL,
                    borderwidth=0,thickness=5)


def label(parent,title,size=10,color=TEXT):
    return tk.Label(parent,text=title,bg=parent["bg"],fg=color,anchor="w",
                    font=(FONT,size,"bold" if size>=12 else "normal"))


def button(parent,title,action,accent=False,side="left"):
    b = tk.Button(parent,text=title,command=action,relief="flat",cursor="hand2",
                  bg=ACCENT if accent else PANEL,fg=BG if accent else TEXT,
                  activebackground="#bd372c" if accent else "#e4e6ea",
                  activeforeground=BG if accent else TEXT,bd=0,highlightthickness=0,
                  padx=12,pady=6)
    b.pack(side=side,padx=3)
    def hover(event):
        b.configure(background="#bd372c" if b["fg"]==BG else "#e4e6ea")
    def leave(event):
        b.configure(background=ACCENT if b["fg"]==BG else PANEL)
    b.bind("<Enter>",hover)
    b.bind("<Leave>",leave)
    return b


def divider(parent,side="top"):
    tk.Frame(parent,bg=LINE,height=1,width=1).pack(side=side,fill="x" if side in ("top","bottom") else "y")


def disc(parent,size):
    canvas=tk.Canvas(parent,width=size,height=size,bg=parent["bg"],highlightthickness=0)
    def circle(d,color):
        canvas.create_oval(d,d,size-d,size-d,fill=color,outline="")
    circle(1,"#25262a")
    for i in range(5,int(size*.31),4):
        canvas.create_oval(i,i,size-i,size-i,outline="#3c3d41")
    for angle in (115,295):
        canvas.create_arc(2,2,size-2,size-2,start=angle,extent=21,fill="#494a4e",outline="")
    circle(size*.315,ACCENT)
    circle(size*.465,BG)
    return canvas


class Transport(tk.Canvas):
    def __init__(self,parent,action,kind):
        super().__init__(parent,width=48,height=48,highlightthickness=0,
                         bg=parent["bg"],cursor="hand2",takefocus=True)
        self.pack(side="left",padx=2)
        self.kind=kind
        self.bind("<Button-1>",lambda e:action())
        self.bind("<Return>",lambda e:action())
        self.bind("<space>",lambda e:action())
        self.bind("<Enter>",lambda e:self.draw(True))
        self.bind("<Leave>",lambda e:self.draw())
        self.draw()

    def draw(self,hover=False):
        self.delete("all")
        shade=ACCENT if hover else TEXT
        if self.kind in ("play","pause"):
            self.create_oval(2,2,46,46,fill="#bd372c" if hover else ACCENT,outline="")
            if self.kind=="play":
                self.create_polygon(19,14,19,34,35,24,fill=BG)
            else:
                for x in (17,26): self.create_rectangle(x,15,x+5,33,fill=BG,outline="")
        elif self.kind=="stop":
            self.create_rectangle(18,18,30,30,fill=shade,outline="")
        else:
            d=1 if self.kind=="next" else -1
            self.create_polygon(24-d*8,15,24-d*8,33,24+d*5,24,fill=shade)
            self.create_line(24+d*7,15,24+d*7,33,width=3,fill=shade)


class Slider(tk.Canvas):
    def __init__(self,parent,to=1,value=0,command=None,width=110):
        super().__init__(parent,width=width,height=22,bg=parent["bg"],highlightthickness=0,
                         cursor="hand2",takefocus=True)
        self.limit,self.value,self.command=to,value,command
        self.bind("<Configure>",lambda e:self.draw())
        self.bind("<ButtonPress-1>",self.move)
        self.bind("<B1-Motion>",self.move)
        if command:
            self.bind("<Left>",lambda e:self.set(self.value-.05*self.limit))
            self.bind("<Right>",lambda e:self.set(self.value+.05*self.limit))

    def move(self,event):
        self.set((event.x-7)*self.limit/max(1,self.winfo_width()-14))

    def set(self,value):
        self.value=max(0,min(self.limit,float(value)))
        self.draw()
        if self.command: self.command(self.value)

    def get(self):
        return self.value

    def draw(self):
        w=self.winfo_width()-7
        if w<8: return
        self.delete("all")
        x=7+(w-7)*self.value/self.limit
        self.create_line(7,11,w,11,width=4,fill="#dedfe3",capstyle="round")
        self.create_line(7,11,x,11,width=4,fill=ACCENT,capstyle="round")
        self.create_oval(x-5,6,x+5,16,fill=ACCENT,outline="")



def sleeve(parent):
    """Record sleeve illustration for the empty library."""
    art = tk.Canvas(parent,width=218,height=150,bg=BG,highlightthickness=0)
    for radius in range(66,19,-1):
        shade = "#36373b" if radius%4==0 else "#232429"
        art.create_oval(144-radius,74-radius,144+radius,74+radius,fill=shade,outline="")
    art.create_oval(121,51,167,97,fill="#e4533e",outline="")
    art.create_oval(141,71,147,77,fill=BG,outline="")
    art.create_rectangle(11,5,149,143,fill="#f1e2cc",outline="")
    art.create_oval(36,17,108,89,fill="#db4732",outline="")
    art.create_polygon(11,90,50,61,99,99,149,51,149,143,11,143,fill="#bd6642")
    art.create_polygon(11,112,95,63,149,99,149,143,11,143,fill="#344947")
    art.create_polygon(11,134,58,104,95,117,149,88,149,143,11,143,fill="#172b2a")
    for i in range(4):
        art.create_line(22,121+4*i,49,121+4*i,fill="#e9dabf")
    return art


class TrackList(ttk.Treeview):
    """Indexed song rows with a fixed number column and scroll-on-overflow."""
    def __init__(self,parent,multiple=False):
        style = "Results.Treeview" if multiple else "Queue.Treeview"
        ttk.Style(parent).configure(style,background=parent["bg"],
            fieldbackground=parent["bg"],rowheight=36,borderwidth=0,relief="flat")
        super().__init__(parent,columns=("index","track"),show="",style=style,
                         selectmode="extended" if multiple else "browse",height=2)
        self.column("index",width=40,minwidth=40,stretch=False,anchor="center")
        self.column("track",width=100,minwidth=80)
        self.tag_configure("playing",foreground=ACCENT)
        self.tag_configure("stripe",background="#fafafa" if multiple else "#f3f3f5")
        self.scroll=ttk.Scrollbar(parent,command=self.yview)
        self.configure(yscrollcommand=self.on_scroll)
        self.bind("<<TreeviewSelect>>",lambda e:self.event_generate("<<ListboxSelect>>"))

    def on_scroll(self,start,end):
        if float(start)<=0 and float(end)>=1:
            self.scroll.pack_forget()
        elif not self.scroll.winfo_manager():
            self.scroll.pack(side="right",fill="y",before=self)
        self.scroll.set(start,end)

    def reset(self):
        self.delete(*self.get_children())

    def append(self,i,name,playing=False):
        tags = ("playing",) if playing else (("stripe",) if i%2 else ())
        self.insert("","end",iid=str(i),values=("▶" if playing else f"{i+1:02}",name),tags=tags)

    def get(self,index):
        return self.set(str(index),"track")

    def curselection(self):
        return tuple(int(i) for i in self.selection())

    def selection_set(self,first,last=None):
        last=first if last is None else last
        super().selection_set(*(str(i) for i in range(first,last+1)))

    def selection_clear(self,first,last):
        if last=="end": last=len(self.get_children())-1
        self.selection_remove(*(str(i) for i in range(first,last+1)))

    def activate(self,index):
        self.focus(str(index))
