import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / ".deps"))
import queue
import threading
import tkinter as tk
from tkinter import ttk, filedialog
from urllib.parse import urlsplit
import yt_dlp
from yt_dlp.extractor.bilibili import BilibiliBaseIE
from bili_import import clipboard_html, parse_cards
from yt_dlp.utils import clean_html
from audio_engine import Audio
import captions
import lyrics
from playlist import Playlist
import karaoke

SITES = {"哔哩哔哩":"bilisearch", "YouTube":"ytsearch", "SoundCloud":"scsearch"}
from desktop import BG,PANEL,TEXT,ACCENT,MUTED,RAIL,SELECT,button,label,divider,disc,Slider,Transport,setup,TrackList,sleeve


def online(url):
    return urlsplit(url).scheme in ("https", "http")

def bili_search(y, query):
    prefix, keyword = query.split(":", 1)
    limit = int(prefix.removeprefix("bilisearch") or 15)
    api = BilibiliBaseIE(y)
    params = api._sign_wbi(dict(keyword=keyword, search_type="video", page=1), keyword)
    response = api._download_json(
        "https://api.bilibili.com/x/web-interface/wbi/search/type", keyword,
        query=params, headers={"Referer": "https://search.bilibili.com/"})
    if response.get("code"):
        raise ValueError(f"B 站搜索失败 ({response['code']})")
    rows = []
    for item in (response.get("data") or {}).get("result") or []:
        title = clean_html(item.get("title") or "")
        link = item.get("arcurl")
        if item.get("bvid"):
            link = "https://www.bilibili.com/video/" + item["bvid"]
        if title and link and online(link):
            rows.append((" ".join(title.split()),link))
    return rows[:limit]


def explain_error(exc, bili=False):
    reason = str(exc)
    if "412" in reason or "-352" in reason:
        if bili:
            return "B 站拒绝了搜索请求。点「网页搜索」，复制结果页后点「导入 B 站结果」。"
        return "网站拒绝了请求，请在浏览器中检查访问状态。"
    if "proxy" in reason.lower():
        return "代理连接失败，请检查代理设置或勾选「直连网站」。"
    if "timed out" in reason.lower() or "10054" in reason:
        return "网络超时或连接中断，请检查网络或使用「网页搜索」。"
    if bili:
        return "B 站搜索暂不可用，请使用「网页搜索」和「导入 B 站结果」。"
    return "失败  ·  " + (reason.splitlines() or ["未知错误"])[0]


def extract(url, search=False, direct=False, caption_tracks=None):
    opts = dict(quiet=True, no_warnings=True, noplaylist=True, socket_timeout=12,
                retries=1, extractor_retries=1, js_runtimes={"node": {}, "deno": {}},
                extract_flat=search, format="bestaudio/best")
    if direct: opts['proxy'] = ''
    if caption_tracks is not None:
        opts.update(writesubtitles=True, writeautomaticsub=True)
    with yt_dlp.YoutubeDL(opts) as y:
        if search and url.startswith("bilisearch"):
            return bili_search(y,url)
        data = y.extract_info(url, download=False)
    if caption_tracks is not None:
        caption_tracks.extend(captions.tracks(data))
    if search:
        rows = []
        for e in data["entries"]:
            if not e:
                continue
            link = e.get("webpage_url") or e.get("url") or ""
            if online(link):
                name = " ".join((e.get("title") or e.get("fulltitle") or "").split())
                rows.append((name or f"未提供标题 · {e.get('id') or link}", link))
        return rows
    link = data["url"]
    if not online(link):
        raise ValueError("没有可播放的 HTTP 音频流")
    headers = "".join(f"{k}: {v}\r\n" for k,v in data.get("http_headers", {}).items()
                      if k.lower() in ("user-agent","referer","origin","accept","accept-language"))
    return data.get("title") or url, link, {"direct":direct,"headers":headers, "rw_timeout":"15000000"}

