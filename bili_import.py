"""Read only the HTML selection explicitly copied from a Bilibili results page."""
import ctypes as c
import re
from html.parser import HTMLParser
from urllib.parse import urljoin, urlsplit


def clipboard_html():
    user = c.WinDLL("user32")
    kernel = c.WinDLL("kernel32")
    user.GetClipboardData.restype = c.c_void_p
    kernel.GlobalLock.argtypes = [c.c_void_p]
    kernel.GlobalLock.restype = c.c_void_p
    kernel.GlobalUnlock.argtypes = [c.c_void_p]
    kernel.GlobalSize.argtypes = [c.c_void_p]
    kernel.GlobalSize.restype = c.c_size_t
    fmt = user.RegisterClipboardFormatW("HTML Format")
    if not fmt or not user.OpenClipboard(None):
        raise ValueError("剪贴板正忙，请重新点击导入")
    try:
        handle = user.GetClipboardData(fmt)
        if not handle:
            raise ValueError("请在 B 站搜索结果页按 Ctrl+A、Ctrl+C 后导入")
        size = kernel.GlobalSize(handle)
        if size > 16 * 1024 * 1024:
            raise ValueError("复制内容过大，请只选择部分视频")
        ptr = kernel.GlobalLock(handle)
        if not ptr:
            raise ValueError("无法读取网页，请重新复制")
        try:
            data = c.string_at(ptr, size)
        finally:
            kernel.GlobalUnlock(handle)
    finally:
        user.CloseClipboard()
    return data.decode("utf-8", "replace")


class Cards(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items = {}
        self.link = None

    def handle_starttag(self, tag, attrs):
        attr = dict(attrs)
        if tag == "a":
            self.link = None
            url = urlsplit(urljoin("https://www.bilibili.com/", attr.get("href") or ""))
            match = re.fullmatch(r"/video/(BV[A-Za-z0-9]{10}|av[0-9]+)/?",url.path)
            if match and url.hostname in ("www.bilibili.com","bilibili.com","m.bilibili.com"):
                self.link = "https://www.bilibili.com/video/" + match[1]
                self.items.setdefault(self.link, (0, ""))
                self.title = ""
                self.parts = []
        if self.link and tag in ("a","h3","h2","img"):
            self.title = attr.get("title") or self.title or attr.get("alt") or ""

    def handle_data(self, text):
        if self.link:
            self.parts.append(text)

    def handle_endtag(self, tag):
        if tag == "a" and self.link:
            title = " ".join((self.title or "".join(self.parts)).split())
            rank = 2 if self.title else 1
            if title and rank >= self.items[self.link][0]:
                self.items[self.link] = (rank,title)
            self.link = None


def parse_cards(html):
    parser = Cards()
    parser.feed(html)
    parser.close()
    return [(name,link) for link,(_,name) in parser.items.items() if name]
