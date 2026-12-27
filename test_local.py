import os, tempfile, wave, time
os.environ["SDL_AUDIODRIVER"] = "dummy"
from player import Player,tk,Path
with tempfile.TemporaryDirectory() as folder:
    file = str(Path(folder)/"测试.wav")
    with wave.open(file,"wb") as w:
        w.setparams((2,2,44100,0,"NONE",""))
        w.writeframes(bytes(44100*16))
    root=tk.Tk()
    root.withdraw()
    p=Player(root)
    def pump(sec):
        until=time.monotonic()+sec
        while time.monotonic()<until:
            root.update()
            time.sleep(.02)
        print(p.title["text"],p.note["text"],p.time["text"])
    Path(file).with_suffix(".lrc").write_text("[00:00.00]第一段声响\n[00:03.00]第二段声响",encoding="utf8")
    p.play("测试",file)
    pump(1.5)
    assert p.media and p.position()>0
    p.toggle()
    assert p.media.paused
    assert p.caption["text"] == "第一段声响"
    p.visible.set(False)
    p.render_caption()
    assert not p.caption["text"]
    p.visible.set(True)
    p.toggle()
    p.seek.set(3)
    p.jump(None)
    pump(.5)
    assert p.position()>2.5
    assert p.caption["text"] == "第二段声响"
    pump(2)
    assert not p.media and not p.caption["text"]
    p.close()



    from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
    from functools import partial
    from threading import Thread
    from player import extract,Audio
    Path(folder,"sample.wav").write_bytes(Path(file).read_bytes())
    with ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=folder)) as server:
        Thread(target=server.serve_forever,daemon=True).start()
        name,url,opts=extract(f"http://127.0.0.1:{server.server_port}/sample.wav",direct=True)
        a=Audio(url,opts,.5)
        time.sleep(1.5)
        print("HTTP",a.position(),a.error)
        assert a.position()>0
        a.close_player()
        server.shutdown()
