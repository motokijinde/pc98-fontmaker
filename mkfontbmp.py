#!/usr/bin/env python3
"""np2 用の FONT.BMP (PC-98 フォント、2048x2048 1bit BMP) をフリーフォントから作るツール。

使い方:
  # 同梱の DotGothic16 で作る (半角の高さを実機に近づける)
  python3 mkfontbmp.py --kanji fonts/DotGothic16-Regular.ttf --fit-ank -o font.tmp
  # 東雲フォント (BDF)
  python3 mkfontbmp.py --kanji shnmk16.bdf --ank shnm8x16r.bdf -o font.tmp

レイアウトは np2 の font/fontmake.c (makepc98bmp) と font/fontpc98.c に合わせている。
  - 半角 (ANK) : 画像の一番上 16 ドット。文字コード c が x = c*8 の位置 (8x16)
  - 全角 (JIS) : JIS 上位 hi / 下位 lo の文字が x = (hi-0x20)*16, y = lo*16 の位置 (16x16)
PC-98 固有の記号 (半角グラフィック, JIS 0x29-0x2c 行) は data/np2_fontdata.res
(np2 の font/fontdata.res をそのまま同梱したもの) から取り込む。
"""

import argparse
import os
import re
import struct
import sys

W = H = 2048
LINE = W // 8

# ---- fontmake.c から移植: PC-98 の ROM に無い JIS コードの判定と 78/83/90 JIS の字形差し替え

DELTABLE = [
    [(0x0f, 0x5f)],
    [(0x01, 0x10), (0x1a, 0x21), (0x3b, 0x41), (0x5b, 0x5f)],
    [(0x54, 0x5f)],
    [(0x57, 0x5f)],
    [(0x19, 0x21), (0x39, 0x5f)],
    [(0x22, 0x31), (0x52, 0x5f)],
    [(0x01, 0x5f)],
    [(0x01, 0x5f)],
    [(0x01, 0x5f)],
    [(0x01, 0x5f)],
    [(0x01, 0x5f)],
    [(0x1f, 0x20), (0x37, 0x3f), (0x5d, 0x5f)],
]

JIS7883 = [(0x3646, 0x7421), (0x4b6a, 0x7422), (0x4d5a, 0x7423), (0x596a, 0x7424)]
JIS8390 = [
    (0x724d, 0x3033), (0x7274, 0x3229), (0x695a, 0x3342), (0x5978, 0x3349),
    (0x635e, 0x3376), (0x5e75, 0x3443), (0x6b5d, 0x3452), (0x7074, 0x375b),
    (0x6268, 0x395c), (0x6922, 0x3c49), (0x7057, 0x3f59), (0x6c4d, 0x4128),
    (0x5464, 0x445b), (0x626a, 0x4557), (0x5b6d, 0x456e), (0x5e39, 0x4573),
    (0x6d6e, 0x4676), (0x6a24, 0x4768), (0x5b58, 0x4930), (0x5056, 0x4b79),
    (0x692e, 0x4c79), (0x6446, 0x4f36),
]


def ispc98jis(jis):
    hi, lo = jis >> 8, jis & 0xff
    if 0x22 <= hi <= 0x2d:
        tmp = lo - 0x20
        return not any(a <= tmp < b for a, b in DELTABLE[hi - 0x22])
    if hi == 0x4f:
        return lo < 0x54
    if hi == 0x7c:
        return lo not in (0x6f, 0x70)
    return hi not in (0x2e, 0x2f, 0x74, 0x75, 0x76, 0x77, 0x78, 0x7d, 0x7e, 0x7f)


def cnvjis(jis, table):
    for a, b in table:
        if jis == a:
            return b
        if jis == b:
            return a
    return jis


def jis2sjis(jis):
    hi, lo = jis >> 8, jis & 0xff
    s1 = ((hi + 1) >> 1) + (0x70 if hi <= 0x5e else 0xb0)
    if hi & 1:
        s2 = lo + (0x1f if lo <= 0x5f else 0x20)
    else:
        s2 = lo + 0x7e
    return bytes([s1, s2])


# ---- フォント読み込み。どちらも「コード -> 行ごとのビット列 (左詰め, 幅 w)」を返す

