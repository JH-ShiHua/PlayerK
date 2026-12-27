from unittest.mock import patch
from player import BilibiliBaseIE, extract, Player, tk

def test_titles():
    url = "https://www.bilibili.com/video/BV1234567890"
    long_title = "中文长标题" * 30
    response = {"data":{"result":[
        {"aid":1,"arcurl":url,"title":'山间<em class="keyword">雨声</em> &amp; 鸟鸣'},
        {"aid":2,"arcurl":url+"2","title":long_title}]}}
    with patch.object(BilibiliBaseIE, "_sign_wbi", return_value={}), patch.object(BilibiliBaseIE, "_download_json", return_value=response):
        rows = extract("bilisearch2:雨声", True)
    assert rows == [("山间雨声 & 鸟鸣",url),(long_title,url+"2")], rows
    root = tk.Tk()
    root.attributes("-alpha",0)
    p = Player(root)
    root.update()
    p.show(rows)
    root.update()
    assert rows[0][0] in p.list.get(0)
    assert p.preview.get("1.0","end-1c") == rows[0][0]
    p.list.selection_clear(0,"end")
    p.list.selection_set(1)
    p.list.event_generate("<<ListboxSelect>>")
    assert p.preview.get("1.0","end-1c") == long_title
    p.show([])
    assert not p.preview.get("1.0","end-1c")
    html = """<a href="//www.bilibili.com/video/BV1234567890?x=1">01:23</a>
    <a href="https://www.bilibili.com/video/BV1234567890/">
    <h3 title="雨声 &amp; 海浪"><em>雨声</em></h3></a>
    <a href="https://example.com/video/BV1234567890">忽略</a>
    <a href="/video/BV1234567891">第二项</a>"""
    with patch("player.clipboard_html",return_value=html):
        p.import_bili()
    assert p.rows == [("雨声 & 海浪",url),("第二项",url[:-1]+"1")]
    p.bili_query = True
    p.jobs.put(("search",p.version["search"],p.show,ValueError("HTTP Error 412")))
    p.tick()
    assert "导入 B 站结果" in p.note["text"]
    p.close()

if __name__ == "__main__":
    test_titles()
