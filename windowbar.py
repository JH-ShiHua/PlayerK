"""Single Windows title strip with in-client resize handles and taskbar behavior."""
import ctypes as c
from ctypes.wintypes import RECT
import tkinter as tk

user = c.windll.user32
PTR = c.c_void_p
user.GetParent.restype = PTR
user.GetWindowLongW.argtypes = (PTR,c.c_int)
user.SetWindowLongW.argtypes = (PTR,c.c_int,c.c_long)
user.SetWindowPos.argtypes = (PTR,PTR,c.c_int,c.c_int,c.c_int,c.c_int,c.c_uint)
user.GetWindowRect.argtypes = (PTR,c.POINTER(RECT))
user.IsZoomed.argtypes = (PTR,)
GWL_STYLE = -16
WS_CAPTION = 0x00C00000
WS_THICKFRAME = 0x00040000
FRAME_BITS = WS_CAPTION | WS_THICKFRAME


def install(root,top,targets,on_close):
    def handle():
        return user.GetParent(root.winfo_id())

    def frame(event=None):
        if event is not None and event.widget is not root:
            return
        hwnd = handle()
        style = user.GetWindowLongW(hwnd,GWL_STYLE)
        if style & FRAME_BITS:
            user.SetWindowLongW(hwnd,GWL_STYLE,style & ~FRAME_BITS)
            user.SetWindowPos(hwnd,None,0,0,0,0,0x37)

    # Stay inside Tk's event loop. A synchronous WM_NCLBUTTONDOWN here
    # would start another Windows message loop inside a Python callback.
    frame()
    root.bind("<Map>",frame,add="+")
    root.bind("<Configure>",frame,add="+")
    origin = None

    def release(event=None):
        nonlocal origin
        origin = None

    def maximize(event=None):
        release()
        root.state("normal" if user.IsZoomed(handle()) else "zoomed")

    def press(event):
        nonlocal origin
        rect = RECT()
        if user.GetWindowRect(handle(),c.byref(rect)):
            origin = (event.x_root,event.y_root,rect.left,rect.top)

    def drag(event):
        nonlocal origin
        if origin is None: return
        x,y,left,upper = origin
        dx,dy = event.x_root-x,event.y_root-y
        if max(abs(dx),abs(dy)) < 4: return
        if user.IsZoomed(handle()):
            ratio = (x-left)/max(root.winfo_width(),1)
            root.state("normal")
            rect = RECT()
            user.GetWindowRect(handle(),c.byref(rect))
            left,upper = x-round((rect.right-rect.left)*ratio),y-24
            origin = (x,y,left,upper)
        user.SetWindowPos(handle(),None,left+dx,upper+dy,0,0,0x15)

    for widget in (top,*targets):
        widget.bind("<ButtonPress-1>",press)
        widget.bind("<B1-Motion>",drag)
        widget.bind("<ButtonRelease-1>",release)
        widget.bind("<Double-Button-1>",maximize)
    # Windows 10 paints the accent colour over the top of WS_THICKFRAME.
    # Small resize targets live inside the white client area instead.
    resize_origin = None

    def start_resize(event):
        nonlocal resize_origin
        resize_origin = None
        rect = RECT()
        if not user.IsZoomed(handle()) and user.GetWindowRect(handle(),c.byref(rect)):
            resize_origin = (event.x_root,event.y_root,rect)

    def resize(event,edge):
        if resize_origin is None or user.IsZoomed(handle()):
            return
        x,y,rect = resize_origin
        dx,dy = event.x_root-x,event.y_root-y
        mw,mh = root.minsize()
        left,upper,right,bottom = rect.left,rect.top,rect.right,rect.bottom
        if "w" in edge: left = min(left+dx,right-mw)
        if "e" in edge: right = max(right+dx,left+mw)
        if "n" in edge: upper = min(upper+dy,bottom-mh)
        if "s" in edge: bottom = max(bottom+dy,upper+mh)
        user.SetWindowPos(handle(),None,left,upper,right-left,bottom-upper,0x14)

    def add_handles():
        for edge in ("n","s","e","w","nw","ne","sw","se"):
            corner = len(edge)==2
            cursor = {"n":"size_ns","s":"size_ns","w":"size_we","e":"size_we",
                      "nw":"size_nw_se","se":"size_nw_se","ne":"size_ne_sw","sw":"size_ne_sw"}[edge]
            grip = tk.Frame(root,bg=top["bg"],cursor=cursor)
            grip.place(anchor=edge,relx=1 if "e" in edge else 0 if "w" in edge else .5,
                       rely=1 if "s" in edge else 0 if "n" in edge else .5,
                       relwidth=1 if edge in ("n","s") else 0,
                       relheight=1 if edge in ("e","w") else 0,
                       width=9 if corner else 0 if edge in ("n","s") else 4,
                       height=9 if corner else 0 if edge in ("e","w") else 4)
            grip.bind("<ButtonPress-1>",start_resize)
            grip.bind("<B1-Motion>",lambda e,d=edge:resize(e,d))
    root.after_idle(add_handles)

    group = tk.Frame(top,bg=top["bg"])
    group.pack(side="right",padx=(12,0))
    for kind,action in (("min",root.iconify),("max",maximize),("close",on_close)):
        control = tk.Canvas(group,width=38,height=34,bg=top["bg"],highlightthickness=0,cursor="hand2")
        control.pack(side="left")
        def draw(event=None,canvas=control,which=kind,hover=False):
            canvas.delete("all")
            canvas.configure(bg=("#d44032" if which=="close" else "#eceef0") if hover else top["bg"])
            ink = "white" if hover and which=="close" else "#37393d"
            if which=="close":
                canvas.create_line(14,12,24,22,fill=ink)
                canvas.create_line(14,22,24,12,fill=ink)
            elif which=="min":
                canvas.create_line(13,17,25,17,fill=ink)
            elif user.IsZoomed(handle()):
                canvas.create_rectangle(16,11,25,20,outline=ink)
                canvas.create_rectangle(13,14,22,23,outline=ink,fill=canvas["bg"])
            else:
                canvas.create_rectangle(14,12,24,22,outline=ink)
        draw()
        control.bind("<Enter>",lambda e,paint=draw:paint(hover=True))
        control.bind("<Leave>",draw)
        control.bind("<ButtonRelease-1>",lambda e,fn=action:fn() if 0<=e.x<38 and 0<=e.y<34 else None)
        if kind=="max":
            top.bind("<Configure>",draw,add="+")
