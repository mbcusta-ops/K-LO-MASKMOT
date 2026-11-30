from __future__ import annotations

from pathlib import Path

from PIL import Image

import sprites

BASE = Path(__file__).resolve().parent
SIZES = [16, 24, 32, 48, 64, 128, 256]


def build(size: int) -> Image.Image:
    grid = sprites.render_mascot("happy", "smile", "#39ffcf")
    rows, cols = len(grid), len(grid[0])
    cell = 8
    base = Image.new("RGBA", (cols * cell, rows * cell), (0, 0, 0, 0))
    px = base.load()
    for r, row in enumerate(grid):
        for c, color in enumerate(row):
            if not color:
                continue
            rgb = tuple(int(color[i : i + 2], 16) for i in (1, 3, 5))
            for y in range(r * cell, (r + 1) * cell):
                for x in range(c * cell, (c + 1) * cell):
                    px[x, y] = (*rgb, 255)
    return base.resize((size, size), Image.NEAREST)


def main() -> None:
    frames = [build(s) for s in SIZES]
    frames[-1].save(BASE / "mascot.png")
    frames[-1].save(BASE / "mascot.ico", sizes=[(s, s) for s in SIZES])
    print("wrote", BASE / "mascot.ico")


if __name__ == "__main__":
    main()
