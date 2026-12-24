"""Проверка снимков с однотонными полями до вставки в журнал или PDF.

Запуск: python3 scratchpad/probes/check_capture_corners.py снимок.png [снимок.webp ...]
Для каждого угла сравниваем маленький квадрат с фоном вдоль обеих сторон.
"""
import argparse
from statistics import median
from PIL import Image, ImageStat


def corners(image):
    image = image.convert("RGBA")
    w, h = image.size
    if min(w, h) < 40:
        raise ValueError("Для проверки нужен снимок не меньше 40 × 40")
    step = min(48, min(w, h) // 10)
    size = max(2, step // 8)
    for name, x, y, dx, dy in [
        ("верхний левый", 0, 0, 1, 1), ("верхний правый", w-size, 0, -1, 1),
        ("нижний левый", 0, h-size, 1, -1), ("нижний правый", w-size, h-size, -1, -1)
    ]:
        def sample(i, j):
            return ImageStat.Stat(image.crop((i, j, i+size, j+size))).median
        corner = sample(x, y)
        refs = [sample(x+dx*d, y) for d in (step, 2*step, 3*step)]
        refs += [sample(x, y+dy*d) for d in (step, 2*step, 3*step)]
        background = [median(channel) for channel in zip(*refs)]
        if max(abs(a-b) for a, b in zip(corner, background)) > 20:
            yield name


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="+")
    failed = False
    for path in parser.parse_args().files:
        with Image.open(path) as img:
            errors = list(corners(img))
        print(path, "Проверить: " + ", ".join(errors) if errors else "OK")
        failed |= bool(errors)
    raise SystemExit(int(failed))
