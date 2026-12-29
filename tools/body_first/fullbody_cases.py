"""Build synchronized review boards and numerical checks from recorded diagnostics."""

import hashlib
import json
import os
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

d = Path(os.environ["D"])
config = json.loads((d / "selection.json").read_text())
font = ImageFont.truetype(
    os.getenv("OPENFIGURA_REVIEW_FONT", "/System/Library/Fonts/STHeiti Medium.ttc"), 21
)
small = font.font_variant(size=18)
names = {"young": "小满", "senior": "银围巾", "scout": "轻型机甲", "titan": "重型机甲"}
report = {
    "visual_approval": "pending",
    "cases": {},
    "fps": 24,
    "frames": 120,
    "limits": "11 region pairs, integer samples only. Mixed triangles, upper arms and within-region intersections are not tested.",
}
rows = {}


def hash_file(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def image(path, size):
    with Image.open(path) as im:
        return im.convert("RGB").resize(size, Image.Resampling.LANCZOS)


def board(keys, columns, name):
    board = Image.new("RGB", (300 * len(columns), 400 * len(keys) + 54), "#172836")
    draw = ImageDraw.Draw(board)
    for col, (label, file) in enumerate(columns):
        draw.text((col * 300 + 150, 27), label, font=font, anchor="mm", fill="white")
        for row, key in enumerate(keys):
            if file == "input":
                im = Image.open(d / f"{key}.png").convert("RGBA")
                im.thumbnail((290, 390), Image.Resampling.LANCZOS)
                pic = Image.new("RGB", (300, 400), "#ebeef0")
                pic.paste(im, ((300 - im.width) // 2, (400 - im.height) // 2), im)
            else:
                path = (d / key / "static.png") if file == "static" else d / config[key][0] / file
                pic = image(path, (300, 400))
            board.paste(pic, (col * 300, 54 + row * 400))
    board.save(d / name)


for n, (loc, result) in config.items():
    a = json.loads((d / result).read_text())
    directory = d / "tasks" / n / a["directory"]
    assert hash_file(d / loc / "motion.glb") == a["motion_sha256"]
    assert hash_file(directory / "audit.json") == a["audit_sha256"]
    assert hash_file(d / "tasks" / n / "artifacts/model.glb") == a["source_sha256"]
    rows[n] = json.loads((directory / "audit.json").read_text())["frames"][:120]
    im1, im2 = [
        np.asarray(Image.open(f).convert("RGB"), float)
        for f in (d / n / "static.png", d / loc / "rest.png")
    ]
    check = dict(
        status=a["status"],
        source_sha256=a["source_sha256"],
        binding=a["binding"],
        audit=a["audit"],
        rest_mae=float(abs(im1 - im2).mean()),
        by_clip={},
    )
    for clip, i, j in [("walk", 0, 48), ("squat", 48, 86), ("raise", 86, 120)]:
        r = rows[n][i:j]
        check["by_clip"][clip] = dict(
            contacts=sum(any(t["contacts"].values()) for t in r),
            total_pairs=sum(sum(t["contacts"].values()) for t in r),
            doubled=max(t["doubled_edges"] for t in r),
            floor=max(abs(t["floor"]) for t in r),
        )
    check.update(
        candidate=loc,
        motion_sha256=a["motion_sha256"],
        diagnostic=str(directory.relative_to(d)),
        solver_sha256=a["solver_sha256"],
        audit_sha256=a["audit_sha256"],
        audit_worker=a["audit_worker"],
    )
    if n in ("scout", "titan"):
        gen = json.loads((d / f"{n}-gen.json").read_text())
        assert gen["input_sha256"] == hash_file(d / f"{n}.png")
        assert gen["output_sha256"] == a["source_sha256"]
        check["generation"] = {
            k: gen[k] for k in ("wall_seconds", "backend", "input_sha256", "output_sha256")
        }
    report["cases"][n] = check
(d / "report.json").write_text(json.dumps(report, indent=2))
board(
    ["scout", "titan"],
    [
        ("原始设计", "input"),
        ("静态高模", "static"),
        ("原地走路", "oblique-9.png"),
        ("深蹲", "oblique-66.png"),
        ("抬手", "front-102.png"),
    ],
    "mechs.png",
)
board(
    ["young", "senior"],
    [
        ("原始高模", "static"),
        ("绑定后", "rest.png"),
        ("原地走路", "oblique-9.png"),
        ("深蹲", "oblique-66.png"),
        ("抬手", "oblique-102.png"),
    ],
    "people.png",
)
(d / "frames").mkdir(exist_ok=True)
for frame in range(120):
    board_img = Image.new("RGB", (1440, 592), "#152838")
    draw = ImageDraw.Draw(board_img)
    for column, (n, (loc, _)) in enumerate(config.items()):
        path = d / loc / "frames" / f"frame-{frame:03}.png"
        pic = image(path, (360, 480))
        board_img.paste(pic, (360 * column, 56))
        x = 360 * column + 180
        row = rows[n][frame]
        count = sum(row["contacts"].values())
        draw.text((x, 28), names[n], font=font, anchor="mm", fill="white")
        draw.text(
            (x, 564),
            f"相交面配对 {count}    边长超 2 倍 {row['doubled_edges']}",
            font=small,
            anchor="mm",
            fill="#ffc47b" if count or row["doubled_edges"] else "#b6ead9",
        )
    board_img.save(d / "frames" / f"{frame:03}.png")
