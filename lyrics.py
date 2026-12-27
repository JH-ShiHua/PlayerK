"""NotchMuse timed-text search and export for PlayerK."""
import ctypes
import math
from pathlib import Path
import re
import tkinter as tk
from tkinter import ttk, filedialog
import requests
from captions import Captions

SITE = "https://notchmuse.com/zh/lyrics-downloader/"
API = "https://notchmuse.com/api/tools/lyrics-search"


def search(keyword, direct):
    with requests.Session() as client:
        client.trust_env = not direct
        response = client.get(API, params={"q":keyword[:200]},
                              headers={"Referer":SITE}, timeout=(6,15))
        response.raise_for_status()
        data = response.json()
    if not data.get("ok") or not isinstance(data.get("results"), list):
        raise ValueError("搜索服务未返回结果")
    return data["results"]


def simplified(text):
    convert = ctypes.windll.kernel32.LCMapStringEx
    args = ("zh-CN",0x02000000,text,-1)
    size = convert(*args,None,0,None,None,0)
    if not size:
        raise ctypes.WinError()
    out = ctypes.create_unicode_buffer(size)
    if not convert(*args,out,size,None,None,0):
        raise ctypes.WinError()
    return out.value


def duration(track):
    return float(track.get("duration") or 0)


def timestamp(t):
    secs,ms = divmod(max(0,round(t*1000)),1000)
    mins,sec = divmod(secs,60)
    return f"{mins//60:02}:{mins%60:02}:{sec:02},{ms:03}"


def formats(track):
    if track.get("syncedLyrics"):
        return "LRC / SRT"
    if track.get("srtLyrics"):
        return "SRT"
    if track.get("vttLyrics"):
        return "VTT"
    return "纯文本" if track.get("hasPlain") else "无字幕"


def export(track, ext):
    raw = track.get("syncedLyrics") or ""
    if ext == "srt" and track.get("srtLyrics"):
        text = simplified(track["srtLyrics"])
        Captions(text)
        return text
    if not raw:
        raise ValueError("缺少时间轴")
    text = simplified(raw)
    cues = Captions(text).cues
    if ext == "lrc":
        return text
    blocks = []
    for start,end,line in cues:
        if not line or end <= 0:
            continue
        if not math.isfinite(end):
            end = duration(track) if duration(track)>start else start+5
        blocks.append(f"{len(blocks)+1}\n{timestamp(start)} --> {timestamp(end)}\n{line}\n\n")
    if not blocks:
        raise ValueError("无字幕")
    return "".join(blocks)


LIBRARY = Path(__file__).resolve().parent
EXTENSIONS = ("lrc","srt","vtt")


def library_files():
    for ext in EXTENSIONS:
        folder = LIBRARY/ext.upper()
        for file in sorted(folder.glob("*."+ext)):
            if file.is_file():
                yield file


def match_local(name):
    key = name.strip().casefold()
    if not key: return
    choices = []
    for path in library_files():
        stem = path.stem.casefold()
        if stem==key:
            return path
        parts = stem.split(" - ")
        if key in parts or (len(parts)>1 and all(part in key for part in parts)):
            choices.append(path)
    if choices:
        return choices[0]


def cache_first(rows):
    for row in rows:
        for ext,key in (("lrc","syncedLyrics"),("srt","srtLyrics"),("vtt","vttLyrics")):
            if not row.get(key): continue
            folder = LIBRARY/ext.upper()
            folder.mkdir(exist_ok=True)
            paths = save([row],folder,ext,reuse=True)
            if paths:
                return paths[0]


def save(tracks, folder, ext, reuse=False):
    saved = []
    for track in tracks:
        try:
            actual = "srt" if ext=="lrc" and not track.get("syncedLyrics") else ext
            text = simplified(track["vttLyrics"]) if actual=="vtt" else export(track,actual)
            Captions(text)
            name = " - ".join(filter(None,(track.get("artistName"),track.get("trackName"))))
            name = re.sub(r'[\\/:*?"<>|\x00-\x1f]',"_",simplified(name))[:100].strip(". ") or "字幕"
            if re.fullmatch(r"(CON|PRN|AUX|NUL|COM\d|LPT\d)(\..*)?",name,re.I):
                name = "_"+name
            for n in range(1,10000):
                path = Path(folder)/(name+("" if n==1 else f" ({n})")+"."+actual)
                try:
                    with path.open("x",encoding="utf-8",newline="") as out:
                        out.write(text.replace("\r\n","\n"))
                except FileExistsError:
                    if reuse and path.stat().st_size<4194304:
                        if path.read_text(encoding="utf-8-sig",errors="replace")==text.replace("\r\n","\n"):
                            saved.append(path)
                            break
                    continue
                saved.append(path)
                break
        except (OSError,ValueError):
            continue
    return saved


