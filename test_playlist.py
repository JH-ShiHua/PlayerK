import os
os.environ["SDL_AUDIODRIVER"]="dummy"
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import wave,time
from player import Player,tk,lyrics

def wait(root, condition, timeout=4):
    until=time.monotonic()+timeout
    while time.monotonic()<until:
        root.update()
        if condition(): return
        time.sleep(.015)
    raise AssertionError("timeout")

def test_playlist():
    with TemporaryDirectory() as d, patch.object(lyrics,"LIBRARY",Path(d)):
        root=tk.Tk()
        root.attributes("-alpha",0)
        p=Player(root)
        root.update()
        pl=p.playlist
        assert pl.box.winfo_ismapped()
        rows=[]
        for name in ("样例甲","样例乙","样例丙"):
            path=Path(d)/(name+".wav")
            with wave.open(str(path),"wb") as w:
                w.setparams((2,2,48000,0,"NONE",""))
                w.writeframes(bytes(96000))
            rows.append((path.name,str(path)))
        track=dict(trackName="样例甲",syncedLyrics="[00:00.00]測試甲")
        first=lyrics.cache_first([{},track])
        assert first==lyrics.cache_first([track])
        assert first.parent.name=="LRC"
        srt=lyrics.cache_first([dict(trackName="样例乙",srtLyrics="1\n00:00:00,000 --> 00:00:01,000\n測試乙")])
        vtt=lyrics.cache_first([dict(trackName="样例丙",vttLyrics="WEBVTT\n\n00:00.000 --> 00:01.000\n測試丙")])
        assert srt.parent.name=="SRT" and vtt.parent.name=="VTT"
        assert len(list(lyrics.library_files()))==3
        p.load_captions()
        root.update()
        win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
        box=next(w for w in win.winfo_children() if isinstance(w,tk.Listbox))
        assert box.size()==3
        win.destroy()
        p.show(rows)
        p.list.selection_set(0,2)
        pl.add()
        pl.add()
        assert len(pl.items)==3
        pl.refresh(2)
        pl.top()
        assert pl.items[0][1]==rows[2][1]
        pl.choose()
        for i in (2,0,1):
            wait(root,lambda:pl.current==rows[i][1] and p.cues)
            assert p.cues.at(0)=="测试"+"甲乙丙"[i]
        wait(root,lambda:pl.current is None)
        pl.mode.current(1)
        pl.current=rows[1][1]
        pl.step(automatic=True)
        assert pl.current==rows[2][1]
        pl.mode.current(2)
        pl.step(automatic=True)
        assert pl.current==rows[2][1]
        pl.mode.current(3)
        pl.step(automatic=True)
        assert pl.current!=rows[2][1]
        wait(root,lambda:p.media)
        p.stop()
        assert p.use_path(first,True)
        p.play(*rows[1],"其他")
        wait(root,lambda:p.cues)
        assert p.cues.at(0)=="测试甲"
        p.auto_lyrics("其他",srt)
        assert p.cues.at(0)=="测试甲"
        p.close()

if __name__=="__main__":
    test_playlist()