class BdfFont:
    """BDF。ENCODING の値をそのままコードとして使う (東雲は JIS / JIS X 0201)。"""

    def __init__(self, path):
        self.glyphs = {}
        ascent = 14
        with open(path, encoding='latin-1') as f:
            lines = iter(f.read().splitlines())
        for line in lines:
            if line.startswith('FONT_ASCENT'):
                ascent = int(line.split()[1])
            elif line.startswith('ENCODING'):
                code = int(line.split()[1])
                bbx = None
                for line in lines:
                    if line.startswith('BBX'):
                        bbx = [int(v) for v in line.split()[1:5]]
                    elif line == 'BITMAP':
                        break
                bw, bh, bx, by = bbx
                nbytes = (bw + 7) // 8
                rows = [0] * 16
                top = ascent - (bh + by)
                for i in range(bh):
                    v = int(next(lines), 16) >> (nbytes * 8 - bw)
                    y = top + i
                    if 0 <= y < 16 and bx >= 0:
                        rows[y] = v << (16 - bw - bx) if bw + bx <= 16 else v >> (bw + bx - 16)
                self.glyphs[code] = rows

    def get_ank(self, code):
        rows = self.glyphs.get(code)
        return None if rows is None else [r >> 8 for r in rows]

    def get_jis(self, jis):
        return self.glyphs.get(jis)


class TtfFont:
    """TrueType / OpenType。JIS -> Shift_JIS -> Unicode (cp932) で文字を引いて 16px で描く。"""

    def __init__(self, path, index):
        from PIL import Image, ImageDraw, ImageFont
        self.font = ImageFont.truetype(path, 16, index=index)
        # 全角文字「漢」の実際の上端が 0 行目に来るようにベースラインを決める
        img = Image.new('1', (32, 48), 0)
        draw = ImageDraw.Draw(img)
        draw.fontmode = '1'
        draw.text((0, 32), '漢', font=self.font, fill=1, anchor='ls')
        self.baseline = 32 - img.getbbox()[1]
        mask = self.font.getmask('\U0010fffd')     # 私用領域の文字 = どのフォントにも無いはず
        self.notdef = (mask.size, bytes(mask))

    def _draw(self, ch, width):
        from PIL import Image, ImageDraw
        if not self._has(ch):
            return None
        # 周りに余白のある所に描き、枠からはみ出す字 (§ Ё Й, 半角の % @ など) は収まる分だけずらす
        img = Image.new('1', (width + 16, 16 + 16), 0)
        draw = ImageDraw.Draw(img)
        draw.fontmode = '1'
        draw.text((8, 8 + self.baseline), ch, font=self.font, fill=1, anchor='ls')
        left = top = 8
        box = img.getbbox()
        if box:
            if box[0] < left:
                left = max(box[0], box[2] - width)
            elif box[2] > left + width:
                left = min(box[2] - width, box[0])
            if box[1] < top:
                top = max(box[1], box[3] - 16)
            elif box[3] > top + 16:
                top = min(box[3] - 16, box[1])
        img = img.crop((left, top, left + width, top + 16))
        px = img.load()
        rows = []
        for y in range(16):
            v = 0
            for x in range(width):
                v = (v << 1) | (1 if px[x, y] else 0)
            rows.append(v)
        return rows

    def _has(self, ch):
        # フォントに無い文字 (.notdef の豆腐) を描かないようにする
        mask = self.font.getmask(ch)
        return (mask.size, bytes(mask)) != self.notdef

    def get_ank(self, code):
        if code == 0x5c:
            ch = '¥'          # PC-98 の 0x5C は ¥ (0x7E は実機も ~ なので cp932 のまま)
        else:
            ch = bytes([code]).decode('cp932', errors='strict')
        return self._draw(ch, 8)

    def get_jis(self, jis):
        try:
            ch = jis2sjis(jis).decode('cp932')
        except UnicodeDecodeError:
            return None
        rows = self._draw(ch, 16)
        if rows is not None and ch in FIXED_POS:
            rows = fix_pos(rows, *FIXED_POS[ch])
        return rows


# ---- Pillow の版によって 1 ドットずれる字を、決まった位置に置き直す
#   DotGothic16 の ▲・↑・↓ は、Pillow 12 と 13 で位置や矢印の先の長さが 1 ドット違う。
#   どの版で作っても同じになるように、字ごとに 左の列・上の行・高さ を決めておく (実機と同じく中心を 8 列目にしている)。

FIXED_POS = {'▲': (1, 3, 10), '↑': (5, 1, 14), '↓': (5, 1, 14)}

