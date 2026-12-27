import ctypes as c
import subprocess
import threading
import os
from pathlib import Path

BASE = Path(__file__).resolve().parent / ".deps/share/ffpyplayer"
FF = BASE / "ffmpeg/bin/ffmpeg.exe"
sdl = c.CDLL(str(BASE / "sdl/bin/SDL2.dll"))
sdl.SDL_GetError.restype = c.c_char_p
RATE = 48000 * 4

class Spec(c.Structure):
    _fields_ = [("freq",c.c_int),("format",c.c_ushort),("channels",c.c_uint8),
                ("silence",c.c_uint8),("samples",c.c_ushort),("padding",c.c_ushort),
                ("size",c.c_uint),("callback",c.c_void_p),("userdata",c.c_void_p)]

class Audio:
    def __init__(self,url,opts,volume):
        self.url,self.opts,self.volume = url,opts,volume
        self.paused = False
        self.duration = 0
        self.error = None
        spec = Spec(48000,0x8010,2,0,1024)
        if sdl.SDL_InitSubSystem(16):
            raise RuntimeError(sdl.SDL_GetError().decode())
        self.dev = sdl.SDL_OpenAudioDevice(None,0,c.byref(spec),None,0)
        if not self.dev:
            raise RuntimeError(sdl.SDL_GetError().decode())
        self.proc = None
        self.lock = threading.Lock()
        sdl.SDL_PauseAudioDevice(self.dev,0)
        self.seek(0)

    def halt(self):
        with self.lock:
            proc,self.proc = self.proc,None
            if proc:
                proc.kill()
            sdl.SDL_ClearQueuedAudio(self.dev)

    def seek(self,pos):
        self.halt()
        self.offset,self.sent,self.done = pos,0,False
        cmd = [str(FF),"-nostdin","-hide_banner","-nostats"]
        for k,v in self.opts.items():
            if k != "direct" and v: cmd.extend(["-"+k,v])
        if pos: cmd.extend(["-ss",str(pos)])
        cmd.extend(["-i",self.url,"-vn","-ac","2","-ar","48000","-f","s16le","pipe:1"])
        env = os.environ.copy()
        if self.opts.get("direct"):
            for key in ("HTTP_PROXY","HTTPS_PROXY","ALL_PROXY"):
                env.pop(key,None)
        self.proc = subprocess.Popen(cmd,env=env,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
        for target in (self.logs,self.pump):
            threading.Thread(target=target,args=(self.proc,),daemon=True).start()

    def logs(self,proc):
        import re
        for line in proc.stderr:
            match = re.search(rb"Duration: (\d+):(\d+):([\d.]+)",line)
            if match and proc is self.proc:
                self.duration = int(match[1])*3600+int(match[2])*60+float(match[3])

    def pump(self,proc):
        import time
        while proc is self.proc:
            data = proc.stdout.read(4096)
            if not data:
                status = proc.wait()
                with self.lock:
                    if proc is self.proc:
                        self.error = "无法解码音频，请检查链接或网络" if status else None
                        self.done = True
                return
            while proc is self.proc:
                with self.lock:
                    if proc is not self.proc: return
                    if sdl.SDL_GetQueuedAudioSize(self.dev)<RATE//4:
                        buf = c.create_string_buffer(len(data))
                        sdl.SDL_MixAudioFormat(buf,data,0x8010,len(data),int(self.volume*128))
                        sdl.SDL_QueueAudio(self.dev,buf,len(data))
                        self.sent += len(data)
                        break
                time.sleep(.015)

    def finished(self):
        return self.done and not sdl.SDL_GetQueuedAudioSize(self.dev)

    def position(self):
        return self.offset+(self.sent-sdl.SDL_GetQueuedAudioSize(self.dev))/RATE

    def toggle_pause(self):
        self.paused = not self.paused
        sdl.SDL_PauseAudioDevice(self.dev,int(self.paused))

    def close_player(self):
        self.halt()
        sdl.SDL_CloseAudioDevice(self.dev)
