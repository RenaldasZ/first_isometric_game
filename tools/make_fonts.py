"""Makes the fonts of the game a little bolder, so they are easy to read over grass and sand.

Needs: pip install fonttools
Run from the project root, with a folder that has Alegreya[wght].ttf and Cinzel[wght].ttf
from https://github.com/google/fonts (saved as Alegreya.ttf and Cinzel.ttf):

    python tools/make_fonts.py FOLDER
"""
import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont

FONTS = Path(__file__).resolve().parents[1] / "assets" / "fonts"
BOLDNESS = {"Alegreya": 500, "Cinzel": 700}  # 400 is usual, 700 is bold


def use_tall_digits(font: TTFont) -> None:
    """Alegreya's usual 0 and 1 look like the letters o and i; it also has digits as tall as capitals."""
    table = font["GSUB"].table
    numbers = {
        number for feature in table.FeatureList.FeatureRecord if feature.FeatureTag == "lnum"
        for number in feature.Feature.LookupListIndex
    }
    tall = {}
    for number in numbers:
        for part in table.LookupList.Lookup[number].SubTable:
            tall.update(getattr(part, "ExtSubTable", part).mapping)
    for letters in font["cmap"].tables:
        if not letters.isUnicode():
            continue
        for digit in map(ord, "0123456789"):
            if letters.cmap.get(digit) in tall:
                letters.cmap[digit] = tall[letters.cmap[digit]]


def main() -> None:
    source = Path(sys.argv[1])
    for name, boldness in BOLDNESS.items():
        font = instantiateVariableFont(TTFont(source / f"{name}.ttf"), {"wght": boldness})
        if name == "Alegreya":
            use_tall_digits(font)
        font.save(FONTS / f"{name}.ttf")


if __name__ == "__main__":
    main()
