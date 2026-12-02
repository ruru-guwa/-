#!/usr/bin/env python3
"""ナイトモード（夜の画面）の「自動の上書き」を作り直す。

docs/css/style.css の中で、色を直接書いたところ（#fff や #eaf1ff など）は、
変数（--card など）を夜の色に変えるだけでは暗くならない。
そこで、明るい色を暗い色に置きかえた html.night 用のルールを、このプログラムで作る。

使い方：  python3 tools/night_css.py
  style.css の「ナイトモード（自動で作った部分）」の印のあいだを、作り直して書きかえる。
  見た目（style.css）を変えたら、もう一度これを動かす。

置きかえ方：
  背景  白・淡い色 → 暗い面（色みは少し残す）。濃い色・ふつうの色の面（ボタンなど）はそのまま
  文字  濃い文字 → 明るい文字。色のついた文字（赤・緑など）→ 明るくして読みやすく。白い文字はそのまま
  線    淡い線 → 暗い線
  影    黒っぽい影 → もっと濃く。淡い色の「厚み」の線 → 暗い色に
  赤    背景の var(--pri)・var(--red) → var(--pri-bg)（白い文字が読める濃い赤。文字の赤は明るい --pri のまま）
入れないもの：グラデーション、地図の中（地図は夜は全体を反転させる）、写真を大きく見る画面（.photo-show。昼も夜も黒）、
  「タクシーに見せる」「お店で見せる」の全画面（相手が読むので、夜も白のまま）、上海の印
"""
import colorsys
import re
import sys
from pathlib import Path

CSS = Path(__file__).resolve().parent.parent / "docs" / "css" / "style.css"
BEGIN = "/* ==== ナイトモード（自動で作った部分。tools/night_css.py で作り直す）ここから ==== */"
END = "/* ==== ナイトモード（自動で作った部分）ここまで ==== */"

# 置きかえない（そのままにする）ルール
SKIP = re.compile(r"\.show|\.ts-|html\.night|:root|\.map-pin|-label|\.old-big|mapwrap svg|\.brand\.seal|\.say-btn|\.photo-show")

KIND = {
    "background": "bg", "background-color": "bg", "--cs": "bg",
    "color": "text",
    "border": "border", "border-top": "border", "border-right": "border", "border-bottom": "border",
    "border-left": "border", "border-color": "border",
    "box-shadow": "shadow", "text-shadow": "shadow",
}
NAMED = {"white": (255, 255, 255), "black": (0, 0, 0)}
COLOR = re.compile(r"#[0-9a-fA-F]{8}\b|#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{4}\b|#[0-9a-fA-F]{3}\b|rgba?\([^)]*\)|\bwhite\b|\bblack\b")


def parse_color(t):
    if t in NAMED:
        return (*NAMED[t], 1.0)
    if t.startswith("#"):
        h = t[1:]
        if len(h) in (3, 4):
            h = "".join(c * 2 for c in h)
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        a = int(h[6:8], 16) / 255 if len(h) == 8 else 1.0
        return (r, g, b, a)
    nums = [float(x) for x in re.findall(r"[\d.]+", t)]
    return (nums[0], nums[1], nums[2], nums[3] if len(nums) > 3 else 1.0)


def fmt(r, g, b, a):
    r, g, b = (max(0, min(255, round(v))) for v in (r, g, b))
    if a >= 0.999:
        return f"#{r:02x}{g:02x}{b:02x}"
    return f"rgba({r}, {g}, {b}, {round(a, 3):g})"


def hls(r, g, b):
    return colorsys.rgb_to_hls(r / 255, g / 255, b / 255)


def rgb(h, l, s):
    r, g, b = colorsys.hls_to_rgb(h, l, s)
    return r * 255, g * 255, b * 255


def night(kind, c):
    r, g, b, a = c
    h, l, s = hls(r, g, b)
    if kind == "bg":
        if l >= 0.97 and s < 0.1:           # 白い面 → カードと同じ色（夜の --card #181b21）
            return "var(--card)" if a >= 0.999 else (24, 27, 33, a)
        if l >= 0.80:                       # 淡い色の面 → 暗い面（色みは少し残す）
            return (*rgb(h, 0.115 + (1 - l) * 0.5, min(s * 0.35, 0.4)), a)
        if l <= 0.15 and a < 0.3:           # うすい黒（押したときの影など）→ うすい白
            return (255, 255, 255, min(0.12, a * 1.4))
        return None
    if kind == "text":
        if l <= 0.45:                       # 濃い文字 → 明るい文字
            return (*rgb(h, 0.90 - l * 0.30, min(s, 0.25)), a)
        if l < 0.80 and s > 0.2:            # 色のついた文字 → 明るく
            return (*rgb(h, max(l, 0.72), min(s, 0.8)), a)
        return None
    if kind == "border":
        if l >= 0.72:                       # 淡い線 → 暗い線
            return (*rgb(h, 0.20 + (1 - l) * 0.4, min(s * 0.4, 0.3)), a)
        return None
    if kind == "shadow":
        if l <= 0.3:                        # 黒っぽい影 → もっと濃く
            return (0, 0, 0, min(0.8, a * 2.2))
        if l >= 0.6:                        # 淡い色の厚み → 暗い色に
            return (*rgb(h, 0.20, min(s, 0.55)), a)
        return None
    return None