class Browser:
    def __init__(self, player, button):
        self.player,self.button = player,button
        self.files = {}
        self.results = []
        self.query = tk.StringVar(master=player.root)
        self.status = tk.StringVar(master=player.root,value="输入歌名或歌手搜索")
        self.window = None

    def lookup(self, keyword, for_current=True):
        keyword = keyword.strip()
        if not keyword: return
        self.query.set(keyword)
        self.results = []
        self.populate()
        self.status.set("正在搜索 NotchMuse…")
        self.button.config(text="歌词搜索中")
        direct = self.player.direct.get()
        token = self.player.version["play"] if for_current and self.player.media else None
        self.player.run("lyrics",lambda:search(keyword,direct),lambda rows:self.complete(rows,keyword,token))

    def complete(self, results, keyword, token=None):
        if isinstance(results,Exception):
            self.button.config(text="歌词重试")
            self.status.set("NotchMuse 请求失败，请重试或点「打开网站」")
            return
        self.results = results
        self.button.config(text=f"歌词 ({len(results)})")
        self.status.set(f"匹配 {len(results)} 个版本。双击加载，按 Ctrl 或 Shift 多选下载。" if results else "没有匹配结果，请尝试歌名或歌手。")
        self.populate()
        try:
            path = cache_first(results)
        except OSError:
            path = None
        if path:
            self.files[keyword] = path
            self.status.set(f"已保存 {path.parent.name}/{path.name}。双击切换版本，Ctrl 多选。")
            if token is not None and token==self.player.version["play"]:
                self.player.play_query = keyword
            self.player.auto_lyrics(keyword,path)
        elif results:
            self.status.set("没有可保存的时间轴，或字幕目录写入失败")

    def open(self):
        if self.window:
            self.window.deiconify()
            self.window.lift()
            return
        import webbrowser
        from urllib.parse import urlencode
        w = self.window = tk.Toplevel(self.player.root)
        w.title("NotchMuse  ·  歌词匹配")
        w.geometry("820x460")
        w.minsize(650,340)
        w.configure(bg="#ffffff",padx=16,pady=14)
        w.protocol("WM_DELETE_WINDOW",w.withdraw)
        bar = tk.Frame(w,bg=w["bg"])
        bar.pack(fill="x")
        entry = ttk.Entry(bar,textvariable=self.query)
        entry.pack(side="left",fill="x",expand=True,ipady=4)
        entry.bind("<Return>",lambda _:self.lookup(self.query.get()))
        ttk.Button(bar,text="搜索歌词",command=lambda:self.lookup(self.query.get())).pack(side="left",padx=8)
        ttk.Button(bar,text="打开网站",command=lambda:webbrowser.open(SITE+"?"+urlencode({"q":self.query.get()}))).pack(side="left")
        tk.Label(w,textvariable=self.status,bg=w["bg"],fg="#696e77",anchor="w").pack(fill="x",pady=9)
        footer = tk.Frame(w,bg=w["bg"])
        footer.pack(side="bottom",fill="x",pady=(12,0))
        for title,fn in (("全选",lambda:self.table.selection_set(self.table.get_children())),
                         ("加载到播放器",self.apply),("下载简体 LRC",lambda:self.download("lrc")),
                         ("下载简体 SRT",lambda:self.download("srt"))):
            ttk.Button(footer,text=title,command=fn).pack(side="left",padx=4)
        cols = ("匹配音频","歌手","专辑","时长","格式")
        self.table = t = ttk.Treeview(w,columns=cols,show="headings",selectmode="extended")
        for col,width in zip(cols,(210,140,170,70,100)):
            t.heading(col,text=col)
            t.column(col,width=width,minwidth=55)
        scroll = ttk.Scrollbar(w,command=t.yview)
        scroll.pack(side="right",fill="y")
        t.configure(yscrollcommand=scroll.set)
        t.pack(fill="both",expand=True)
        t.bind("<Double-1>",lambda e:self.apply() if t.identify_row(e.y) else None)
        t.bind("<Return>",lambda e:self.apply())
        self.populate()
        entry.focus_set()

    def populate(self):
        if not self.window: return
        self.table.delete(*self.table.get_children())
        for i,r in enumerate(self.results):
            d = round(duration(r))
            self.table.insert("","end",iid=str(i),values=(r.get("trackName"),r.get("artistName"),
                r.get("albumName") or "—", f"{d//60:02}:{d%60:02}" if d else "—",formats(r)))

    def selected(self):
        return [self.results[int(i)] for i in self.table.selection()]

    def apply(self):
        rows = self.selected()
        if len(rows)!=1 or not self.player.media:
            self.status.set("请先播放音频，然后选择一个版本加载")
            return
        track = rows[0]
        try:
            if formats(track)=="VTT":
                cues = Captions(simplified(track["vttLyrics"]))
            else:
                cues = Captions(export(track,"lrc" if track.get("syncedLyrics") else "srt"))
        except (ValueError,OSError):
            self.status.set("此版本没有可用时间轴，请换一个版本")
            return
        self.player.manual_cues = True
        self.player.version["captions"] += 1
        self.player.visible.set(True)
        self.player.set_captions(cues)
        self.window.withdraw()

    def download(self,ext):
        tracks = self.selected()
        if not tracks:
            self.status.set("请先选中一个或多个版本")
            return
        folder = filedialog.askdirectory(parent=self.window,title="选择字幕保存目录",initialdir=LIBRARY/ext.upper())
        if not folder: return
        saved = save(tracks,folder,ext)
        lrc = sum(p.suffix==".lrc" for p in saved)
        self.status.set(f"已保存 {lrc} 个 LRC、{len(saved)-lrc} 个 SRT。无时间轴或写入失败 {len(tracks)-len(saved)} 个。")
