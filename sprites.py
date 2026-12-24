from __future__ import annotations

W = 40
H = 40

# 40x40 HD KILO gövdesi:
# c = anten sapı (dinamik renk), C = anten enerji küresi parlak çekirdek
# o = dış çerçeve, O = köşe koyu hat, h = iç kasa çerçevesi
# s = üst ekran cam yansıması, # = ekran içi derin siyah, d = alt gölge
# e = kulak/kulaklık modülü, E = kulaklık parlak şerit
# k = göğüs çekirdek LED çerçevesi
_BODY_RAW = [
    ".................CC.....................",
    "................CCCC....................",
    ".................cc.....................",
    ".................cc.....................",
    ".................cc.....................",
    ".........OOOOOOOOOOOOOOOOOOOOOO.........",
    ".......OOooooooooooooooooooooooOO.......",
    "......Ooooo##################ooooO......",
    ".....Oohh##ssssssssssssssssss##hhoO.....",
    ".....Ooh#ss##################ss#hoO.....",
    "....eOoh#s####################s#hoOe....",
    "....EOoh########################hoOE....",
    "...eEOoh########################hoOEe...",
    "...eEOoh########################hoOEe...",
    "...eEOoh########################hoOEe...",
    "...eEOoh########################hoOEe...",
    "...eEOoh########################hoOEe...",
    "...eEOoh########################hoOEe...",
    "....EOoh########################hoOE....",
    "....eOoh########################hoOe....",
    ".....Ooh########################hoO.....",
    ".....Ooh########################hoO.....",
    ".....Ooh#dddddddddddddddddddddd#hoO.....",
    ".....Oohh######################hhoO.....",
    "......Ooooo########cc########ooooO......",
    ".......OOooooooooooooooooooooooOO.......",
    ".........OOOOOOOOOOOOOOOOOOOOOO.........",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
]
BODY = [row.ljust(W, ".")[:W] for row in _BODY_RAW]

# Eski 20x20 gövde (sadece show/meme overlay farklarını tespit etmek için)
_LEGACY_BODY = [
    "........c...........",
    "........c...........",
    "....oooooooooooo....",
    "...ohhhhhhhhhhhho...",
    "..ohh##########hho..",
    "..oh############ho..",
    "..o##############o..",
    "..o##############o..",
    "..o##############o..",
    "..o##############o..",
    "..o##############o..",
    "..o##############o..",
    "..o##############o..",
    "..oh############ho..",
    "...ohhhhhhhhhhhho...",
    "....oooooooooooo....",
    "....................",
    "....................",
    "....................",
    "....................",
]

PALETTE = {
    "#": "#090a0f",
    "d": "#12131d",
    "s": "#1e2333",
    "O": "#2b2b3d",
    "o": "#575a73",
    "h": "#1b1d2b",
    "e": "#35384d",
    "E": "#7b80a0",
    "w": "#f7f9ff",
    "p": "#161b26",   # göz bebeği koyu lacivert-siyah
    "i": "#8ecbff",   # iris parıltısı
    "m": "#c5cde0",
    "a": "#737794",
    "k": "#ff7a9e",   # yanak allığı
    "x": "#ff5f6d",
    "g": "#2b2b38",
    "b": "#39ffcf",
    "r": "#ff5f6d",
    "y": "#ffb545",
}


def _blend_hex(hex_col: str, ratio: float = 0.45) -> str:
    """Anten rengini beyazla karıştırarak parlak çekirdek rengi üretir."""
    try:
        h = hex_col.lstrip("#")
        r, g, b = int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
        r = min(255, int(r + (255 - r) * ratio))
        g = min(255, int(g + (255 - g) * ratio))
        b = min(255, int(b + (255 - b) * ratio))
        return f"#{r:02x}{g:02x}{b:02x}"
    except Exception:
        return "#ffffff"


def _put(grid, col, row, ch):
    if 0 <= row < len(grid) and 0 <= col < len(grid[0]):
        grid[row][col] = ch


def _fill(grid, cols, rows, ch):
    for c in cols:
        for r in rows:
            _put(grid, c, r, ch)


