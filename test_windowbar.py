"""Regression check for the Win32 caption reappearing on activation."""
import ctypes as c
from ctypes.wintypes import RECT
from player import Player,tk
from windowbar import user, PTR, WS_CAPTION, GWL_STYLE


def test_windowbar():
    r=tk.Tk()
    r.attributes("-alpha",0)
    p=Player(r)
    user.SendMessageW.argtypes = (PTR,c.c_uint,c.c_ssize_t,c.c_ssize_t)
    r.update()
    top=r.winfo_children()[0]
    h=user.GetParent(r.winfo_id())

    def verify(step):
        r.update()
        hwnd=user.GetParent(r.winfo_id())
        rect=RECT()
        user.GetWindowRect(PTR(hwnd),c.byref(rect))
        style=user.GetWindowLongW(hwnd,GWL_STYLE)
        inset=r.winfo_rooty()-rect.top
        print(step,hex(style & 0xffffffff),r.state(),inset)
        assert not style & WS_CAPTION
        assert not style & 0x40000 # WS_THICKFRAME
        if r.state() in ("normal","zoomed"):
            assert inset == 0 == r.winfo_rootx()-rect.left

    verify("initial")
    for widget in [top,*top.winfo_children()[:2]]:
        widget.event_generate("<ButtonPress-1>",x=6,y=8)
        widget.event_generate("<ButtonRelease-1>",x=6,y=8)
        verify("caption click")
    for active in (0,1):
        user.SendMessageW(h,0x86,active,0)
        verify("activation")
    user.SetWindowLongW(h,GWL_STYLE,user.GetWindowLongW(h,GWL_STYLE)|WS_CAPTION)
    r.event_generate("<Configure>")
    verify("style reset")
    start_x, start_y = r.winfo_rootx(),r.winfo_rooty()
    top.event_generate("<ButtonPress-1>",x=110,y=24,time=5000)
    top.event_generate("<B1-Motion>",x=111,y=25)
    r.update()
    assert (r.winfo_rootx(),r.winfo_rooty())==(start_x,start_y)
    top.event_generate("<B1-Motion>",x=145,y=44)
    top.event_generate("<ButtonRelease-1>",x=145,y=44)
    verify("drag")
    assert (r.winfo_rootx(),r.winfo_rooty())==(start_x+35,start_y+20)
    for state in ("zoomed","normal","iconic","normal"):
        r.state(state)
        verify(state)
    r.geometry("1110x720+100+120")
    verify("move and resize")
    for edge in ("n","s","e","w","nw","ne","sw","se"):
        grip = next(w for w in r.place_slaves() if str(w.place_info()["anchor"])==edge)
        assert grip.winfo_ismapped()
        # Hit-test the client directly since the test window is transparent.
        point = (grip.winfo_x()+grip.winfo_width()//2) | ((grip.winfo_y()+grip.winfo_height()//2)<<32)
        child = user.ChildWindowFromPointEx(PTR(r.winfo_id()),c.c_longlong(point),1)
        assert child==grip.winfo_id(), (edge,child,grip.winfo_id())
        before = r.winfo_width(),r.winfo_height()
        grip.event_generate("<ButtonPress-1>",x=1,y=1)
        grip.event_generate("<B1-Motion>",x=-4 if "w" in edge else 6,y=-4 if "n" in edge else 6)
        grip.event_generate("<ButtonRelease-1>",x=1,y=1)
        verify(edge)
        assert r.winfo_width()==before[0]+(5 if edge not in ("n","s") else 0)
        assert r.winfo_height()==before[1]+(5 if edge not in ("w","e") else 0)
    p.close()


if __name__=="__main__":
    test_windowbar()
