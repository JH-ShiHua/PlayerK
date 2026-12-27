import os
os.environ["SDL_AUDIODRIVER"] = "dummy"
import time
from unittest.mock import Mock
from player import Player, tk, karaoke
from karaoke import Vocal, SIZE, Monitor

def test_effect():
    quiet = bytes([100,0,156,255])*(SIZE//4)
    normal,boosted = Vocal(),Vocal()
    for i in range(180):
        normal.process(quiet,.6,0)
        boosted.process(quiet,.6,0,4)
    assert boosted.output_level > normal.output_level*3.8
    weak, strong = Vocal(), Vocal()
    for i in range(220):
        a = weak.process(karaoke.audioop.mul(quiet,2,2),.6,0,karaoke.AUTO_LIMIT)
        b = strong.process(karaoke.audioop.mul(quiet,2,60),.6,0,karaoke.AUTO_LIMIT)
    ratio = karaoke.audioop.rms(a,2)/karaoke.audioop.rms(b,2)
    assert .96 < ratio < 1.04, ratio
    assert strong.gain < 1 < weak.gain
    print("30:1 input, output ratio",ratio)
    burst = weak.process(karaoke.audioop.mul(quiet,2,300),1,0,karaoke.AUTO_LIMIT)
    assert karaoke.audioop.max(burst,2) <= 13501
    silence = bytes(SIZE)
    for i in range(300):
        weak.process(silence,1,0,karaoke.AUTO_LIMIT)
    assert weak.gain <= 1.01
    pulse = bytes([0x10,0x27]) + silence[2:]
    dry,wet = Vocal(),Vocal()
    assert dry.process(pulse,1,0) == wet.process(pulse,1,1)
    tails = []
    for n in range(200):
        straight = dry.process(silence,1,0)
        echo = wet.process(silence,1,1)
        tails.append(karaoke.audioop.max(echo,2))
        if n>8:
            assert karaoke.audioop.max(straight,2)<200
    assert max(tails[6:40])>1000 and tails[-1]<100
    assert wet.process(pulse,0,1)==bytes(SIZE*2)

def test_monitor():
    root = tk.Tk()
    root.attributes("-alpha",0)
    app = Player(root)
    root.geometry("720x650")
    root.update()
    assert app.reverb.winfo_ismapped() and app.list.winfo_height()>15
    app.toggle_mic()
    assert app.monitor
    app.toggle_mic()
    assert not app.monitor
    # SDL's dummy driver only permits one output. Use it for monitoring.
    app.media = Mock(paused=False)
    for action in (app.toggle_mic,app.toggle,app.stop):
        app.toggle_mic()
        monitor = app.monitor
        assert monitor,app.note["text"]
        app.voice.set(.61)
        app.reverb.set(.25)
        time.sleep(.18)
        assert monitor.worker.is_alive() and not monitor.error,monitor.error
        assert monitor.fx.low is not None
        assert monitor.wet==.25 and monitor.volume==.61
        action()
        assert not app.monitor and not monitor.worker.is_alive()
        assert not monitor.input and not monitor.output
    app.close()

if __name__=="__main__":
    test_effect()
    test_monitor()