def fix_pos(rows, left, top, height):
    ink = [v for v in rows if v]
    if len(ink) > 2 and ink[0] == ink[1] != ink[2]:      # 矢印の先が 2 行になっていたら 1 行に
        del ink[0]
    if len(ink) > 2 and ink[-1] == ink[-2] != ink[-3]:
        del ink[-1]
    ink = resize_rows(ink, height)
    bits = 0
    for v in ink:
        bits |= v
    shift = (16 - bits.bit_length()) - left             # いちばん左のドットを left 列目に
    ink = [(v << shift if shift >= 0 else v >> -shift) & 0xffff for v in ink]
    return [0] * top + ink + [0] * (16 - top - height)


def open_font(path, index):
    if path.lower().endswith('.bdf'):
        return BdfFont(path)
    return TtfFont(path, index)


# ---- 半角を PC-98 の実機に近い高さにそろえる (--fit-ank)
#   実機の半角は、大文字・数字・b d h などが 3-13 行目、a c e などが 6-13 行目、カナが 3-13 行目にある。
#   DotGothic16 はベースライン (14 行目) より上が 1-13 行目まであるので、その部分を縦に縮める。
#   目標の数値は実機を測った値だけを使っている (字形は使っていない)。
#   記号とカナは字ごとに高さも位置も違うので、実機で何行目から何行目にあるかを字ごとに持っておき、そこに合わせる。

ANK_ROWS = {   # コード: (上の端の行, 下の端の行)
    0x21: (3, 13), 0x22: (3, 6), 0x23: (3, 13), 0x24: (2, 14), 0x25: (3, 13), 0x26: (3, 13),
    0x27: (3, 6), 0x28: (3, 13), 0x29: (3, 13), 0x2a: (6, 10), 0x2b: (5, 11), 0x2c: (11, 14),
    0x2d: (8, 8), 0x2e: (12, 13), 0x2f: (5, 11), 0x3a: (6, 12), 0x3b: (6, 14), 0x3c: (4, 12),
    0x3d: (7, 10), 0x3e: (4, 12), 0x3f: (3, 13), 0x40: (3, 13), 0x5b: (3, 13), 0x5c: (3, 13),
    0x5d: (3, 13), 0x5e: (3, 6), 0x5f: (13, 13), 0x60: (0, 3), 0x7b: (3, 13), 0x7c: (2, 13),
    0x7d: (3, 13), 0x7e: (3, 5), 0xa1: (10, 13), 0xa2: (3, 11), 0xa3: (5, 13), 0xa4: (11, 13),
    0xa5: (7, 8), 0xb0: (9, 9), 0xde: (2, 4), 0xdf: (2, 5),
    # カナ (ｦ-ﾝ)
    0xa6: (4, 13), 0xa7: (7, 13), 0xa8: (6, 13), 0xa9: (6, 13), 0xaa: (7, 13), 0xab: (6, 13),
    0xac: (6, 13), 0xad: (7, 13), 0xae: (7, 13), 0xaf: (7, 13), 0xb1: (4, 13), 0xb2: (3, 13),
    0xb3: (3, 13), 0xb4: (4, 13), 0xb5: (3, 13), 0xb6: (3, 13), 0xb7: (3, 13), 0xb8: (3, 13),
    0xb9: (3, 13), 0xba: (4, 13), 0xbb: (3, 13), 0xbc: (4, 13), 0xbd: (4, 13), 0xbe: (3, 13),
    0xbf: (4, 13), 0xc0: (3, 13), 0xc1: (3, 13), 0xc2: (4, 13), 0xc3: (4, 13), 0xc4: (3, 13),
    0xc5: (3, 13), 0xc6: (4, 13), 0xc7: (4, 13), 0xc8: (3, 13), 0xc9: (4, 13), 0xca: (3, 12),
    0xcb: (3, 12), 0xcc: (4, 13), 0xcd: (4, 12), 0xce: (3, 13), 0xcf: (4, 13), 0xd0: (4, 13),
    0xd1: (3, 13), 0xd2: (3, 13), 0xd3: (4, 13), 0xd4: (3, 13), 0xd5: (4, 13), 0xd6: (4, 13),
    0xd7: (3, 13), 0xd8: (3, 13), 0xd9: (3, 13), 0xda: (3, 13), 0xdb: (4, 13), 0xdc: (4, 13),
    0xdd: (4, 13),
}
ANK_MIRROR = {0x29: 0x28, 0x3e: 0x3c, 0x5d: 0x5b, 0x7d: 0x7b}   # 左右反転して作る字: コード: 元の字 () > ] })
ANK_SHIFT = {0x2c: 2, 0x2e: 2, 0x60: 1, 0x7c: 1, 0xa1: 1, 0xa7: 1, 0xa8: 1, 0xa9: 1, 0xaa: 1, 0xab: 1, 0xad: 1, 0xaf: 1}   # 実機と横の位置が違う字: コード: 右へずらすドット数 (, . ` | ｡ ｧｨｩｪｫｭｯ)
ANK_GLYPH = {   # 描き直した字 (% & は 1〜7 列目に縮めると形がくずれるので、DotGothic16 の形をもとに描き直したもの)
    0x25: ['..#....#', '.#.#...#', '.#.#..#.', '..#...#.', '.....#..', '....#...',      # %
           '....#...', '...#..#.', '..#..#.#', '..#..#.#', '.#....#.'],
    0x26: ['...##...', '..#..#..', '..#..#..', '..#.#...', '...#....', '..#.#..#',      # &
           '.#...#.#', '.#....#.', '.#....#.', '.#...#.#', '..###..#'],
    0x3c: ['......#.', '.....#..', '....#...', '...#....', '..#.....',     # < (縮めるととがったところがつぶれるので、9 行のまっすぐな斜め線に)
           '...#....', '....#...', '.....#..', '......#.'],
    0x40: ['...###..', '..#...#.', '.#.....#', '.#..##.#', '.#.#.#.#', '.#.#.#.#',      # @ (縮めると中の a がつぶれるので描き直し)
           '.#.#.#.#', '.#..#.#.', '.#......', '..#.....', '...####.'],
    0x5e: ['....#...', '...#.#..', '..#...#.', '.#.....#'],   # ^ (実機と同じく、てっぺんを 4 列目にして左右対称に)
}