def split_top(s, sep):
    """かっこ・引用符の外で区切る"""
    out, depth, q, cur = [], 0, None, ""
    for ch in s:
        if q:
            cur += ch
            if ch == q:
                q = None
            continue
        if ch in "\"'":
            q = ch
        elif ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == sep and depth == 0:
            out.append(cur)
            cur = ""
        else:
            cur += ch
    out.append(cur)
    return out


def rules(text, media=None):
    """(media, selector, body) を順に返す。@media の中も見る。@keyframes・@font-face は見ない"""
    i, n = 0, len(text)
    while i < n:
        while i < n and text[i].isspace():
            i += 1
        if i >= n:
            break
        j = text.find("{", i)
        k = text.find(";", i)
        if text[i] == "@" and k != -1 and (j == -1 or k < j):
            i = k + 1
            continue
        if j == -1:
            break
        prelude = text[i:j].strip()
        depth, e = 1, j + 1
        while e < n and depth:
            if text[e] == "{":
                depth += 1
            elif text[e] == "}":
                depth -= 1
            e += 1
        inner = text[j + 1:e - 1]
        if prelude.startswith("@"):
            if prelude.startswith(("@media", "@supports")):
                yield from rules(inner, prelude)
        else:
            yield media, prelude, inner
        i = e


PSEUDO_EL = re.compile(r"(::[\w-]+(?:\([^)]*\))?)$")


def night_selector(sel):
    out = []
    for s in split_top(sel, ","):
        s = " ".join(s.split())
        if not s:
            continue
        m = PSEUDO_EL.search(s)
        pe = m.group(1) if m else ""
        base = s[: m.start()] if m else s
        base += ":not(.show *)"
        if base.startswith("html"):
            out.append("html.night" + base[4:] + pe)
        else:
            out.append("html.night " + base + pe)
    return ", ".join(out)


def build(css):
    body_css = re.sub(r"/\*.*?\*/", lambda m: " " * len(m.group(0)), css, flags=re.S)
    blocks = []
    for media, sel, body in rules(body_css):
        if SKIP.search(sel):
            continue
        decls = []
        for d in split_top(body, ";"):
            if ":" not in d:
                continue
            prop, val = d.split(":", 1)
            prop, val = prop.strip(), val.strip()
            kind = KIND.get(prop)
            if not kind or "gradient(" in val or "url(" in val:
                continue
            changed = False

            def rep(m):
                nonlocal changed
                c = night(kind, parse_color(m.group(0)))
                if c is None:
                    return m.group(0)
                changed = True
                return c if isinstance(c, str) else fmt(*c)

            nv = COLOR.sub(rep, val)
            # 赤のアクセントは、夜は「文字用の明るい赤（--pri）」と「白い文字を載せる濃い赤（--pri-bg）」に分ける
            if kind == "bg":
                nv2 = re.sub(r"var\(--(?:pri|red)\)", "var(--pri-bg)", nv)
                if nv2 != nv:
                    nv, changed = nv2, True
            if changed:
                decls.append(f"{prop}: {nv};")
        if decls:
            rule = f"{night_selector(sel)} {{ {' '.join(decls)} }}"
            blocks.append(f"{media} {{ {rule} }}" if media else rule)
    return blocks


def main():
    css = CSS.read_text(encoding="utf-8")
    if BEGIN in css:
        a = css.index(BEGIN)
        b = css.index(END) + len(END)
        source = css[:a] + css[b:]
    else:
        source = css
    blocks = build(source)
    section = BEGIN + "\n" + "\n".join(blocks) + "\n" + END
    if BEGIN in css:
        css = css[:a] + section + css[b:]
    else:
        css = css.rstrip("\n") + "\n\n" + section + "\n"
    CSS.write_text(css, encoding="utf-8")
    print(f"{len(blocks)} 件の夜用の上書きを作りました → {CSS}")


if __name__ == "__main__":
    sys.exit(main())