def clock(seconds):
    m,s = divmod(int(max(seconds,0)),60)
    return f"{m:02}:{s:02}"

class Player:
    def __init__(self, root):
        self.root = root
        self.jobs = queue.Queue()
        self.version = {"play":0,"search":0,"captions":0,"lyrics":0}
        self.cues = None
        self.media = None
        self.rows = []
        self.result_query = self.play_query = ""
        self.manual_cues = False
        self.pending_path = None
        self.drag = False
        root.title("PlayerK")
        root.geometry("1190x800")
        root.configure(bg=BG)
        setup(root)
        root.iconbitmap(str(Path(__file__).with_name("PlayerK.ico")))
        top = tk.Frame(root,bg=BG,padx=14,pady=12)
        top.pack(fill="x")
        logo = disc(top,36)
        logo.pack(side="left")
        brand = label(top,"PlayerK",17)
        brand.pack(side="left",padx=(8,26))
        if sys.platform=="win32":
            import windowbar
            windowbar.install(root,top,(brand,logo),self.close)
        self.direct = tk.BooleanVar(value=True)
        bar = top
        self.site = ttk.Combobox(bar,values=list(SITES),state="readonly",width=11)
        button(top,"＋ 本地音频",self.local,False,"right")
        self.import_button = button(top,"导入 B 站",self.import_bili,False,"right")
        self.web_button = button(bar,"网页搜索",self.web,False,"right")
        divider(root)
        dock = tk.Frame(root,bg=BG,padx=22,pady=12)
        dock.pack(side="bottom",fill="x")
        divider(root,"bottom")
        side = tk.Frame(root,bg=RAIL,width=304,padx=14,pady=8)
        side.pack(side="right",fill="y")
        side.pack_propagate(False)
        divider(root,"right")
        root = tk.Frame(self.root,bg=BG,padx=22,pady=9)
        root.pack(fill="both",expand=True)
        def row():
            f = tk.Frame(root,bg=BG)
            f.pack(fill="x",pady=3)
            return f
        self.playlist = Playlist(self,side,button,label)
        self.site.current(0)
        self.site.pack(side="left",ipady=5)
        button(bar,"搜索",self.submit,True,"right")
        self.entry = tk.Entry(bar,bg=PANEL,fg=TEXT,insertbackground=TEXT,relief="flat")
        self.entry.pack(fill="x",padx=8,ipady=8)
        self.entry.bind("<Return>",lambda e:self.submit())
        hint = tk.Label(self.entry,text="搜索歌名或粘贴链接     Ctrl + F",bg=PANEL,fg=MUTED)
        hint.place(x=6,rely=.5,anchor="w")
        hint.bind("<Button-1>",lambda e:self.entry.focus_set())
        self.entry.bind("<FocusIn>",lambda e:hint.place_forget())
        self.entry.bind("<FocusOut>",lambda e:hint.place(x=6,rely=.5,anchor="w") if not self.entry.get() else None)
        heading = row()
        label(heading,"曲目",14).pack(side="left")
        tk.Checkbutton(heading,text="直连网站",variable=self.direct,bg=BG,fg=MUTED,
                       selectcolor=BG).pack(side="right")
        self.note = label(heading,"双击播放，Ctrl 或 Shift 多选",9,MUTED)
        self.note.configure(wraplength=488,justify="left")
        self.note.pack(side="left",padx=16)
        results = tk.Frame(root,bg=BG)
        results.pack(fill="both",expand=True)
        self.list = TrackList(results,True)
        self.list.pack(fill="both",expand=True)
        self.empty = tk.Frame(results,bg=BG)
        self.empty.place(relx=.5,rely=.5,anchor="center")
        sleeve(self.empty).pack()
        label(self.empty,"还没有曲目",12).pack(pady=(8,0))
        label(self.empty,"在上方搜索，或按 Ctrl + O 打开音频",9,MUTED).pack()
        self.root.bind("<Control-o>",lambda e:self.local())
        self.root.bind("<Control-f>",lambda e:self.entry.focus_set())
        self.preview = tk.Text(root,height=1,wrap="char",bg=BG,fg=MUTED,
                               relief="flat",padx=8,pady=4,state="disabled")
        divider(root)
        self.list.bind("<<ListboxSelect>>",self.preview_title)
        self.list.bind("<Double-1>",lambda e:self.choose() if self.list.identify_row(e.y) else None)
        self.list.bind("<Return>",self.choose)
        self.subtitle_row = sub = row()
        label(sub,"歌词",12).pack(side="left",padx=(0,8))
        button(sub,"本地歌词",self.load_captions,False,"right")
        lyric_button = button(sub,"搜索歌词",lambda:self.lyrics.open(),False,"right")
        self.lyrics = lyrics.Browser(self,lyric_button)
        self.line_count = ttk.Combobox(sub,state="readonly",values=("1 行","3 行","5 行","7 行"),width=5)
        self.line_count.current(1)
        self.line_count.pack(side="right",padx=4)
        self.line_count.bind("<<ComboboxSelected>>",lambda e:self.render_caption())
        self.visible = tk.BooleanVar(value=True)
        tk.Checkbutton(sub,text="显示字幕",variable=self.visible,bg=BG,fg=TEXT,
                       selectcolor=PANEL,activebackground=BG,activeforeground=TEXT,
                       command=self.render_caption).pack(side="left")
        self.sub_status = label(sub,"支持 LRC、SRT、VTT",9,MUTED)
        self.sub_status.pack(side="left",padx=10)
        self.caption_panel = tk.Frame(root,bg=BG,pady=6)
        self.caption_panel.pack(fill="x")
        self.lines = []
        for i in range(-3,4):
            item = label(self.caption_panel,"",15 if not i else 10,ACCENT if not i else MUTED)
            item.config(anchor="center",justify="center",bg=BG,height=1 if i else 2)
            item.grid(row=i+3,column=0,sticky="ew")
            self.lines.append(item)
        self.caption_panel.columnconfigure(0,weight=1)
        self.caption = self.lines[3]
        self.caption_panel.bind("<Configure>",lambda e:self.caption.configure(wraplength=max(1,e.width-20)))
        self.render_caption()
        controls = tk.Frame(dock,bg=BG)
        controls.pack(side="left",padx=(0,18))
        Transport(controls,lambda:self.playlist.step(-1),"prev")
        self.pause = Transport(controls,self.toggle,"play")
        Transport(controls,self.playlist.step,"next")
        Transport(controls,self.stop,"stop")
        self.volume = Slider(dock,value=.7,command=self.adjust)
        self.volume.pack(side="right")
        label(dock,"音量",9,MUTED).pack(side="right",padx=(22,8))
        disc(dock,50).pack(side="left",padx=(0,12))
        line = tk.Frame(dock,bg=BG)
        line.pack(fill="x",expand=True)
        self.time = label(line,"00:00 / 00:00",9,MUTED)
        self.time.pack(side="right")
        self.title = label(line,"尚未播放",12)
        self.title.pack(fill="x")
        self.seek = Slider(dock)
        self.seek.pack(fill="x")
        self.seek.bind("<ButtonPress-1>",lambda e:setattr(self,"drag",True),add="+")
        self.seek.bind("<ButtonRelease-1>",self.jump)
        divider(root)
        self.monitor = None
        mic = row()
        label(mic,"耳返",12).pack(side="left",padx=(0,8))
        routing = row()
        label(routing,"麦克风").pack(side="left")
        self.devices = ttk.Combobox(routing,state="readonly",width=21,postcommand=self.refresh_mics)
        self.devices.pack(side="left",padx=6,ipady=2,fill="x",expand=True)
        label(routing,"耳返输出").pack(side="left")
        self.outputs = ttk.Combobox(routing,state="readonly",width=21,postcommand=self.refresh_mics)
        self.outputs.pack(side="left",padx=6,ipady=2,fill="x",expand=True)
        self.mic_button = button(mic,"开启耳返",self.toggle_mic)
        self.boost = tk.BooleanVar(value=True)
        tk.Checkbutton(mic,text="自动增益",variable=self.boost,bg=BG,fg=TEXT,
                       selectcolor=PANEL,activebackground=BG,activeforeground=TEXT,
                       command=lambda:self.mix(None)).pack(side="left")
        self.refresh_mics()
        label(mic,"输入").pack(side="left")
        self.meter = ttk.Progressbar(mic,length=65,maximum=1)
        self.meter.pack(side="left",padx=6)
        label(mic,"返听").pack(side="left")
        self.out_meter = ttk.Progressbar(mic,length=65,maximum=1)
        self.out_meter.pack(side="left",padx=6)
        self.mic_status = label(mic,"请先戴好耳机，再开启耳返",9,MUTED)
        self.mic_status.pack(side="left",padx=4)
        def mixer():
            if routing.winfo_manager():
                routing.pack_forget()
                effects.pack_forget()
                fold.configure(text="展开调音")
            else:
                for block in (routing,effects):
                    block.pack(fill="x",pady=3)
                fold.configure(text="收起调音")
        fold = button(mic,"收起调音",mixer,False,"right")
        effects = row()
        label(effects,"人声音量").pack(side="left")
        self.voice = Slider(effects,to=1,value=.60,command=self.mix)
        self.voice.pack(side="left",fill="x",expand=True,padx=12)
        label(effects,"KTV 混响").pack(side="left")
        self.reverb = Slider(effects,to=1,value=.48,command=self.mix)
        self.reverb.pack(side="left",fill="x",expand=True,padx=12)
        self.root.bind("<Control-m>",lambda e:mixer())
        self.root.protocol("WM_DELETE_WINDOW",self.close)
        self.tick()

    def run(self,key,fn,done):
        self.version[key] += 1
        token = self.version[key]
        def work():
            try:
                value = fn()
            except Exception as exc:
                value = exc
            self.jobs.put((key,token,done,value))
        threading.Thread(target=work,daemon=True).start()

    def import_bili(self):
        try:
            rows = parse_cards(clipboard_html())
        except (OSError,ValueError) as exc:
            self.note.config(text=str(exc))
            return
        if not rows:
            self.note.config(text="没有找到 B 站视频。请复制搜索结果页的正文，或粘贴单个视频网址播放。")
            return
        self.version["search"] += 1
        self.site.current(0)
        self.show(rows)

    def web(self):
        import webbrowser
        from urllib.parse import quote_plus
        urls = ["https://search.bilibili.com/all?keyword=",
                "https://www.youtube.com/results?search_query=",
                "https://soundcloud.com/search?q="]
        webbrowser.open(urls[self.site.current()]+quote_plus(self.entry.get().strip()))
        if self.site.current()==0:
            self.note.config(text="在浏览器中完成登录或验证，点击结果页正文，按 Ctrl+A、Ctrl+C，再点「导入 B 站结果」。")
        else:
            self.note.config(text="复制视频地址，粘贴到输入框后回车播放")

    def submit(self):
        q = self.entry.get().strip()
        if not q: return
        if online(q):
            self.version["search"] += 1
            self.show([(q,q)])
            self.play(q,q)
        else:
            self.show([])
            self.bili_query = self.site.current()==0
            self.note.config(text="正在搜索…")
            direct = self.direct.get()
            self.lyrics.lookup(q,for_current=False)
            query = SITES[self.site.get()]+"15:"+q
            self.run("search",lambda:extract(query,True,direct),lambda rows:self.show(rows,q))

    def show(self,rows,query=""):
        self.result_query = query
        self.web_button.configure(bg=PANEL,fg=TEXT)
        if rows:
            self.empty.place_forget()
            self.preview.pack(before=self.subtitle_row,fill="x")
        else:
            self.preview.pack_forget()
            self.empty.place(relx=.5,rely=.5,anchor="center")
        self.rows = rows
        self.list.reset()
        for i,(name,_) in enumerate(rows,1):
            self.list.append(i-1,name)
        if rows:
            self.list.selection_set(0)
            self.list.activate(0)
            self.list.yview_moveto(0)
        self.preview_title()
        self.note.config(text=f"共 {len(rows)} 项   ·   单击查看完整标题，双击播放")

    def preview_title(self,event=None):
        selected = self.list.curselection()
        self.preview.configure(state="normal")
        self.preview.delete("1.0","end")
        if selected:
            name = self.rows[selected[0]][0]
            self.preview.configure(height=2 if len(name)>44 else 1)
            self.preview.insert("1.0",name)
        self.preview.yview_moveto(0)
        self.preview.configure(state="disabled")

    def local(self):
        files = filedialog.askopenfilenames(filetypes=[("音频","*.mp3 *.wav *.flac *.m4a *.ogg *.opus *.aac *.wma"),("全部","*.*")])
        if files:
            self.version["search"] += 1
            self.show([(Path(f).name,f) for f in files])
            self.list.selection_set(0)
            self.choose()

    def choose(self,event=None):
        if self.list.curselection():
            self.play(*self.rows[self.list.curselection()[0]],self.result_query)

    def play(self,name,url,query="",advancing=False):
        self.stop(keep_monitor=self.media is None)
        self.play_query = query
        self.manual_cues = False
        pl = self.playlist
        if not advancing: pl.failed.clear()
        pl.current = url
        pl.refresh(next((i for i,row in enumerate(pl.items) if row[1]==url),None))
        self.title.config(text="正在加载  ·  "+name)
        direct = self.direct.get()
        def prepare():
            tracks = []
            if online(url):
                try:
                    data = extract(url,direct=direct,caption_tracks=tracks)
                except yt_dlp.utils.DownloadError as exc:
                    if "subtitle" not in str(exc).lower():
                        raise
                    data = extract(url,direct=direct)
                return data, lambda:captions.fetch(tracks,direct) if tracks else None
            return (name,url,{}), lambda:captions.sidecar(url)
        self.run("play",prepare,self.start)

    def start(self,data):
        (name,url,opts),loader = data
        self.media = Audio(url,opts,self.volume.get())
        self.pause.kind="pause"
        self.pause.draw()
        if self.rows==[(self.playlist.current,self.playlist.current)]:
            self.show([(name,self.playlist.current)])
        self.title.config(text=name)
        if self.pending_path:
            pending,self.pending_path = self.pending_path,None
            if self.use_path(pending,True): return
        path = self.lyrics.files.get(self.play_query)
        if not path:
            path = lyrics.match_local(self.play_query or (name if online(url) else Path(name).stem))
        if path and self.use_path(path): return
        self.sub_status.config(text="正在查找字幕…")
        self.run("captions",loader,self.set_captions)

    def auto_lyrics(self,keyword,path):
        if self.media and keyword==self.play_query and not self.manual_cues:
            self.use_path(path)

    def use_path(self,path,manual=False):
        try:
            cues = captions.read_file(path)
        except (OSError,ValueError):
            self.sub_status.config(text="无法读取字幕，请检查时间轴")
            return False
        if not self.media:
            self.pending_path = path
            self.sub_status.config(text="下次播放加载 "+path.name)
            return True
        self.manual_cues = manual
        self.version["captions"] += 1
        if manual: self.visible.set(True)
        self.set_captions(cues)
        self.sub_status.config(text="已加载 "+path.name)
        return True

    def load_captions(self):
        w = tk.Toplevel(self.root)
        w.title("本地歌词 · LRC / SRT / VTT")
        w.geometry("600x400")
        w.configure(bg=BG,padx=15,pady=12)
        files = list(lyrics.library_files())
        bottom = tk.Frame(w,bg=BG)
        bottom.pack(side="bottom",fill="x",pady=8)
        scroll = ttk.Scrollbar(w)
        scroll.pack(side="right",fill="y")
        box = tk.Listbox(w,bg=PANEL,fg=TEXT,selectbackground=ACCENT,selectforeground=BG,
                         exportselection=False,yscrollcommand=scroll.set)
        box.pack(fill="both",expand=True)
        scroll.configure(command=box.yview)
        for f in files:
            box.insert("end",f"  {f.parent.name}   ·   {f.name}")
        if files: box.selection_set(0)
        else: box.insert("end","目录为空，点击「浏览其他文件」选择字幕")
        def choose(event=None):
            if files and box.curselection() and self.use_path(files[box.curselection()[0]],True):
                w.destroy()
        def browse():
            path = filedialog.askopenfilename(parent=w,initialdir=lyrics.LIBRARY/"LRC",
                    filetypes=[("同步字幕","*.lrc *.srt *.vtt")])
            if path and self.use_path(Path(path),True): w.destroy()
        box.bind("<Double-1>",choose)
        box.bind("<Return>",choose)
        ttk.Button(bottom,text="加载选中歌词",command=choose).pack(side="left")
        ttk.Button(bottom,text="浏览其他文件",command=browse).pack(side="right")

    def set_captions(self,cues):
        self.cues = cues
        self.sub_status.config(text="同步字幕" if cues else "未找到可用字幕，可手动加载")
        self.render_caption()

    def render_caption(self):
        radius = self.line_count.current() if self.visible.get() else 0
        if self.cues and self.visible.get():
            if not self.caption_panel.winfo_manager():
                self.caption_panel.pack(after=self.subtitle_row,fill="x")
        else:
            self.caption_panel.pack_forget()
        if getattr(self,"shown_radius",None)!=radius:
            self.shown_radius = radius
            for i,item in enumerate(self.lines):
                if abs(i-3)<=radius:
                    item.grid()
                else:
                    item.grid_remove()
            self.root.minsize(1040,670+max(0,radius-1)*52)
        values = [""]*7
        if self.cues and self.media and self.visible.get():
            values[3-radius:4+radius] = self.cues.window(self.position(),radius)
        for item,text in zip(self.lines,values):
            if item["text"]!=text:
                item.configure(text=text)

    def position(self):
        return self.media.position()

    def refresh_mics(self):
        self.mic_names = [None] + karaoke.microphones()
        self.output_names = [None] + karaoke.devices(0)
        default_in = karaoke.default_name(1)
        default_out = karaoke.default_name(0)
        # For split headsets, prefer the matching media output.
        if b" - Chat" in default_in and b" - Chat" in default_out:
            device = default_out.rsplit(b"(",1)[-1].split(b" - Chat")[0]
            if device and device in default_in:
                default_out = next((n for n in self.output_names[1:] if device+b" - Game" in n),default_out)
        for combo,names,preferred in ((self.devices,self.mic_names,default_in),
                                      (self.outputs,self.output_names,default_out)):
            current = combo.get()
            labels = ["系统默认"] + [n.decode("utf8","replace") for n in names[1:]]
            combo.configure(values=labels)
            index = names.index(preferred) if preferred in names else 0
            combo.current(labels.index(current) if current in labels else index)

    def mix(self,value):
        if self.monitor:
            self.monitor.boost = karaoke.AUTO_LIMIT if self.boost.get() else 1.
            self.monitor.volume = self.voice.get()
            self.monitor.wet = self.reverb.get()

    def mic_off(self):
        if self.monitor:
            self.monitor.close()
            self.monitor = None
        self.mic_button.config(text="开启耳返",bg=PANEL,fg=TEXT)
        self.devices.configure(state="readonly")
        self.outputs.configure(state="readonly")
        self.out_meter.configure(value=0)
        self.meter.configure(value=0)
        self.mic_status.config(text="请先戴好耳机，再开启耳返",fg=MUTED)

    def toggle_mic(self):
        if self.monitor:
            self.mic_off()
            return
        try:
            name = self.mic_names[self.devices.current()]
            self.monitor = karaoke.Monitor(name,self.voice.get(),self.reverb.get(),
                                           self.output_names[self.outputs.current()],
                                           karaoke.AUTO_LIMIT if self.boost.get() else 1.)
        except Exception as exc:
            self.mic_status.config(text="耳返未开启，请检查设备",fg=ACCENT)
            self.note.config(text=str(exc))
            return
        self.mic_button.config(text="关闭耳返",bg=ACCENT,fg=BG)
        self.devices.configure(state="disabled")
        self.outputs.configure(state="disabled")
        self.mic_status.config(text="● 麦克风已开启",fg=ACCENT)

    def adjust(self,value):
        if self.media: self.media.volume = float(value)

    def jump(self,event):
        self.drag = False
        if self.media and self.media.duration:
            self.media.seek(self.seek.get())

    def toggle(self):
        if not self.media:
            if self.list.curselection(): self.choose()
            elif self.playlist.items: self.playlist.choose()
            else: self.local()
            return
        if self.media:
            self.mic_off()
            self.media.toggle_pause()
            self.pause.kind="play" if self.media.paused else "pause"
            self.pause.draw()

    def stop(self,keep_monitor=False):
        if not keep_monitor:
            self.mic_off()
        self.playlist.current = None
        self.playlist.refresh()
        self.play_query = ""
        self.version["play"] += 1
        self.version["captions"] += 1
        self.cues = None
        self.render_caption()
        self.sub_status.config(text="支持 LRC、SRT、VTT")
        if self.media:
            self.media.close_player()
            self.media = None
        self.pause.kind="play"
        self.pause.draw()
        self.title.config(text="已停止")
        self.seek.set(0)
        self.time.config(text="00:00 / 00:00")

    def close(self):
        self.stop()
        self.root.destroy()

    def tick(self):
        try:
            while not self.jobs.empty():
                key,token,done,value = self.jobs.get()
                if token != self.version[key]: continue
                if key=="lyrics":
                    done(value)
                    continue
                if isinstance(value,Exception):
                    if key=="captions":
                        self.set_captions(None)
                        continue
                    if key=="play": self.playlist.step(automatic=True,failed=True)
                    if key=="search":
                        self.web_button.configure(bg=ACCENT,fg=BG)
                    self.note.config(text=explain_error(value,key=="search" and self.bili_query))
                else: done(value)
            if self.monitor:
                if self.monitor.error:
                    error = self.monitor.error
                    self.mic_off()
                    self.note.config(text=error)
                else:
                    self.meter.configure(value=self.monitor.fx.level**.5)
                    self.out_meter.configure(value=self.monitor.fx.output_level**.5)
                    if self.monitor.volume == 0:
                        self.mic_status.config(text="人声音量为零，请调高")
                    elif self.monitor.fx.level < .001:
                        self.mic_status.config(text="● 耳返已开，等待声音")
                    else:
                        self.mic_status.config(text=f"● 耳返中  ·  增益 {self.monitor.fx.gain:.1f} 倍")
            if self.media:
                if self.media.error:
                    self.note.config(text=self.media.error)
                    self.playlist.step(automatic=True,failed=True)
                elif self.media.finished():
                    self.playlist.step(automatic=True)
                else:
                    duration = self.media.duration or 0
                    pos = self.position()
                    self.render_caption()
                    self.time.config(text=clock(pos)+" / "+clock(duration))
                    if not self.drag:
                        self.seek.limit=duration or 1
                        self.seek.set(pos if duration else 0)
        except Exception as exc:
            self.stop()
            self.note.config(text=str(exc))
        self.root.after(150,self.tick)

def main():
    root = tk.Tk()
    Player(root)
    root.mainloop()


if __name__=="__main__":
    main()