def resize_rows(rows, n):
    """行の並びを n 行にする。いちばん長く続く同じ行から 1 行ずつ消す/増やすので、横線などは消えにくい"""
    rows = list(rows)
    while len(rows) != n:
        runs, s = [], 0
        for i in range(1, len(rows) + 1):
            if i == len(rows) or rows[i] != rows[s]:
                runs.append((s, i))
                s = i
        mid = (len(rows) - 1) / 2
        cand = [r for r in runs if len(rows) < n or r[1] - r[0] > 1] or [(round(mid), round(mid) + 1)]
        s, e = max(cand, key=lambda r: (r[1] - r[0], -abs((r[0] + r[1] - 1) / 2 - mid)))
        i = (s + e) // 2
        if len(rows) > n:
            del rows[i]
        else:
            rows.insert(i, rows[i])
    return rows


def fit_ank(rows, code):
    ink = [y for y, v in enumerate(rows) if v]
    if not ink:
        return rows
    top, bot = ink[0], ink[-1] + 1
    kana = 0xa1 <= code <= 0xdf
    tall = top <= 0 and bot >= 15
    if kana:                                   # カナ: 0-14 行目 -> 3-14 行目
        pos = lambda y: 3 + y * 11 / 14
    elif tall:                                 # 上下いっぱいの括弧など: 3-13 行目に
        pos = lambda y: 3 + (y - top) * 11 / (bot - top)
    else:                                      # ベースラインより上の 1-13 行目 -> 3-13 行目
        pos = lambda y: 3 + (y - 1) * 11 / 13
    segs = [(top, bot)] if kana or tall or bot <= 14 or top >= 14 else [(top, 14), (14, bot)]
    out = [0] * 16
    for s0, s1 in segs:
        h = s1 - s0
        if s0 >= 14:                           # ベースラインより下はそのまま
            d0, d1 = s0, s1
        elif h <= 3 or (kana and s1 <= 12):    # 小さい記号 (~ - ﾞ ｡ など) は大きさを変えず位置だけ
            d0 = round(pos((s0 + s1) / 2) - h / 2)
            d1 = d0 + h
        elif kana:
            d0, d1 = int(pos(s0)), 14
        else:
            d0, d1 = int(pos(s0)), round(pos(s1))
        for i, v in enumerate(resize_rows(rows[s0:s1], max(1, d1 - d0))):
            if 0 <= d0 + i < 16:
                out[d0 + i] = v
    if code in ANK_ROWS:                       # 記号とカナ: 実機と同じ行に合わせる
        ink = [y for y, v in enumerate(out) if v]
        glyph = out[ink[0]:ink[-1] + 1]
        d0, d1 = ANK_ROWS[code]
        n = d1 - d0 + 1
        if (0xa6 <= code <= 0xdd and code != 0xb0) or (len(glyph) > 4 and len(glyph) > n):
            # カナは実機と同じ高さに伸び縮みさせる。記号は実機より背が高いときだけ縮める (小さい字と、伸ばすと形がくずれる字はそのまま)
            glyph = resize_rows(glyph, n)
        top = round((d0 + d1) / 2 - (len(glyph) - 1) / 2)
        top = max(0, min(top, 16 - len(glyph)))
        out = [0] * top + glyph + [0] * (16 - top - len(glyph))
    if code in (0x2d, 0x3d, 0xb0):             # - = ｰ は実機と同じ 1〜7 列目に (+ の横棒と同じ長さ)
        out = [v | (v >> 1) for v in out]
    if code in ANK_SHIFT:                      # 横の位置を実機に合わせる
        out = [v >> ANK_SHIFT[code] for v in out]
    if code in ANK_GLYPH:                      # 描き直した字は、その形に置きかえる (% & < @ ^)
        top = next(y for y, v in enumerate(out) if v)
        glyph = [int(r.replace('.', '0').replace('#', '1'), 2) for r in ANK_GLYPH[code]]
        out = [0] * top + glyph + [0] * (16 - top - len(glyph))
    elif code < 0x80 and any(v & 0x80 for v in out):   # 実機の英数字・記号は左はしの列を使わない
        if all(v & 0x40 for v in out if v & 0x80):     # 左はしが横棒のはしだけなら、そこを消す (4 _)
            out = [v & 0x7f for v in out]
        else:                                          # それ以外は 1〜7 列目に縮める (?)
            cols = [sum(((v >> (7 - x)) & 1) << (15 - y) for y, v in enumerate(out)) for x in range(8)]
            cols = [0] + resize_rows(cols, 7)
            out = [sum(((c >> (15 - y)) & 1) << (7 - x) for x, c in enumerate(cols)) for y in range(16)]
    if code == 0xa5:                           # ･ は . と同じ 2×2 の点にして、実機と同じ 7〜8 行目・3〜4 列目に置く
        out = [0x18 if y in (7, 8) else 0 for y in range(16)]
    if code == 0x30:                           # 0 と O を見分けられるよう、0 の内側に斜線を入れる
        ink = [y for y, v in enumerate(out) if v]
        cols = [x for x in range(8) if any(v & (0x80 >> x) for v in out)]
        y0, y1, x0, x1 = ink[0] + 2, ink[-1] - 2, cols[0] + 1, cols[-1] - 1
        for y in range(y0, y1 + 1):
            out[y] |= 0x80 >> round(x1 - (y - y0) * (x1 - x0) / (y1 - y0))
    return out


