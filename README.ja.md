[English](README.md) | 日本語

# pc98-fontmaker

PC-9800 シリーズのエミュレーター Neko Project II（np2）が読み込む PC-98 のフォントファイル（2048×2048 ドットの BMP）を、[DotGothic16](https://github.com/fontworks-fonts/DotGothic16) から作るツールです。

- DotGothic16（SIL Open Font License 1.1）を同梱しています
- 半角文字の高さと位置を、PC-98 の実機に近づけています

DotGothic16 は、16×16 ドットのゴシック体をもとに作られたドットフォントです。昔のゲーム機や携帯電話、パソコンの画面のような雰囲気があり、読みやすいのが特徴です。

np2 での使い方（ファイルの置き場所など）は、[np2 Apple シリコン対応版の README](https://github.com/motokijinde/np2/blob/main/README.ja.md#rom-ファイルについて) を見てください。

![MS-DOS のファイラー FD のビューアーで、英数字・記号・半角カナ・日本語の文を書いた文書を表示したところ。上が実機のフォント、下がこのツールで DotGothic16 から作ったフォント（画面の上の部分を 2 倍に拡大）](docs/images/fd_compare.png)

| 項目 | 内容 |
|---|---|
| バージョン | 0.1 |
| ライセンス | ツール：[MIT License](LICENSE)／フォント：[SIL Open Font License 1.1](fonts/OFL.txt)（詳しくは[ライセンス](#ライセンス)） |
| 必要なもの | Python 3.8 以降、Pillow 8 以降 |

## 目次

- [準備](#準備)
- [フォントを作る](#フォントを作る)
- [オプション](#オプション)
- [作られるフォントについて](#作られるフォントについて)
- [フォルダの構成](#フォルダの構成)
- [ライセンス](#ライセンス)

## 準備

Python 3.8 以降を入れてから、Pillow を入れます。

```bash
pip install -r requirements.txt
```

## フォントを作る

次のコマンドで作れます。

```bash
python3 mkfontbmp.py --kanji fonts/DotGothic16-Regular.ttf --fit-ank -o font.tmp
```

このコマンドで作ったものが [`prebuilt/font.tmp`](prebuilt/font.tmp) にあります。

## オプション

| オプション | 内容 |
|---|---|
| `--kanji ファイル` | 全角の字（漢字・かな・記号など）に使うフォント。必須です |
| `--ank ファイル` | 半角に使うフォント。`--ank a.ttf --ank b.ttf` のように並べて書くと、a.ttf にない字を b.ttf から取ります。省略すると `--kanji` と同じフォントを使います |
| `--fit-ank` | 半角の字の高さ・位置・形を PC-98 の実機に近づけます。また、`0` に斜線を入れて `O` と見分けられるようにします。DotGothic16 に合わせて調整しています（詳しくは [`--fit-ank` で変わるところ](#--fit-ank-で変わるところ)） |
| `--index 番号` | TTC ファイルのとき、その中の何番目のフォントを使うか。0 から数えます。省略すると 0 です |
| `--np2-fontdata ファイル` | PC-98 だけにある記号のデータ。省略すると同梱の `data/np2_fontdata.res` を使います |
| `-o ファイル` | 書き出すファイル名。省略すると `font.tmp` です |

## 作られるフォントについて

2048×2048 ドットの白黒 BMP を作ります。

### 文字ごとの作り方

| 文字 | 場所 | 元にするもの |
|---|---|---|
| 半角の英数字・記号 | 0x20〜0x7E | DotGothic16。0x5C は `¥` |
| 半角カナ | 0xA1〜0xDF | DotGothic16 |
| 半角のグラフィック文字（ブロック・罫線・▲▼・トランプのマーク・「年月日時分秒」など） | 0x00〜0x1F、0x80〜0x9F、0xE0〜0xFF | np2 のデータ |
| 全角の記号・英数字・かな・ギリシャ文字・キリル文字 | 1〜7 区 | DotGothic16 |
| 2 バイトで表す半角の英数字・カナ・罫線 | 9〜11 区 | np2 のデータ |
| 全角の罫線（太さの組み合わせ違いを含む） | 12 区 | np2 のデータ |
| NEC の特殊文字（①・Ⅰ・㈱ など） | 13 区 | DotGothic16 |
| JIS 第 1 水準の漢字 | 16〜47 区 | DotGothic16 |
| JIS 第 2 水準の漢字 | 48〜83 区 | DotGothic16 |
| NEC 選定 IBM 拡張文字 | 89〜92 区 | DotGothic16 |

- `--kanji` や `--ank` でほかのフォントを指定したときは、「DotGothic16」のところをそのフォントから作ります
- 「np2 のデータ」は、np2 に入っているデータ（`data/np2_fontdata.res`）です。PC-98 だけにある字なので、普通のフォントからは作れません

### フォントにない文字

DotGothic16 から作る全角の 7,259 文字のうち、次の 13 文字は DotGothic16 にありません。この 13 文字は、DotGothic16 の似た字をもとに作った字形（`data/dotgothic16_extra.txt`）で埋めています。

- 1 区の記号：∥
- NEC 選定 IBM 拡張文字：匇・寬・﨑・昞・朗・栁・凞・瑢・絜・﨤・隆・靕

### `--fit-ank` で変わるところ

`--fit-ank` を付けると、半角の字を実機のフォントに近づけます。実機のフォントで字が何行目・何列目にあるかを測って、それに合わせています（実機の字の形そのものは使っていません）。

- **高さ**：英数字・記号・カナの上下の位置と高さを、字ごとに実機に合わせます。ただし、`g` `p` `q` `y` は下の部分が実機より 1 行短くなります。また、`$` `~` `ﾞ` は形がくずれないように大きさを変えていないので、上か下の端が実機と 1〜2 行ずれます
- **横の位置**：`,` `.` `)` `]` など、実機と横の位置が違う字はずらしています。また、英数字と記号は実機と同じく左はしの列を空けています
- **形**：`%` `&` `@` `<` `^` など、縮めたりずらしたりすると形がくずれる字は描き直しています
- `0` に斜線を入れて、`O` と見分けられるようにします

## フォルダの構成

| パス | 内容 |
|---|---|
| `mkfontbmp.py` | ツール本体 |
| `requirements.txt` | 必要な Python のパッケージ（Pillow） |
| `fonts/DotGothic16-Regular.ttf` | DotGothic16 のフォント |
| `fonts/OFL.txt` | DotGothic16 のライセンス |
| `data/np2_fontdata.res` | np2 の `font/fontdata.res` をそのまま同梱したもの（PC-98 だけにある記号のデータ） |
| `data/dotgothic16_extra.txt` | DotGothic16 にない 13 文字の字形（DotGothic16 の似た字から作ったもの） |
| `prebuilt/font.tmp` | 同梱の DotGothic16 で作ったフォント |
| `prebuilt/OFL.txt` | `font.tmp` のライセンス（DotGothic16 と同じ） |

## ライセンス

- **ツール（`mkfontbmp.py`）**：[MIT License](LICENSE)
  - ただし、PC-98 にない JIS コードの表と、JIS の字形を入れ替える表は、np2 の `font/fontmake.c` から移したものです。この部分は、元の Neko Project II の配布条件に従います
- **`data/np2_fontdata.res`**：Neko Project II（NP2 developer team）のデータです。元の Neko Project II の配布条件に従います
- **`data/dotgothic16_extra.txt`**：DotGothic16 から作ったものなので、[SIL Open Font License 1.1](fonts/OFL.txt) です
- **`fonts/DotGothic16-Regular.ttf`**：© 2020 The DotGothic16 Project Authors。[SIL Open Font License 1.1](fonts/OFL.txt) です
- **`prebuilt/font.tmp`**：DotGothic16 を変換したものなので、[SIL Open Font License 1.1](prebuilt/OFL.txt) です。PC-98 だけにある記号の部分は np2 のデータです

このツールは無保証です。

PC-9800 シリーズ（PC-9801・PC-9821 など）は、日本電気株式会社（NEC）の製品です。

© 2026 JINDE
