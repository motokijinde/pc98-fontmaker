English | [日本語](README.ja.md)

# pc98-fontmaker

A tool that creates the PC-98 font file (a 2048×2048-pixel BMP) used by Neko Project II (np2), an emulator for NEC's PC-9800 series, from [DotGothic16](https://github.com/fontworks-fonts/DotGothic16).

> [!NOTE]
> This English README was translated from the [Japanese README](README.ja.md) with the help of AI. If anything is unclear or wrong, please let us know in Issues.

- Includes DotGothic16 (SIL Open Font License 1.1)
- Adjusts the height and position of half-width characters to closely match a real PC-98

DotGothic16 is a pixel font based on a 16×16-dot Gothic typeface. It evokes the screens of old game consoles, cell phones, and computers, and is easy to read.

For how to use the font with np2 (where to put the file, etc.), see the [np2 for Apple Silicon README](https://github.com/motokijinde/np2/blob/main/README.md#about-rom-files).

![A text file containing letters, numbers, symbols, half-width kana, and a Japanese sentence, displayed in the viewer of the MS-DOS file manager FD. Top: the real PC-98 font. Bottom: a font made from DotGothic16 with this tool (top part of the screen, enlarged 2×)](docs/images/fd_compare.png)

| Item | Details |
|---|---|
| Version | 0.1 |
| License | Tool: [MIT License](LICENSE) / Font: [SIL Open Font License 1.1](fonts/OFL.txt) (see [License](#license)) |
| Requirements | Python 3.8 or later, Pillow 8 or later |

## Contents

- [Setup](#setup)
- [Making a font](#making-a-font)
- [Options](#options)
- [About the generated font](#about-the-generated-font)
- [Folder layout](#folder-layout)
- [License](#license)

## Setup

Install Python 3.8 or later, then install Pillow:

```bash
pip install -r requirements.txt
```

## Making a font

Run the following command:

```bash
python3 mkfontbmp.py --kanji fonts/DotGothic16-Regular.ttf --fit-ank -o font.tmp
```

A font generated with this command is available at [`prebuilt/font.tmp`](prebuilt/font.tmp).

## Options

| Option | Details |
|---|---|
| `--kanji FILE` | Font for full-width characters (kanji, kana, symbols, etc.). Required |
| `--ank FILE` | Font for half-width characters. If you give more than one, as in `--ank a.ttf --ank b.ttf`, characters missing from a.ttf are taken from b.ttf. Defaults to the `--kanji` font |
| `--fit-ank` | Adjusts the height, position, and shape of half-width characters to closely match a real PC-98, and adds a slash to `0` to tell it apart from `O`. Tuned for DotGothic16 (see [What `--fit-ank` changes](#what---fit-ank-changes)) |
| `--index NUMBER` | For TTC files, the index of the font to use, starting from 0. Defaults to 0 |
| `--np2-fontdata FILE` | Data for symbols unique to the PC-98. Defaults to the included `data/np2_fontdata.res` |
| `-o FILE` | Output file name. Defaults to `font.tmp` |

## About the generated font

The tool creates a 2048×2048 black-and-white BMP.

### Where each character comes from

| Characters | Location | Source |
|---|---|---|
| Half-width letters, numbers, and symbols | 0x20–0x7E | DotGothic16 (0x5C is `¥`) |
| Half-width kana | 0xA1–0xDF | DotGothic16 |
| Half-width graphic characters (blocks, box-drawing lines, ▲▼, card suits, date/time kanji, etc.) | 0x00–0x1F, 0x80–0x9F, 0xE0–0xFF | np2 data |
| Full-width symbols, letters, numbers, kana, Greek, and Cyrillic | Rows 1–7 | DotGothic16 |
| Half-width letters, numbers, kana, and box-drawing lines encoded as 2-byte codes | Rows 9–11 | np2 data |
| Full-width box-drawing lines (including mixed thick/thin lines) | Row 12 | np2 data |
| NEC special characters (①, Ⅰ, ㈱, etc.) | Row 13 | DotGothic16 |
| JIS level 1 kanji | Rows 16–47 | DotGothic16 |
| JIS level 2 kanji | Rows 48–83 | DotGothic16 |
| NEC-selected IBM extended characters | Rows 89–92 | DotGothic16 |

- If you specify a different font with `--kanji` or `--ank`, that font is used wherever the table says "DotGothic16"
- "np2 data" refers to the data included with np2 (`data/np2_fontdata.res`). These characters exist only on the PC-98, so they can't be created from an ordinary font

### Characters missing from the font

Of the 7,259 full-width characters taken from DotGothic16, the following 13 are not in DotGothic16. They are filled in with glyphs built from similar DotGothic16 characters (`data/dotgothic16_extra.txt`):

- Row 1 symbol: ∥
- NEC-selected IBM extended characters: 匇, 寬, 﨑, 昞, 朗, 栁, 凞, 瑢, 絜, 﨤, 隆, 靕

### What `--fit-ank` changes

`--fit-ank` adjusts half-width characters to closely match the real PC-98 font. The adjustments are based on measurements of which rows and columns each character occupies in the real font; the real glyphs themselves are not used.

- **Height**: The vertical position and height of letters, numbers, symbols, and kana are matched to a real PC-98, character by character. However, the descenders of `g` `p` `q` `y` are one row shorter than on a real PC-98. Also, `$` `~` `ﾞ` are not resized, to preserve their shapes, so their top or bottom edge is off by 1–2 rows
- **Horizontal position**: Characters positioned differently from a real PC-98, such as `,` `.` `)` `]`, are shifted. As on a real PC-98, letters, numbers, and symbols also leave the leftmost column blank
- **Shape**: Characters whose shapes break down when shrunk or shifted, such as `%` `&` `@` `<` `^`, are redrawn
- A slash is added to `0` to tell it apart from `O`

## Folder layout

| Path | Contents |
|---|---|
| `mkfontbmp.py` | The tool |
| `requirements.txt` | Required Python packages (Pillow) |
| `fonts/DotGothic16-Regular.ttf` | DotGothic16 font |
| `fonts/OFL.txt` | DotGothic16 license |
| `data/np2_fontdata.res` | np2's `font/fontdata.res`, included as is (data for symbols unique to the PC-98) |
| `data/dotgothic16_extra.txt` | Glyphs for the 13 characters missing from DotGothic16 (built from similar DotGothic16 characters) |
| `prebuilt/font.tmp` | Font generated from the included DotGothic16 |
| `prebuilt/OFL.txt` | License for `font.tmp` (same as DotGothic16) |

## License

- **Tool (`mkfontbmp.py`)**: [MIT License](LICENSE)
  - However, the table of JIS codes not present on the PC-98 and the table for substituting JIS glyphs were ported from np2's `font/fontmake.c`. These parts are subject to the distribution terms of the original Neko Project II
- **`data/np2_fontdata.res`**: Data from Neko Project II (NP2 developer team), subject to the distribution terms of the original Neko Project II
- **`data/dotgothic16_extra.txt`**: Derived from DotGothic16, so it is licensed under the [SIL Open Font License 1.1](fonts/OFL.txt)
- **`fonts/DotGothic16-Regular.ttf`**: © 2020 The DotGothic16 Project Authors. Licensed under the [SIL Open Font License 1.1](fonts/OFL.txt)
- **`prebuilt/font.tmp`**: Converted from DotGothic16, so it is licensed under the [SIL Open Font License 1.1](prebuilt/OFL.txt). The PC-98-specific symbols come from np2 data

This tool is provided without warranty.

The PC-9800 series (PC-9801, PC-9821, etc.) are products of NEC Corporation.

© 2026 JINDE