# ---- np2 の PC-98 固有記号データ (font/fontdata.res)

def load_missing(path):
    """フォントにない字の字形 (JIS コード -> 16 行) を読む"""
    lines = [l for l in open(path, encoding='utf-8').read().splitlines() if l and not l.startswith('# ')]
    return {int(lines[i].split()[0], 16): [int(r.replace('.', '0').replace('#', '1'), 2) for r in lines[i + 1:i + 17]]
            for i in range(0, len(lines), 17)}


def load_fontdata(path):
    text = open(path, encoding='latin-1').read()
    data = {}
    for m in re.finditer(r'const UINT8\s+(\w+)\[[^\]]*\]\s*=\s*\{(.*?)\};', text, re.S):
        data[m.group(1)] = bytes(int(v, 16) for v in re.findall(r'0x([0-9A-Fa-f]{2})', m.group(2)))
    return data


# ---- BMP への書き込み (top-down で持っておき、保存時に bottom-up にする。1 = 白, 0 = 黒)

class Canvas:
    def __init__(self):
        self.buf = bytearray(b'\xff' * (LINE * H))

    def put(self, x, y, rows, width):
        for dy, v in enumerate(rows):
            for dx in range(width):
                if v & (1 << (width - 1 - dx)):
                    p = (y + dy) * LINE + (x + dx) // 8
                    self.buf[p] &= ~(0x80 >> ((x + dx) & 7)) & 0xff

    def save(self, path):
        size = len(self.buf)
        info = struct.pack('<IiiHHIIiiII', 40, W, H, 1, 1, 0, size, 0, 0, 2, 2)
        pal = bytes([0, 0, 0, 0, 0xff, 0xff, 0xff, 0])
        off = 14 + len(info) + len(pal)
        head = b'BM' + struct.pack('<IHHI', off + size, 0, 0, off)
        body = b''.join(self.buf[y * LINE:(y + 1) * LINE] for y in reversed(range(H)))
        with open(path, 'wb') as f:
            f.write(head + info + pal + body)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    ap = argparse.ArgumentParser(description='フリーフォントから np2 用の FONT.BMP を作る')
    ap.add_argument('--kanji', required=True, help='全角フォント (BDF は JIS コード, または TTF/OTF/TTC)')
    ap.add_argument('--ank', action='append', default=[],
                    help='半角フォント (BDF は JIS X 0201, または TTF)。複数指定可。省略時は --kanji と同じ (TTF のみ)')
    ap.add_argument('--index', type=int, default=0, help='TTC のときのフォント番号')
    ap.add_argument('--fit-ank', action='store_true',
                    help='半角の高さを PC-98 の実機に近づける (DotGothic16 に合わせて調整してある)')
    ap.add_argument('--np2-fontdata', default=os.path.join(here, 'data', 'np2_fontdata.res'),
                    help='np2 の font/fontdata.res (PC-98 固有記号用)')
    ap.add_argument('-o', '--output', default='font.tmp')
    args = ap.parse_args()

    kanji = open_font(args.kanji, args.index)
    anks = [open_font(p, args.index) for p in args.ank] or [kanji]
    cv = Canvas()

    # 半角: 0x20-0x7e, 0xa1-0xdf (setank)
    miss = 0
    fitted = {}
    for code in list(range(0x20, 0x7f)) + list(range(0xa1, 0xe0)):
        rows = next((r for r in (f.get_ank(code) for f in anks) if r is not None), None)
        if rows is None:
            miss += 1
        else:
            if args.fit_ank:
                rows = fit_ank(rows, code)
                if ANK_MIRROR.get(code) in fitted:    # ) > ] } は ( < [ { を左右反転した形に (1〜7 列目のまん中の 4 列目を軸にする)
                    rows = [sum(((v >> (7 - x)) & 1) << (x - 1) for x in range(1, 8)) for v in fitted[ANK_MIRROR[code]]]
                fitted[code] = rows
            cv.put(code * 8, 0, rows, 8)
    print(f'半角: {0x5f + 0x3f - miss} 文字 (無し {miss})')

    # 全角 (setjis)
    extra = load_missing(os.path.join(here, 'data', 'dotgothic16_extra.txt'))
    done = miss = 0
    for hi in range(0x21, 0x80):
        for lo in range(0x21, 0x7f):
            jis = (hi << 8) | lo
            if not ispc98jis(jis):
                continue
            src = cnvjis(cnvjis(jis, JIS7883), JIS8390)
            rows = kanji.get_jis(src)
            if rows is None and src != jis:
                rows = kanji.get_jis(jis)
            if rows is None:
                rows = extra.get(jis)   # フォントにない字は用意した字形で埋める
            if rows is None:
                miss += 1
                continue
            cv.put((hi - 0x20) * 16, lo * 16, rows, 16)
            done += 1
    print(f'全角: {done} 文字 (無し {miss})')

    # PC-98 固有記号 (patchank / patchextank / patchextfnt)
    if os.path.exists(args.np2_fontdata):
        fd = load_fontdata(args.np2_fontdata)
        f16 = fd['fontdata_16']
        for blk, base in enumerate((0x00, 0x80, 0xe0)):
            for i in range(0x20):
                p = (blk * 32 + i) * 16
                cv.put((base + i) * 8, 0, f16[p:p + 16], 8)
        for name, hi in (('fontdata_29', 0x29), ('fontdata_2a', 0x2a), ('fontdata_2b', 0x2b)):
            d = fd[name]
            for i in range(94):
                cv.put((hi - 0x20) * 16, (0x21 + i) * 16, d[i * 16:i * 16 + 16], 8)
        d = fd['fontdata_2c']
        for i in range(0x4c):
            rows = [(d[p] << 8) | d[p + 1] for p in range((i * 16) * 2, (i * 16 + 16) * 2, 2)]
            cv.put((0x2c - 0x20) * 16, (0x24 + i) * 16, rows, 16)
        print('PC-98 固有記号: np2 の fontdata.res から取り込み')
    else:
        print(f'注意: {args.np2_fontdata} が無いので PC-98 固有記号は空白のまま', file=sys.stderr)

    cv.save(args.output)
    print(f'書き出し: {args.output}')


if __name__ == '__main__':
    main()
