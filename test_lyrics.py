from tempfile import TemporaryDirectory
from unittest.mock import Mock,patch
from player import Player,tk,lyrics,captions
import time

def test_lyrics():
    raw = "[00:00.00]測試一\n[00:01.20]測試二\n[00:02.50]測試三"
    row = dict(trackName="範例",artistName="測試",duration=5,syncedLyrics=raw)
    rows = [row,row,dict(trackName="備用",srtLyrics="1\n00:00:00,000 --> 00:00:01,000\n測試\n"),dict(hasPlain=True)]
    with TemporaryDirectory() as folder:
        lrc = lyrics.save(rows,folder,"lrc")
        assert [x.suffix for x in lrc]==[".lrc",".lrc",".srt"]
        assert lrc[0]!=lrc[1]
        srt = lyrics.save(rows,folder,"srt")
        assert len(srt)==3 and all(x.suffix==".srt" for x in srt)
        for path in (lrc[0],srt[0]):
            assert captions.read_file(path).window(2,1)==["测试一","测试二","测试三"]
        assert captions.read_file(srt[0]).at(5)==""
    root = tk.Tk()
    root.attributes("-alpha",0)
    app = Player(root)
    root.geometry("720x650")
    with TemporaryDirectory() as cache,patch("lyrics.LIBRARY",lyrics.Path(cache)),patch("lyrics.search",return_value=rows) as lookup,patch("player.extract",return_value=[]):
        app.entry.insert(0,"测试")
        app.submit()
        for i in range(30):
            root.update()
            if app.lyrics.results: break
            time.sleep(.02)
        lookup.assert_called_once_with("测试",True)
    app.lyrics.open()
    app.lyrics.window.attributes("-alpha",0)
    t=app.lyrics.table
    t.selection_set("0","1")
    assert len(app.lyrics.selected())==2
    t.selection_set("0")
    app.media=Mock(paused=True,duration=5,error=None)
    app.media.finished.return_value=False
    app.media.position.return_value=1.8
    app.lyrics.apply()
    for n in (3,2,1,0):
        app.line_count.current(n)
        app.render_caption()
        root.update()
        assert app.reverb.winfo_ismapped()
        assert len(app.caption_panel.grid_slaves())==n*2+1
        assert app.caption["text"]=="测试二"
    app.stop()
    assert not any(item["text"] for item in app.lines)
    app.close()

if __name__=="__main__":
    test_lyrics()