# 40x40 göz konumları: sol göz x=10..14, sağ göz x=24..28, y=11..16
EYE_BOXES = ((10, 14), (24, 28))
EYE_TOP = 11
MOUTH_LEFT = 15
MOUTH_ROW = 19
LEG_X = (9, 23)
LEG_ROW = 27


def _draw_eyes(grid, kind: str) -> None:
    if kind == "closed":
        for x0, x1 in EYE_BOXES:
            for c in range(x0, x1 + 1):
                _put(grid, c, EYE_TOP + 3, "m")
            _put(grid, x0, EYE_TOP + 2, "a")
            _put(grid, x1, EYE_TOP + 2, "a")
        return

    if kind == "blink":
        for x0, x1 in EYE_BOXES:
            for c in range(x0, x1 + 1):
                _put(grid, c, EYE_TOP + 3, "w")
            _put(grid, x0 + 1, EYE_TOP + 4, "m")
            _put(grid, x1 - 1, EYE_TOP + 4, "m")
        return

    if kind == "half":
        for x0, x1 in EYE_BOXES:
            for c in range(x0, x1 + 1):
                _put(grid, c, EYE_TOP + 2, "m")
                _put(grid, c, EYE_TOP + 3, "w")
                _put(grid, c, EYE_TOP + 4, "w")
            _put(grid, x0 + 2, EYE_TOP + 3, "p")
            _put(grid, x0 + 2, EYE_TOP + 4, "p")
        return

    if kind == "dead":
        for x0, x1 in EYE_BOXES:
            for i in range(5):
                _put(grid, x0 + i, EYE_TOP + i, "x")
                _put(grid, x1 - i, EYE_TOP + i, "x")
        return

    if kind == "angry":
        # Çatık kırmızı kaş + kısık keskin göz
        for idx, (x0, x1) in enumerate(EYE_BOXES):
            if idx == 0:
                for i in range(5):
                    _put(grid, x0 + i, EYE_TOP + (i // 2), "x")
                    _put(grid, x0 + i, EYE_TOP + 1 + (i // 2), "x")
            else:
                for i in range(5):
                    _put(grid, x1 - i, EYE_TOP + (i // 2), "x")
                    _put(grid, x1 - i, EYE_TOP + 1 + (i // 2), "x")
            for c in range(x0, x1 + 1):
                _put(grid, c, EYE_TOP + 3, "w")
                _put(grid, c, EYE_TOP + 4, "w")
            _put(grid, x0 + 2, EYE_TOP + 3, "x")
            _put(grid, x0 + 2, EYE_TOP + 4, "p")
        return

    if kind == "tired":
        for x0, x1 in EYE_BOXES:
            for c in range(x0, x1 + 1):
                _put(grid, c, EYE_TOP + 2, "a")
                _put(grid, c, EYE_TOP + 3, "m")
                _put(grid, c, EYE_TOP + 4, "w")
            _put(grid, x0 + 2, EYE_TOP + 4, "p")
            for c in range(x0 + 1, x1):
                _put(grid, c, EYE_TOP + 5, "s")
        return

    if kind == "happy":
        # Kavisli mutlu ^^ gözler
        for x0, x1 in EYE_BOXES:
            _put(grid, x0, EYE_TOP + 3, "w")
            _put(grid, x0 + 1, EYE_TOP + 2, "w")
            _put(grid, x0 + 2, EYE_TOP + 1, "w")
            _put(grid, x0 + 3, EYE_TOP + 2, "w")
            _put(grid, x1, EYE_TOP + 3, "w")
            _put(grid, x0 + 1, EYE_TOP + 3, "m")
            _put(grid, x0 + 2, EYE_TOP + 2, "w")
            _put(grid, x0 + 3, EYE_TOP + 3, "m")
        return

    # Normal / yönlü bakış: yuvarlatılmış 5x5 göz + iris + catchlight
    dx, dy = 0, 0
    if kind == "left":
        dx = -1
    elif kind == "right":
        dx = 1
    elif kind == "up":
        dy = -1
    elif kind == "down":
        dy = 1

    for x0, x1 in EYE_BOXES:
        for r in range(EYE_TOP, EYE_TOP + 5):
            for c in range(x0, x1 + 1):
                # 4 köşeyi yumuşat
                if (r in (EYE_TOP, EYE_TOP + 4)) and (c in (x0, x1)):
                    continue
                _put(grid, c, r, "w")
        # Göz bebeği (2x2) + parlama (i)
        px = x0 + 2 + dx
        py = EYE_TOP + 2 + dy
        _put(grid, px, py, "p")
        _put(grid, px, py + 1, "p")
        _put(grid, px - 1, py, "i")
        _put(grid, x0 + 1, EYE_TOP + 1, "w")


MOUTHS = {
    "flat": [
        "..mmmmmm..",
    ],
    "smile": [
        ".m......m.",
        "..mm..mm..",
        "...mmmm...",
    ],
    "grin": [
        ".mwwwwwwm.",
        ".mwwwwwwm.",
        "..mmmmmm..",
    ],
    "open": [
        "..mmmmmm..",
        ".m######m.",
        "..mmmmmm..",
    ],
    "mid": [
        "..mmmmmm..",
        ".m######m.",
        ".m######m.",
        "..mmmmmm..",
    ],
    "wide": [
        ".mwwwwwwm.",
        "m########m",
        "m###rr###m",
        ".mmmmmmmm.",
    ],
    "big": [
        ".mwwwwwwm.",
        "m########m",
        "m##rrrr##m",
        ".m######m.",
        "..mmmmmm..",
    ],
    "o": [
        "...mmmm...",
        "..m####m..",
        "..m####m..",
        "...mmmm...",
    ],
    "frown": [
        "...mmmm...",
        "..mm..mm..",
        ".m......m.",
    ],
    "grit": [
        ".mwmwmwmw.",
        ".mmmmmmmm.",
    ],
    "pant": [
        "..mmmmmm..",
        ".m##rr##m.",
        "...rrrr...",
    ],
    "sleepy": [
        "...mmmm...",
        "....mm....",
    ],
}


def _draw_mouth(grid, kind: str) -> None:
    rows = MOUTHS.get(kind, MOUTHS["flat"])
    for i, line in enumerate(rows):
        for j, ch in enumerate(line):
            if ch != ".":
                _put(grid, MOUTH_LEFT + j, MOUTH_ROW + i, ch)


def _draw_blush(grid) -> None:
    for c in (8, 9, 10, 29, 30, 31):
        _put(grid, c, 17, "k")
    for c in (9, 30):
        _put(grid, c, 18, "k")


# 4 adımlı akıcı bacak animasyonu
LEG_SHAPES = {
    "stand": (5, 5, 0, 0),
    "walk_a": (4, 6, -1, 1),
    "walk_b": (5, 5, 0, 0),
    "walk_c": (6, 4, 1, -1),
    "walk_d": (5, 5, 0, 0),
    "tuck": (3, 3, 0, 0),
}


def _draw_legs(grid, kind: str) -> None:
    left_len, right_len, lx_off, rx_off = LEG_SHAPES.get(kind, LEG_SHAPES["stand"])
    for x_base, length, xoff in zip(LEG_X, (left_len, right_len), (lx_off, rx_off), strict=False):
        x = x_base + xoff
        for r in range(length):
            row = LEG_ROW + r
            _put(grid, x, row, "O")
            _put(grid, x + 1, row, "o")
            _put(grid, x + 2, row, "#")
            _put(grid, x + 3, row, "#")
            _put(grid, x + 4, row, "o")
            _put(grid, x + 5, row, "O")
        foot = LEG_ROW + length
        for fc in range(x - 1, x + 7):
            _put(grid, fc, foot, "o")
            _put(grid, fc, foot + 1, "O")
        # Ayakkabı üst parlama
        _put(grid, x + 1, foot, "m")
        _put(grid, x + 2, foot, "m")


ARM_SHAPES = {
    "down":    ((20, 6, 0), (20, 6, 0)),
    "swing_a": ((18, 6, -1), (22, 5, 1)),
    "swing_b": ((20, 6, 0), (20, 6, 0)),
    "swing_c": ((22, 5, 1), (18, 6, -1)),
    "swing_d": ((20, 6, 0), (20, 6, 0)),
    "up":      ((13, 6, 0), (13, 6, 0)),
    "type_a":  ((17, 6, 1), (21, 5, -1)),
    "type_b":  ((21, 5, -1), (17, 6, 1)),
    "wave":    ((21, 5, 0), (8, 6, 1)),
    "wave2":   ((21, 5, 0), (11, 6, 0)),
}


def _draw_arms(grid, kind: str) -> None:
    left, right = ARM_SHAPES.get(kind, ARM_SHAPES["down"])
    for (start, length, x_off), base_cols in (
        (left, (2, 3, 4)),
        (right, (35, 36, 37)),
    ):
        for i in range(length):
            row = start + i
            # Omuz -> bilek -> eldiven ucu
            if i == 0:
                ch = "O"
            elif i >= length - 2:
                ch = "m"
            else:
                ch = "a"
            for idx, c in enumerate(base_cols):
                _put(grid, c + x_off, row, "O" if (idx in (0, 2) and i < length - 2) else ch)


GAME_PROPS = {
    "none": [],
    "pad": [
        "..yyyyyyyyyyyyyyyy..",
        ".yggggggggggggggggy.",
        ".ygbbggggggggggrrgy.",
        ".yggggggggggggggggy.",
        "..yyyyyyyyyyyyyyyy..",
    ],
    "phone": [
        "..gggggggggg..",
        ".gbbbbbbbbbbg.",
        ".gbbbbbbbbbbg.",
        ".gbbbbbbbbbbg.",
        "..gggggggggg..",
    ],
}


def _draw_prop(grid, kind: str, row: int = 23) -> None:
    lines = GAME_PROPS.get(kind) or []
    width = max((len(l) for l in lines), default=0)
    left = (W - width) // 2
    for i, line in enumerate(lines):
        for j, ch in enumerate(line):
            if ch != ".":
                _put(grid, left + j, row + i, ch)
    for c in (left - 1, left - 2, left + width, left + width + 1):
        _put(grid, c, row + 1, "m")
        _put(grid, c, row + 2, "a")


def _grid_to_image(grid, antenna: str = "#39ffcf"):
    ant_core = _blend_hex(antenna, 0.55)
    image = []
    for row in grid[:H]:
        line = []
        for ch in row[:W]:
            if ch == "." or ch is None:
                line.append(None)
            elif ch == "c":
                line.append(antenna)
            elif ch == "C":
                line.append(ant_core)
            elif isinstance(ch, str) and ch.startswith("#") and len(ch) == 7:
                line.append(ch)
            else:
                line.append(PALETTE.get(ch, PALETTE["#"]))
        image.append(line)
    return image


def render_mascot(
    eyes: str = "open",
    mouth: str = "flat",
    antenna: str = "#39ffcf",
    legs: str = "stand",
    arms: str = "down",
    prop: str = "none",
    blush: bool = False,
):
    grid = [list(row) for row in BODY]
    _draw_eyes(grid, eyes)
    _draw_mouth(grid, mouth)
    if blush or eyes == "happy":
        _draw_blush(grid)
    _draw_legs(grid, legs)
    _draw_arms(grid, arms)
    if prop and prop != "none":
        _draw_prop(grid, prop)
    return _grid_to_image(grid, antenna=antenna)


def render_dissolve(stage: int, antenna: str = "#39ffcf", eyes: str = "happy", mouth: str = "open"):
    """Işınlanma için çözülen kare: stage 0 dolu, 3 neredeyse yok."""
    grid = [list(row) for row in BODY]
    _draw_eyes(grid, eyes)
    _draw_mouth(grid, mouth)
    _draw_legs(grid, "tuck")
    _draw_arms(grid, "up")
    keep = {0: 10, 1: 5, 2: 2, 3: 0}.get(int(stage), 0)
    for r in range(H):
        for c in range(W):
            if grid[r][c] == ".":
                continue
            if keep and ((r * 7 + c * 13 + stage * 3) % 10) < keep:
                continue
            grid[r][c] = "."
    return _grid_to_image(grid, antenna=antenna)


# 40x40 HD Yere Uzanmış / Dinlenen KILO pozu
_LYING_RAW = [
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "........................................",
    "............CC..........................",
    "...........CCCC.........................",
    "............cc..........................",
    "............cc..........................",
    "......OOOOOOOOOOOOOOOOOOOOOOOOOO........",
    "....OOooooooooooooooooooooooooooOO......",
    "...Ooooo######################ooooO.....",
    "..Oohh##ssssssssssssssssssssss##hhoO....",
    "..Ooh#s########################s#hoO....",
    ".EOoh###mmmmmm########mmmmmm#####hoOE...",
    ".EOoh####mmmm##########mmmm######hoOE...",
    "..Ooh############mmmm############hoO....",
    "..Ooh##dddddddddddddddddddddddd##hoO....",
    "...Oohh########################hhoO.....",
    "....Ooooo#######cc#############ooooO....",
    ".....OOooooooooooooooooooooooooooOO.....",
    ".......OOOOOOOOOOOOOOOOOOOOOOOOOO.......",
    ".......OOOooo..............oooOOO.......",
    "......OOooooO..............OooooOO......",
    "........................................",
    "........................................",
    "........................................",
]
LYING = [row.ljust(W, ".")[:W] for row in _LYING_RAW]


def render_lying(
    antenna: str = "#4a4a5e",
    sweat: bool = False,
    breathing: int = 0,
):
    """40x40 HD yere uzanmış / dinlenen poz."""
    grid = [list(row) for row in LYING]
    if breathing:
        body = [row[:] for row in grid]
        for r in range(34, 21, -1):
            grid[r] = body[r - 1]
        grid[22] = list("." * W)
    if sweat:
        for r, c, ch in ((25, 9, "i"), (26, 8, "s"), (26, 9, "w"), (27, 8, "s"), (27, 9, "s")):
            _put(grid, c, r, ch)
    return _grid_to_image(grid, antenna=antenna)


# ---------------------------------------------------------------- gösteri kostümleri
ACCESSORY_COLORS = {
    "cape": "#d83b4a",
    "suit": "#2f6fed",
    "ninja": "#3f3f55",
    "glass": "#7fd9ff",
    "head": "#2b2b3a",
    "visor": "#0e2233",
    "robot": "#8892a6",
    "ghost": "#e8ecf5",
    "helmet": "#ffb545",
    "hat": "#6b4a2f",
    "brim": "#8a5f3c",
}


def _overlay_cape(grid, phase):
    color = ACCESSORY_COLORS["cape"]
    for r in range(3, 17):
        wave = (r + phase) % 3 - 1
        for c in range(0, 2):
            rr = r + wave
            if 0 <= rr < len(grid):
                grid[rr][c] = color
        for c in range(18, 20):
            grid[r][c] = color
    # omuz bağlantısı + etek
    grid[3][1] = color
    grid[3][18] = color
    for c in range(1, 5):
        grid[17][c] = color
    for c in range(15, 19):
        grid[17][c] = color


def _overlay_suit(grid, phase):
    suit = ACCESSORY_COLORS["suit"]
    for r in range(4, 15):
        grid[r][2] = suit
        grid[r][3] = suit
        grid[r][16] = suit
        grid[r][17] = suit
    for c in range(2, 18):
        grid[4][c] = suit
    # göğüs amblemi (elmas)
    grid[11][9] = "#ffd34d"
    grid[11][10] = "#ffd34d"
    grid[12][9] = "#d83b4a"
    grid[12][10] = "#d83b4a"
    grid[13][9] = "#ffd34d"
    grid[13][10] = "#ffd34d"


def _overlay_ninja(grid, phase):
    dark = ACCESSORY_COLORS["ninja"]
    for c in range(2, 18):
        for r in (5, 6):
            grid[r][c] = dark
    for c in range(2, 18):
        if c not in (5, 6, 12, 13):
            grid[7][c] = dark
    for c in (2, 17):
        grid[8][c] = dark
    for c in (5, 6, 12, 13):
        grid[7][c] = "#f7f7fb"
    tail_y = 13 + (phase % 3)
    for i, c in enumerate((18, 19)):
        r = min(16, tail_y + i)
        grid[r][c] = dark


def _overlay_space(grid, phase):
    ring = ACCESSORY_COLORS["glass"]
    for c in range(1, 19):
        grid[2][c] = ring
        grid[15][c] = ring
    for r in range(2, 16):
        grid[r][1] = ring
        grid[r][18] = ring
    for c in range(2, 18):
        grid[3][c] = ACCESSORY_COLORS["visor"]


def _overlay_headphones(grid, phase):
    dark = ACCESSORY_COLORS["head"]
    for r in range(4, 10):
        grid[r][0] = dark
        grid[r][1] = dark
        grid[r][18] = dark
        grid[r][19] = dark
    for c in range(2, 18):
        grid[4][c] = dark
    pulse = "#39ffcf" if (phase // 2) % 2 == 0 else ACCESSORY_COLORS["visor"]
    grid[7][0] = pulse
    grid[7][19] = pulse


def _overlay_cat(grid, phase):
    fur = "#c58f5a"
    for c, r in ((3, 3), (4, 2), (4, 3), (5, 3), (14, 3), (15, 2), (15, 3), (16, 3)):
        grid[r][c] = fur
    for c in (4, 15):
        grid[3][c] = "#ffb0c8"


def _overlay_robot(grid, phase):
    metal = ACCESSORY_COLORS["robot"]
    for r in (6, 10, 12):
        grid[r][3] = metal
        grid[r][16] = metal
    light = "#39ffcf" if (phase // 3) % 2 == 0 else "#ff5f6d"
    grid[11][9] = light
    grid[11][10] = light


def _overlay_ghost(grid, phase):
    sheet = ACCESSORY_COLORS["ghost"]
    for r in range(3, 16):
        for c in range(2, 18):
            if grid[r][c] == "#":
                grid[r][c] = sheet
    for c in range(2, 18):
        grid[15][c] = sheet if (c + phase) % 3 else "."
    for c, r in ((5, 7), (6, 7), (12, 7), (13, 7)):
        grid[r][c] = "#15151f"


def _overlay_racer(grid, phase):
    amber = ACCESSORY_COLORS["helmet"]
    for c in range(3, 17):
        grid[4][c] = amber
        grid[5][c] = amber if (c + phase) % 4 else "#ffd34d"
    for c in range(2, 18):
        grid[6][c] = ACCESSORY_COLORS["visor"]
    for c in (5, 6, 12, 13):
        grid[7][c] = "#f7f7fb"


def _overlay_scientist(grid, phase):
    frame = "#c9d3e0"
    for c in range(4, 8):
        grid[6][c] = frame
        grid[8][c] = frame
    for c in range(11, 15):
        grid[6][c] = frame
        grid[8][c] = frame
    for r in (7,):
        grid[r][4] = frame
        grid[r][7] = frame
        grid[r][11] = frame
        grid[r][14] = frame
    grid[7][9] = frame
    grid[7][10] = frame


def _overlay_cowboy(grid, phase):
    brim = ACCESSORY_COLORS["brim"]
    hat = ACCESSORY_COLORS["hat"]
    for c in range(1, 19):
        grid[3][c] = brim
    for c in range(5, 15):
        grid[1][c] = hat
        grid[2][c] = hat
    for c in (5, 14):
        grid[1][c] = brim
    # kement ipi
    for c in (0, 1):
        grid[13 + (phase % 2)][c] = "#d8b06a"


SHOW_ACCESSORIES = {
    "superman": (_overlay_cape, _overlay_suit),
    "ninja": (_overlay_ninja,),
    "space": (_overlay_space,),
    "dj": (_overlay_headphones,),
    "cat": (_overlay_cat,),
    "robot": (_overlay_robot,),
    "ghost": (_overlay_ghost,),
    "racer": (_overlay_racer,),
    "scientist": (_overlay_scientist,),
    "cowboy": (_overlay_cowboy,),
}


def _apply_legacy_overlays(base_img40, overlays, phase: int, antenna: str = "#39ffcf"):
    """20x20 show/meme overlay'lerini sadece değişen pikseller üzerinden 40x40 HD maskota uygular."""
    base20 = [list(row) for row in _LEGACY_BODY]
    work20 = [list(row) for row in _LEGACY_BODY]
    for overlay in overlays:
        try:
            overlay(work20, int(phase))
        except Exception:
            pass
    for r in range(20):
        for c in range(20):
            if work20[r][c] == base20[r][c]:
                continue
            ch = work20[r][c]
            if ch == "." or ch is None:
                col = None
            elif ch == "c":
                col = antenna
            elif isinstance(ch, str) and ch.startswith("#") and len(ch) == 7:
                col = ch
            else:
                col = PALETTE.get(ch, PALETTE["#"])
            for dr in (0, 1):
                for dc in (0, 1):
                    rr, cc = r * 2 + dr, c * 2 + dc
                    if 0 <= rr < H and 0 <= cc < W:
                        base_img40[rr][cc] = col
    return base_img40


def render_show(
    show: str,
    phase: int = 0,
    eyes: str = "open",
    mouth: str = "smile",
    antenna: str = "#39ffcf",
    legs: str = "stand",
    arms: str = "down",
):
    """Kostümlü maskot karesi (süpermen pelerini, ninja bandı, uzay kaskı...)."""
    img = render_mascot(eyes=eyes, mouth=mouth, antenna=antenna, legs=legs, arms=arms)
    overlays = SHOW_ACCESSORIES.get(str(show or "").lower(), ())
    return _apply_legacy_overlays(img, overlays, phase, antenna=antenna)


# ---------------------------------------------------------------- meme kostümleri
MEME_COLORS = {
    "fire": "#ff7a1a",
    "fire2": "#ffd34d",
    "green": "#3ddc84",
    "gold": "#ffd34d",
    "r": "#ff5f6d",
    "o": "#ff9f43",
    "y": "#ffe066",
    "g": "#4ade80",
    "c": "#4bcffa",
    "p": "#b06ef5",
    "hat": "#3a3a4e",
    "suit": "#3a3a4e",
}


def _meme_fine(grid, phase):
    """'This is fine' — her yer yanıyor ama sakin."""
    for i, c in enumerate((0, 1, 2, 17, 18, 19)):
        h = 5 + ((phase + i) % 4)
        for k in range(h):
            r = 19 - k
            if 0 <= r < len(grid):
                grid[r][c] = MEME_COLORS["fire"] if k < h - 1 else MEME_COLORS["fire2"]


def _meme_stonks(grid, phase):
    """Stonks — yükselen yeşil ok."""
    pts = [(19, 18), (19, 17), (19, 16), (18, 15), (18, 14), (18, 13), (18, 12), (18, 11), (18, 10), (18, 9)]
    for c, r in pts:
        if 0 <= r < len(grid) and 0 <= c < len(grid[0]):
            grid[r][c] = MEME_COLORS["green"]
    # ok başı
    for c, r in ((19, 8), (19, 9), (19, 10)):
        if 0 <= r < len(grid):
            grid[r][c] = MEME_COLORS["green2"] if "green2" in MEME_COLORS else MEME_COLORS["green"]


def _meme_doge(grid, phase):
    """Doge — 'such wow' altın parıltılar."""
    spots = [(1, 5), (18, 6), (2, 13), (17, 14), (9, 2), (10, 1), (0, 9), (19, 10)]
    for i, (c, r) in enumerate(spots):
        if (phase + i) % 2 == 0 and 0 <= r < len(grid) and 0 <= c < len(grid[0]):
            grid[r][c] = MEME_COLORS["gold"]
            if c + 1 < len(grid[0]):
                grid[r][c + 1] = MEME_COLORS["gold"]


def _meme_nyan(grid, phase):
    """Nyan — sol yanda gökkuşağı izi."""
    bands = [MEME_COLORS["r"], MEME_COLORS["o"], MEME_COLORS["y"], MEME_COLORS["g"], MEME_COLORS["c"]]
    for i, color in enumerate(bands):
        r0 = 7 + i * 2
        shift = (phase + i) % 2
        for c in (0, 1):
            if 0 <= r0 + shift < len(grid):
                grid[r0 + shift][c] = color


def _meme_drake(grid, phase):
    """Drake — hayır derken el yukarı, evet derken aşağı."""
    up = (phase // 2) % 2 == 0
    if up:
        for r in range(6, 11):
            grid[r][0] = "a"
            grid[r][1] = "a"
        grid[5][0] = "m"
        grid[5][1] = "m"
    else:
        for r in range(10, 15):
            grid[r][0] = "a"
            grid[r][1] = "a"
        grid[14][0] = "m"
        grid[14][1] = "m"


def _meme_troll(grid, phase):
    """Trollface — sırıtış ve kıvırcık saç."""
    for c, r in ((3, 4), (4, 3), (15, 3), (16, 4)):
        if 0 <= r < len(grid):
            grid[r][c] = "#8b8bb0"
    for c in (6, 7, 12, 13):
        grid[11][c] = "#4a4a66"
        grid[12][c] = "#4a4a66"


def _meme_rage(grid, phase):
    """Rage — damarlar ve sıkılı yumruk."""
    for c, r in ((2, 6), (2, 7), (17, 6), (17, 7), (1, 9), (18, 9)):
        if 0 <= r < len(grid):
            grid[r][c] = MEME_COLORS["r"]
    for i in range(2):
        grid[13 + i][1] = "m"
        grid[13 + i][18] = "m"


def _meme_coffin(grid, phase):
    """Coffin dance — silindir şapka ve dans eden bacaklar."""
    for c in range(6, 14):
        grid[1][c] = MEME_COLORS["hat"]
    for c in range(5, 15):
        grid[2][c] = MEME_COLORS["hat"]
        grid[3][c] = MEME_COLORS["hat"]
    for c in range(4, 16):
        grid[4][c] = "#6b6b8a"
    swing = phase % 2
    for x in (4, 12):
        base = 16
        for k in range(3):
            rr = base + k
            if 0 <= rr < len(grid):
                grid[rr][x] = "o"
                grid[rr][x + 1] = "#"
                grid[rr][x + 2] = "#"
                grid[rr][x + 3] = "o"
        foot = x + (1 if swing else 2)
        if 19 < len(grid):
            grid[19][foot] = "o"
            grid[19][foot + 1] = "o"


def _meme_chad(grid, phase):
    """Gigachad — keskin çene ve takım elbise yakası."""
    for c in (9, 10):
        grid[14][c] = "m"
    for c in (8, 11):
        grid[13][c] = "m"
    for c in (3, 16):
        grid[6][c] = "m"
        grid[7][c] = "m"


def _meme_cheems(grid, phase):
    """Cheems — sarkık kulaklar ve üzgün bakış."""
    for _i, (c, r) in enumerate(((1, 6), (1, 7), (1, 8), (18, 6), (18, 7), (18, 8))):
        if 0 <= r < len(grid):
            grid[r][c] = "#d9a066"


MEME_ACCESSORIES = {
    "fine": _meme_fine,
    "stonks": _meme_stonks,
    "doge": _meme_doge,
    "nyan": _meme_nyan,
    "drake": _meme_drake,
    "troll": _meme_troll,
    "rage": _meme_rage,
    "coffin": _meme_coffin,
    "chad": _meme_chad,
    "cheems": _meme_cheems,
}


def render_meme(
    meme: str,
    phase: int = 0,
    eyes: str = "open",
    mouth: str = "smile",
    antenna: str = "#39ffcf",
    legs: str = "stand",
    arms: str = "down",
):
    """Meme karesi: konuşan maskot + meme aksesuarı."""
    img = render_mascot(eyes=eyes, mouth=mouth, antenna=antenna, legs=legs, arms=arms)
    overlay = MEME_ACCESSORIES.get(str(meme or "").lower())
    overlays = (overlay,) if overlay else ()
    return _apply_legacy_overlays(img, overlays, phase, antenna=antenna)


GHOST = [
    "c...........",
    "cc..........",
    "ccc.........",
    "cccc........",
    "ccccc.......",
    "cccccc......",
    "ccccccc.....",
    "cccccccc....",
    "ccccccc.....",
    "ccccc.......",
    "cc.cc.......",
    "c...cc......",
    "....cc......",
]


def render_ghost(color: str = "#39ffcf"):
    return [[color if ch == "c" else None for ch in row] for row in GHOST]
