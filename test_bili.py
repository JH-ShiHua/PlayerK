import os,time
os.environ["SDL_AUDIODRIVER"]="dummy"
from player import extract,Audio
row=extract("bilisearch3:rain nature sounds",True,True)[0]
name,url,opts=extract(row[1],direct=True)
a=Audio(url,opts,.5)
try:
    for i in range(200):
        if a.error or a.position()>1: break
        time.sleep(.1)
    print(a.position(),a.duration,a.error)
    assert a.position()>1
finally:
    a.close_player()
