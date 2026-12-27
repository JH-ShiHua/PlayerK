"""Local microphone monitoring using the SDL audio devices bundled with PlayerK."""
import audioop
import ctypes as c
import threading
from audio_engine import sdl, Spec

HZ = 48000
BLOCK = 256
SIZE = BLOCK * 2
AUTO_LIMIT = 16.0
sdl.SDL_GetAudioDeviceName.restype = c.c_char_p
sdl.SDL_OpenAudioDevice.argtypes = [c.c_char_p,c.c_int,c.POINTER(Spec),c.POINTER(Spec),c.c_int]


def devices(capture):
    if sdl.SDL_InitSubSystem(16):
        return []
    return [name for i in range(sdl.SDL_GetNumAudioDevices(capture))
            if (name := sdl.SDL_GetAudioDeviceName(i,capture))]


def microphones():
    return devices(1)


def default_name(capture):
    name = c.c_char_p()
    spec = Spec()
    if not hasattr(sdl,"SDL_GetDefaultAudioInfo") or sdl.SDL_GetDefaultAudioInfo(c.byref(name),c.byref(spec),capture):
        return b""
    try:
        return name.value or b""
    finally:
        sdl.SDL_free(name)


class Delay:
    def __init__(self, frames, feedback):
        self.buf = bytes(frames * 2)
        self.feedback = feedback

    def process(self, block):
        delayed = self.buf[:len(block)]
        self.buf = self.buf[len(block):] + audioop.add(block,audioop.mul(delayed,2,self.feedback),2)
        return delayed


class Vocal:
    def __init__(self):
        self.taps = [Delay(n,g) for n,g in ((1423,.71),(1613,.69),(1867,.66),(2081,.63))]
        self.echo = Delay(6571,.28)
        self.low = self.tone = None
        self.level = 0
        self.gain = 1.
        self.envelope = 0.
        self.output_level = 0

    def process(self, pcm, volume, wet, boost=1.):
        # Remove low-frequency rumble, then tame peaks before the delay network.
        bass,self.low = audioop.ratecv(pcm,2,1,HZ,HZ,self.low,1,89)
        dry = audioop.add(pcm,audioop.mul(bass,2,-1),2)
        peak = audioop.max(dry,2)
        self.level = max(peak/32768, self.level*.94)
        # Track voiced energy quickly on attack, slowly between syllables.
        rms = audioop.rms(dry,2)
        self.envelope = max(rms, self.envelope*.992)
        if boost <= 1:
            target = 1.
        elif rms < 40:
            # Do not turn pauses into amplified room noise.
            target = min(1., self.gain)
        else:
            target = min(boost, 2900 / self.envelope)
            if rms < 90:
                target = min(target, 1 + (boost-1)*(rms-40)/50)
        speed = .12 if target < self.gain else .025
        self.gain = min(self.gain+(target-self.gain)*speed,13500/max(1,peak),boost)
        dry = audioop.mul(dry,2,self.gain)
        tone,self.tone = audioop.ratecv(dry,2,1,HZ,HZ,self.tone,1,2)
        feed = audioop.mul(tone,2,.32)
        a,b,d,e = (tap.process(feed) for tap in self.taps)
        early = self.echo.process(feed)
        channels = []
        for x,y in ((a,d),(b,e)):
            tail = audioop.add(audioop.add(x,y,2),early,2)
            channels.append(audioop.mul(audioop.add(dry,audioop.mul(tail,2,wet),2),2,volume))
        result = audioop.add(audioop.tostereo(channels[0],2,1,0),
                           audioop.tostereo(channels[1],2,0,1),2)


        self.output_level = max(audioop.max(result,2)/32768,self.output_level*.95)
        return result


class Monitor:
    def __init__(self, name, volume, wet, output=None, boost=1.):
        self.boost = boost
        self.volume,self.wet = volume,wet
        self.fx = Vocal()
        self.error = None
        self.cancel = threading.Event()
        self.input = self.output = 0
        self.worker = None
        if sdl.SDL_InitSubSystem(16):
            raise RuntimeError("音频设备初始化失败")
        try:
            self.output = self.open_device(output,0,2)
            self.input = self.open_device(name,1,1)
            self.worker = threading.Thread(target=self.loop,daemon=True)
            self.worker.start()
        except Exception:
            self.close()
            raise

    @staticmethod
    def open_device(name,capture,channels):
        spec = Spec(HZ,0x8010,channels,0,BLOCK)
        dev = sdl.SDL_OpenAudioDevice(name,capture,c.byref(spec),None,0)
        if not dev:
            raise RuntimeError("无法打开麦克风，请检查设备和系统录音权限" if capture else "无法打开耳返输出，请检查默认播放设备")
        return dev

    def loop(self):
        buf = c.create_string_buffer(SIZE)
        sdl.SDL_PauseAudioDevice(self.input,0)
        sdl.SDL_PauseAudioDevice(self.output,0)
        idle = 0
        previous = 0
        pending = 0
        try:
            while not self.cancel.is_set():
                if any(sdl.SDL_GetAudioDeviceStatus(dev)!=1 for dev in (self.input,self.output)):
                    raise RuntimeError("音频设备已断开")
                queued = sdl.SDL_GetQueuedAudioSize(self.input)
                if queued < SIZE:
                    if self.cancel.wait(.002): break
                    idle += 1
                    if idle > 900: raise RuntimeError("麦克风无响应，请检查设备和录音权限")
                    continue
                idle = 0
                # Discard stale input after a scheduling stall instead of accumulating latency.
                if queued > SIZE*12:
                    sdl.SDL_ClearQueuedAudio(self.input)
                    continue
                if sdl.SDL_DequeueAudio(self.input,buf,SIZE)!=SIZE: continue
                data = self.fx.process(buf.raw,self.volume,self.wet,self.boost)
                remaining = sdl.SDL_GetQueuedAudioSize(self.output)
                pending = pending+1 if remaining >= previous else 0
                if pending > 10:
                    raise RuntimeError("耳返设备未输出声音，请切换耳返输出")
                if remaining>SIZE*16:
                    sdl.SDL_ClearQueuedAudio(self.output)
                    remaining = 0
                previous = remaining + len(data)
                if sdl.SDL_QueueAudio(self.output,data,len(data)):
                    raise RuntimeError("耳返输出失败")
        except Exception as exc:
            self.error = str(exc)

    def close(self):
        self.cancel.set()
        if self.worker and self.worker.is_alive():
            self.worker.join()
        for dev in (self.input,self.output):
            if dev: sdl.SDL_CloseAudioDevice(dev)
        self.input = self.output = 0
