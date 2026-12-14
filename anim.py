"""Create an animated GIF of a four-part marker production line.

Run with: python marker_animation.py
Output: marker_production_line.gif in the same folder.

The diagram is a teaching simulation. Random defects are shown falling away at
component QC, and occasional assembly defects are rejected at final QC.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


WIDTH, HEIGHT = 960, 540
SCALE = 2
FRAMES = 240
FPS = 20
SPEED = 2.5
BACKGROUND = "#f7f9fc"
INK = "#20242a"
MUTED = "#b8c0ca"

PARTS = ("tip", "ink tube", "body", "cap")
PART_COLORS = {
    "tip": "#ad75d4",
    "ink tube": "#4e9be8",
    "body": "#37b77a",
    "cap": "#ed7e72",
    "marker": "#e4a13b",
}
LANE_Y = {"tip": 145, "ink tube": 207, "body": 269, "cap": 331}
MAKER_X, QC_X, BIN_X = 300, 360, 422
ASSEMBLY_X, FINAL_QC_X, PACK_X, SHIPPED_X = 500, 559, 622, 685
ASSEMBLY_Y = 238


@dataclass
class MovingItem:
    kind: str
    x: float
    y: float
    stage: str
    defective: bool = False
    part: str = "marker"
    target_x: float = 0
    target_y: float = 0


def load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = (
        [r"C:\Windows\Fonts\arialbd.ttf", r"C:\Windows\Fonts\segoeuib.ttf"]
        if bold else
        [r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\segoeui.ttf"]
    )
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size * SCALE)
        except OSError:
            pass
    return ImageFont.load_default()


FONT_TITLE = load_font(20, True)
FONT_STATION = load_font(10, True)
FONT_SMALL = load_font(9, True)
FONT_COUNTER = load_font(13, True)


def xy(point: tuple[float, float]) -> tuple[int, int]:
    return round(point[0] * SCALE), round(point[1] * SCALE)


def draw_box(draw: ImageDraw.ImageDraw, x: int, y: int, w: int, h: int,
             label: str, fill: str, font: ImageFont.ImageFont = FONT_STATION) -> None:
    x1, y1 = xy((x - w / 2, y - h / 2))
    x2, y2 = xy((x + w / 2, y + h / 2))
    draw.rounded_rectangle((x1, y1, x2, y2), radius=3 * SCALE,
                           fill=fill, outline="#30343a", width=2 * SCALE)
    lines = label.split("\n")
    line_heights = [draw.textbbox((0, 0), s, font=font)[3] for s in lines]
    total_h = sum(line_heights) + (len(lines) - 1) * 2 * SCALE
    top = y * SCALE - total_h // 2
    for line, line_h in zip(lines, line_heights):
        bbox = draw.textbbox((0, 0), line, font=font)
        text_w = bbox[2] - bbox[0]
        draw.text((x * SCALE - text_w // 2, top), line, fill=INK, font=font)
        top += line_h + 2 * SCALE


def draw_background() -> Image.Image:
    image = Image.new("RGB", (WIDTH * SCALE, HEIGHT * SCALE), BACKGROUND)
    d = ImageDraw.Draw(image)
    d.text((WIDTH * SCALE // 2, 52 * SCALE), "Marker Production Line",
           fill="#22262b", font=FONT_TITLE, anchor="mm")

    # Conveyor paths behind the equipment.
    for part in PARTS:
        y = LANE_Y[part]
        d.line([xy((MAKER_X + 19, y)), xy((BIN_X - 16, y))], fill=MUTED, width=2 * SCALE)
        d.line([xy((BIN_X + 16, y)), xy((ASSEMBLY_X - 30, ASSEMBLY_Y))],
               fill=MUTED, width=2 * SCALE)
    for a, b in ((ASSEMBLY_X + 29, FINAL_QC_X - 20),
                 (FINAL_QC_X + 20, PACK_X - 20),
                 (PACK_X + 20, SHIPPED_X - 25)):
        d.line([xy((a, ASSEMBLY_Y)), xy((b, ASSEMBLY_Y))], fill=MUTED, width=2 * SCALE)

    # Four component lanes.
    for part in PARTS:
        y = LANE_Y[part]
        draw_box(d, MAKER_X, y, 44, 31, f"Make\n{part}", "#fff0c8")
        draw_box(d, QC_X, y, 35, 31, "QC", "#cfe6fb")
        draw_box(d, BIN_X, y, 34, 31, "Bin", "#fff6c8")

    draw_box(d, ASSEMBLY_X, ASSEMBLY_Y, 58, 158, "Assembly", "#fde1df")
    draw_box(d, FINAL_QC_X, ASSEMBLY_Y, 41, 31, "Final\nQC", "#cfe6fb")
    draw_box(d, PACK_X, ASSEMBLY_Y, 40, 31, "Pack", "#d8f0df")
    draw_box(d, SHIPPED_X, ASSEMBLY_Y, 50, 188, "Shipped", "#e6f4e8")

    # Captions make the part lanes easier to read.
    d.text(xy((BIN_X, 366)), "Good parts", fill="#626b75", font=FONT_SMALL, anchor="mm")
    return image


class Simulation:
    def __init__(self) -> None:
        random.seed(42)
        self.items: list[MovingItem] = []
        self.bins = {name: 0 for name in PARTS}
        self.timers = {name: random.randint(0, 18) for name in PARTS}
        self.made = {name: 0 for name in PARTS}
        self.rejected = 0
        self.shipped = 0
        self.arrivals = 0
        self.assembly_busy = False
        self.shipped_dots: list[tuple[int, int]] = []

    def spawn(self) -> None:
        for part in PARTS:
            self.timers[part] -= 1
            if self.timers[part] <= 0:
                self.made[part] += 1
                self.items.append(MovingItem(
                    kind="component", part=part,
                    x=MAKER_X + 22, y=LANE_Y[part], stage="to_qc",
                    defective=random.random() < 0.06,
                ))
                self.timers[part] = random.randint(24, 40)

    def move(self) -> None:
        remove: list[MovingItem] = []
        for item in self.items:
            if item.kind == "component":
                if item.stage == "to_qc":
                    item.x += SPEED
                    if item.x >= QC_X:
                        item.stage = "falling" if item.defective else "to_bin"
                elif item.stage == "to_bin":
                    item.x += SPEED
                    if item.x >= BIN_X:
                        self.bins[item.part] += 1
                        remove.append(item)
                elif item.stage == "falling":
                    item.y += SPEED * 1.6
                    if item.y > 386:
                        self.rejected += 1
                        remove.append(item)
                elif item.stage == "to_assembly":
                    dx, dy = item.target_x - item.x, item.target_y - item.y
                    distance = math.hypot(dx, dy)
                    if distance <= SPEED:
                        self.arrivals += 1
                        remove.append(item)
                    else:
                        item.x += SPEED * dx / distance
                        item.y += SPEED * dy / distance
            else:
                item.x += SPEED
                if item.stage == "to_final_qc" and item.x >= FINAL_QC_X:
                    if item.defective:
                        self.rejected += 1
                        remove.append(item)
                    else:
                        item.stage = "to_pack"
                elif item.stage == "to_pack" and item.x >= PACK_X:
                    item.stage = "to_ship"
                elif item.stage == "to_ship" and item.x >= SHIPPED_X:
                    self.shipped += 1
                    col, row = (self.shipped - 1) % 4, (self.shipped - 1) // 4
                    self.shipped_dots.append((SHIPPED_X - 13 + col * 8, ASSEMBLY_Y - 15 + row * 11))
                    remove.append(item)

        for item in remove:
            if item in self.items:
                self.items.remove(item)

    def assemble(self, frame: int) -> None:
        moving = any(i.kind == "component" and i.stage == "to_assembly" for i in self.items)
        if not moving and not self.assembly_busy and all(self.bins[p] > 0 for p in PARTS) and frame % 12 == 0:
            self.assembly_busy = True
            for part in PARTS:
                self.bins[part] -= 1
                self.items.append(MovingItem(
                    kind="component", part=part, x=BIN_X, y=LANE_Y[part],
                    stage="to_assembly", target_x=ASSEMBLY_X, target_y=ASSEMBLY_Y,
                ))
        if self.arrivals >= 4:
            self.arrivals -= 4
            self.assembly_busy = False
            self.items.append(MovingItem(
                kind="marker", part="marker", x=ASSEMBLY_X + 29, y=ASSEMBLY_Y,
                stage="to_final_qc", defective=random.random() < 0.025,
            ))

    def render(self, frame: int, background: Image.Image) -> Image.Image:
        self.spawn()
        self.move()
        self.assemble(frame)
        image = background.copy()
        d = ImageDraw.Draw(image)

        # Parts in motion. Rejected parts fall below their QC station.
        for item in self.items:
            x, y = xy((item.x, item.y))
            if item.kind == "marker":
                # Small marker silhouette with a visible cap end.
                d.rounded_rectangle((x - 12 * SCALE, y - 5 * SCALE,
                                     x + 12 * SCALE, y + 5 * SCALE),
                                    radius=4 * SCALE, fill=PART_COLORS["marker"],
                                    outline="#343434", width=2 * SCALE)
                d.line((x - 8 * SCALE, y, x + 7 * SCALE, y), fill="#fff1d2", width=2 * SCALE)
                d.rectangle((x + 7 * SCALE, y - 4 * SCALE,
                              x + 11 * SCALE, y + 4 * SCALE), fill="#cc7742")
            else:
                r = 6 * SCALE
                color = PART_COLORS[item.part]
                d.ellipse((x - r, y - r, x + r, y + r), fill=color,
                          outline="#333333", width=2 * SCALE)

        # Small colored dots in the bins show inventory.
        for part in PARTS:
            for i in range(min(self.bins[part], 5)):
                bx = BIN_X + (-7 + (i % 3) * 7)
                by = LANE_Y[part] + 8 + (i // 3) * 7
                x, y = xy((bx, by))
                r = 3 * SCALE
                d.ellipse((x - r, y - r, x + r, y + r), fill=PART_COLORS[part], outline="#333")

        for sx, sy in self.shipped_dots[-28:]:
            x, y = xy((sx, sy))
            d.rounded_rectangle((x - 5 * SCALE, y - 3 * SCALE,
                                 x + 5 * SCALE, y + 3 * SCALE),
                                radius=2 * SCALE, fill=PART_COLORS["marker"], outline="#555")

        made = self.made
        text = (f"Made:  tips {made['tip']}   ink tubes {made['ink tube']}   "
                f"bodies {made['body']}   caps {made['cap']}       "
                f"Rejected: {self.rejected}       Shipped: {self.shipped}")
        d.text(xy((WIDTH / 2, 430)), text, fill="#111820", font=FONT_COUNTER, anchor="mm")
        return image.resize((WIDTH, HEIGHT), Image.Resampling.LANCZOS)


def main() -> None:
    background = draw_background()
    simulation = Simulation()
    frames = [simulation.render(frame, background) for frame in range(FRAMES)]
    output = Path(__file__).with_name("marker_production_line.gif")
    frames[0].save(output, save_all=True, append_images=frames[1:],
                   duration=1000 // FPS, loop=0, optimize=True)
    print(f"Saved animation to {output}")


if __name__ == "__main__":
    main()
