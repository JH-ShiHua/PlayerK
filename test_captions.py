from player import captions, yt_dlp
from unittest.mock import patch
from io import BytesIO

def test_captions():
    srt = "1\n00:00:01,200 --> 00:00:03,400\n测试说明\n第二行\n\n"
    vtt = "WEBVTT\n\n00:01.000 --> 00:02.000 align:start\n<b>示例</b> &amp; 字幕\n"
    info = {"subtitles":{"danmaku":[{"ext":"xml"}],"en":[{"ext":"vtt","url":"https://example.org/demo.vtt"}],
                         "zh-Hans":[{"ext":"srt","data":srt}]}}
    choices = captions.tracks(info)
    assert len(choices)==2
    c = captions.fetch(choices, True)
    assert c.at(1.1)=="" and c.at(1.2)=="测试说明 第二行" and c.at(3.4)==""
    with patch.object(yt_dlp.YoutubeDL,"urlopen",return_value=BytesIO(vtt.encode())):
        c = captions.fetch(choices[1:],True)
        assert c.at(1.5)=="示例 & 字幕" and c.at(2)==""
    c = captions.Captions("[offset:100]\n[00:01.00][00:04.00]重复提示\n[00:02.00]".encode("gb18030"))
    assert c.at(.95)==c.at(4)=="重复提示" and not c.at(3)

if __name__=="__main__":
    test_captions()
