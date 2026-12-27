"""Timed text for local sidecars and video caption tracks."""
from bisect import bisect_right
from html import unescape
from pathlib import Path
import re

LIMIT = 4 * 1024 * 1024
STAMP = r"(?:\d+:)?\d+:\d{2}(?:[.,]\d+)?"
RANGE = re.compile(rf"^({STAMP})\s*-->\s*({STAMP})")
TAG = re.compile(rf"\[({STAMP})\]")


def seconds(stamp):
    total = 0
    for part in stamp.replace(",", ".").split(":"):
        total = total * 60 + float(part)
    return total


class Captions:
    def __init__(self, text):
        if isinstance(text, bytes):
            if text.startswith((b"\xff\xfe", b"\xfe\xff")):
                text = text.decode("utf-16")
            else:
                try:
                    text = text.decode("utf-8-sig")
                except UnicodeError:
                    text = text.decode("gb18030")
        cues = []
        stamps = {}
        offset = 0
        start = end = None
        body = []
        for line in text.lstrip("\ufeff").splitlines() + [""]:
            line = line.strip()
            match = RANGE.match(line)
            if match or not line:
                if start is not None and end > start:
                    value = unescape(re.sub(r"<[^>]+>", "", " ".join(body))).strip()
                    if value:
                        cues.append((start, end, value))
                start = None
                body = []
                if match:
                    start, end = map(seconds, match.groups())
            elif start is not None:
                body.append(line)
            elif change := re.match(r"\[offset:([+-]?\d+)\]", line, re.I):
                offset = int(change[1]) / 1000
            elif line.startswith("["):
                content = TAG.sub("", line).strip()
                for stamp in TAG.findall(line):
                    stamps.setdefault(seconds(stamp), []).append(content)
        if not cues:
            times = sorted(stamps)
            for t, until in zip(times, times[1:] + [float("inf")]):
                cues.append((t-offset, until-offset, "  ".join(stamps[t])))
        if not cues:
            raise ValueError("未找到时间轴")
        self.cues = sorted(cues)
        self.starts = [c[0] for c in self.cues]

    def window(self, position, radius):
        i = bisect_right(self.starts,position)-1
        center = self.at(position)
        before = i-1 if center else i
        prev = []
        while before>=0 and len(prev)<radius:
            if self.cues[before][2]:
                prev.append(self.cues[before][2])
            before -= 1
        following = []
        j = i+1
        while j<len(self.cues) and len(following)<radius:
            if self.cues[j][2]:
                following.append(self.cues[j][2])
            j += 1
        return [""]*(radius-len(prev)) + prev[::-1] + [center] + following + [""]*(radius-len(following))

    def at(self, position):
        i = bisect_right(self.starts, position) - 1
        if i < 0:
            return ""
        _, end, text = self.cues[i]
        return text if position < end else ""


def read_file(path):
    with Path(path).open("rb") as f:
        data = f.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError("字幕超过 4 MB")
    return Captions(data)


def sidecar(path):
    for ext in (".lrc", ".srt", ".vtt"):
        candidate = Path(path).with_suffix(ext)
        if candidate.is_file():
            try:
                return read_file(candidate)
            except (OSError, ValueError):
                continue


def tracks(info):
    choices = []
    for auto, key in enumerate(("subtitles", "automatic_captions")):
        for lang, formats in (info.get(key) or {}).items():
            lang = lang.lower().removeprefix("ai-")
            priority = 0 if lang.startswith(("zh", "cmn")) else 1 if lang.startswith("en") else 2
            for track in formats or []:
                if track.get("ext") in ("vtt", "srt", "lrc"):
                    choices.append((priority, auto, track))
                    break
    return [t for _, _, t in sorted(choices, key=lambda item: item[:2])]


def fetch(choices, direct):
    import yt_dlp
    opts = dict(quiet=True, socket_timeout=6)
    if direct:
        opts["proxy"] = ""
    with yt_dlp.YoutubeDL(opts) as y:
        for track in choices[:3]:
            try:
                data = track.get("data")
                if not data and track.get("url", "").startswith(("https://","http://")):
                    with y.urlopen(track["url"]) as response:
                        data = response.read(LIMIT+1)
                if data and len(data) <= LIMIT:
                    return Captions(data)
            except Exception:
                continue
