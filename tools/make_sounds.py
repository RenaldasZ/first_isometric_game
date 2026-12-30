"""Makes the sounds of the game: cuts them out of recordings, and builds from nothing those that nobody recorded.

Needs only Python and ffmpeg. Run from the project root:
    python tools/make_sounds.py folder_with_recordings assets/sounds

The recordings are by Joseph Sardin and others from https://bigsoundbank.com (CC0, free to use in games).
The bears are by the U.S. National Park Service (Jennifer Jerrett, public domain in the USA):
commons.wikimedia.org/wiki/File:Yellowstone_sound_library_-_Grizzly_Bears_Roar_-_001.mp3
The wolves are by the U.S. National Park Service & MSU Acoustic Atlas / Jennifer Jerrett (public domain), saved as
chorus.mp3: www.nps.gov/yell/learn/photosmultimedia/sounds-wolves.htm ("Chorus of Wolves").
They growl with the voice of a dog, growl.mp3: freesound.org/s/479633 by craigsmith (CC0),
and yelp with another one, yelp.mp3: freesound.org/s/163280 by TobiasKosmos (CC BY 4.0).
The bees are by Felix Blume (CC0): hive.wav is freesound.org/s/568218, and bee.wav is freesound.org/s/569132.
The sheep are all CC0: meadow.wav is freesound.org/s/210511 by Yuval, bleat.wav is freesound.org/s/428103 by Garuda1982,
norway_3.wav and norway_4.wav are freesound.org/s/710298 and 710299 by michaelperfect.
The numbers in RECORDINGS below are the numbers of the sounds there: bigsoundbank.com/UPLOAD/ogg/1253.ogg.

A sound is a list of numbers from -1 to 1, RATE of them for every second: where the loudspeaker is at that moment.
"""
import random
import subprocess
import sys
from array import array
from math import cos, exp, pi, sin, tanh
from pathlib import Path

RATE = 44100
Sound = list[float]
rng = random.Random(7)

# name in the game: file, and where the pieces start (seconds), how long they are, and ffmpeg filters.
# Several pieces become name_1, name_2...: the game picks one by chance, so it never sounds like a machine.
RECORDINGS = {
    "step": ("1253.ogg", (3.12, 4.08, 5.98, 7.00, 8.95, 9.95), 0.30, "highpass=120"),
    "pull": ("0990.ogg", (3.15, 7.35, 8.40, 14.45), 0.55, "highpass=100"),
    "hay": ("0497.ogg", (0.05, 2.75, 5.35, 6.05, 7.40), 0.60, "highpass=150"),
    "eat": ("0407.ogg", (0.0,), 3.4, "highpass=100"),
    "whoosh": ("1797.ogg", (0.12,), 0.33, ""),
    "hit": ("0105.ogg", (0.77,), 0.28, "bandreject=f=500:width_type=h:w=120"),  # without the hum of the room
    "fall": ("2452.ogg", (0.05,), 0.65, "lowpass=2500"),  # the hero falls on grass, not on tiles
    "thunder": ("2718.ogg", (0.25,), 11.0, ""),
    "gulls": ("2573.ogg", (9.9, 15.0, 109.0), 4.6, "highpass=900,highpass=900"),  # without the engines of the harbor
}
# These play again and again without a pause: file, start, length, filters, how loud on average.
LOOPS = {
    "waves": ("1446.mp3", 60.0, 40.0, "", 0.10),
    "fire": ("0988.ogg", 4.0, 26.0, "highpass=80,volume=20dB,alimiter=limit=0.7", 0.07),
    "night": ("1880.ogg", 248.75, 40.0, "highpass=200,lowpass=6500", 0.06),  # field crickets
    "forest_birds": ("2749.ogg", 135.0, 60.0, "highpass=500,lowpass=8000", 0.05),  # the calmer half of the recording
    "stream": ("0823.ogg", 20.0, 40.0, "highpass=120,lowpass=9000", 0.08),
    "bees": ("hive.wav", 42.3, 7.2, "highpass=150,highpass=150,adeclick=t=4,alimiter=limit=0.5:level=0", 0.08),  # a quiet place without knocks
}
# The voices of the roar: file, start, how many times slower, how loud.
ROAR_VOICES = (
    ("2106.ogg", 11.72, 1.75, 1.0),  # a man who growls like a monster gives the shape: it opens and closes
    ("2106.ogg", 6.20, 1.45, 0.3),
    ("0486.ogg", 2.05, 1.60, 0.45),  # roughness
    ("grizzly.mp3", 2.20, 1.50, 0.6),  # two bears give the depth
)
# The voice of a boar: file, start, how long, how many times higher.
BOAR_VOICES = {
    "grunt": (("2106.ogg", 6.20, 0.42, 1.35), ("2106.ogg", 11.80, 0.36, 1.25), ("2106.ogg", 12.10, 0.50, 1.45)),
    "snort": (("grizzly.mp3", 2.25, 0.75, 1.55), ("grizzly.mp3", 2.60, 0.70, 1.70), ("0486.ogg", 2.10, 0.70, 1.35)),
}
# The voices of the wolves: file, starts, length, how many times lower, filters, and how long it swells and fades.
WOLF_VOICES = {
    "howl": ("chorus.mp3", (5.1, 20.6, 63.6, 75.0), 9.2, 1.0, "highpass=250,lowpass=2500", 1.0, 2.5),
    "growl": ("growl.mp3", (18.05, 31.9, 36.6, 44.7, 56.85), 1.15, 1.2, "highpass=60,lowpass=5000", 0.15, 0.45),
    "yelp": ("yelp.mp3", (0.17,), 0.42, 1.2, "highpass=250", 0.02, 0.2),
}
# Single bees that fly past: where each one starts, and how long it is.
BEES = ("bee.wav", ((10.05, 2.1), (22.25, 1.3), (24.5, 1.6), (28.3, 1.1), (33.65, 1.1)), "highpass=150,highpass=150,adeclick=t=4")
# Three voices of sheep: file, start and length of every bleat.
SHEEP_VOICES = {
    "bleat_low": (("bleat.wav", 0.82, 1.68), ("bleat.wav", 6.86, 1.30), ("bleat.wav", 10.46, 1.60)),
    "bleat_middle": (("meadow.wav", 1.27, 1.25), ("meadow.wav", 6.00, 1.20), ("meadow.wav", 12.92, 1.02), ("meadow.wav", 21.56, 1.28)),
    "bleat_high": (("norway_3.wav", 0.02, 1.45), ("norway_4.wav", 0.17, 1.60)),
}
JOIN = 2.0  # seconds in which the end of a loop turns into its beginning


# --- Tools ---

def read(path: Path, filters: str, start: float, length: float) -> list[Sound]:
    """Both channels of a part of a recording."""
    command = ["ffmpeg", "-v", "error", "-i", str(path)]
    if filters:
        command += ["-af", filters]
    result = subprocess.run([*command, "-ac", "2", "-ar", str(RATE), "-f", "f32le", "-"], capture_output=True, check=True)
    values = array("f", result.stdout)
    first, last = int(start * RATE) * 2, int((start + length) * RATE) * 2
    assert len(values) >= last, f"{path.name} is too short"
    return [list(values[first:last:2]), list(values[first + 1:last:2])]


def save(name: str, *channels: Sound) -> None:
    values = array("f", [value for moment in zip(*channels) for value in moment])
    target = OUT / f"{name}.ogg"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "f32le", "-ar", str(RATE), "-ac", str(len(channels)), "-i", "-",
         "-c:a", "libvorbis", "-q:a", "4", str(target)],
        input=values.tobytes(), check=True,
    )
    print(f"{name:10} {len(channels[0]) / RATE:5.1f} s {target.stat().st_size // 1024:4} KB")


def to_mono(channels: list[Sound]) -> Sound:
    return [sum(moment) / len(moment) for moment in zip(*channels)]


def fade(sound: Sound, start: float, end: float) -> Sound:
    """Quiet at both ends, otherwise a click is heard. start and end are in seconds."""
    count, first, last = len(sound), max(start * RATE, 1), max(end * RATE, 1)
    return [value * min(i / first, 1) * min((count - i) / last, 1) ** 1.5 for i, value in enumerate(sound)]


def as_loud_as(sound: Sound, peak: float = 0.8) -> Sound:
    highest = max(map(abs, sound))
    return [value * peak / highest for value in sound]


def make_loop(sound: Sound) -> Sound:
    """The end is mixed into the beginning, so no seam is heard."""
    join = int(JOIN * RATE)
    body, tail = sound[:-join], sound[-join:]
    for i in range(join):
        part = i / join * pi / 2
        body[i] = body[i] * sin(part) + tail[i] * cos(part)
    return body


def average(sound: Sound) -> float:
    return (sum(value * value for value in sound) / len(sound)) ** 0.5


def resonate(sound: Sound, pitch, sharpness: float) -> Sound:
    """Keep only what is near this pitch, like a mouth or a pipe does. pitch is a function of seconds."""
    result, y1, y2, x1, x2 = [], 0.0, 0.0, 0.0, 0.0
    for i, x in enumerate(sound):
        if i % 64 == 0:
            angle = 2 * pi * pitch(i / RATE) / RATE
            width = sin(angle) / (2 * sharpness)
            a, b, c = width / (1 + width), 2 * cos(angle) / (1 + width), (1 - width) / (1 + width)
        y = a * (x - x2) + b * y1 - c * y2
        x1, x2, y1, y2 = x, x1, y, y1
        result.append(y)
    return result


def soften(sound: Sound, pitch: float) -> Sound:
    """Everything higher than this pitch becomes quieter."""
    part, now, result = 1 - exp(-2 * pi * pitch / RATE), 0.0, []
    for value in sound:
        now += (value - now) * part
        result.append(now)
    return result


def add_echo(sound: Sound, echoes: tuple[tuple[float, float], ...], length: float) -> Sound:
    """echoes: after how many seconds, and how loud. They are duller than the sound itself."""
    result = sound + [0.0] * (int(length * RATE) - len(sound))
    dull = soften(sound, 900)
    for delay, loudness in echoes:
        first = int(delay * RATE)
        for i, value in enumerate(dull[:len(result) - first]):
            result[first + i] += value * loudness
    return result


def between(points: tuple[tuple[float, float], ...], t: float) -> float:
    """A line through these points (seconds, value)."""
    for (t0, v0), (t1, v1) in zip(points, points[1:]):
        if t < t1:
            return v0 + (v1 - v0) * max(t - t0, 0) / (t1 - t0)
    return points[-1][1]


def slower(sound: Sound, times: float) -> Sound:
    """Also lower: that makes everything sound bigger."""
    result = []
    for i in range(int((len(sound) - 1) * times)):
        place = i / times
        first = int(place)
        result.append(sound[first] + (sound[first + 1] - sound[first]) * (place - first))
    return result


def noise(length: float) -> Sound:
    return [rng.uniform(-1, 1) for _ in range(int(length * RATE))]


# --- Sounds that nobody recorded ---

def make_roar() -> Sound:
    """Real throats, slowed down until they belong to a giant, all at once: that is how monsters of films are made."""
    length = 1.6
    loud = ((0, 0), (0.12, 0.8), (0.40, 1), (0.95, 0.9), (length, 0))
    voice = [0.0] * int(length * RATE)
    for file, start, times, loudness in ROAR_VOICES:
        part = slower(to_mono(read(RECORDED / file, "highpass=40", start, length / times + 0.01)), times)
        now = average(part)
        voice = [a + b * loudness / now for a, b in zip(voice, part)]
    now = average(voice)
    voice = [tanh(0.55 * value / now) * between(loud, i / RATE) for i, value in enumerate(voice)]
    return fade(add_echo(voice, ((0.11, 0.30), (0.23, 0.24), (0.39, 0.17), (0.61, 0.10)), 2.6), 0.005, 0.8)


def make_boar_voice(file: str, start: float, length: float, higher: float, flutter: float) -> Sound:
    """A growl becomes a boar: higher, through the nose, and cut into quick pushes of breath."""
    voice = slower(to_mono(read(RECORDED / file, "highpass=60", start, length)), 1 / higher)
    nose = as_loud_as(resonate(voice, lambda t: 620, 1.6), 1.0)
    chest = as_loud_as(soften(voice, 380), 1.0)
    result, lasts = [], len(voice) / RATE
    for i, (high, low) in enumerate(zip(nose, chest)):
        t = i / RATE
        push = 0.45 + 0.55 * max(0, sin(2 * pi * flutter * t)) ** 0.6
        result.append(tanh(1.5 * (0.6 * high + low)) * push * sin(pi * min(t / lasts, 1) ** 0.6))
    return fade(result, 0.008, 0.10)


def make_wolf_voices() -> None:
    for name, (file, starts, length, lower, filters, swells, fades) in WOLF_VOICES.items():
        for number, start in enumerate(starts, 1):
            voice = slower(to_mono(read(RECORDED / file, filters, start, length)), lower)
            save(f"{name}_{number}" if len(starts) > 1 else name, as_loud_as(fade(voice, swells, fades)))


def make_bees() -> None:
    """Each one comes nearer and flies away."""
    file, places, filters = BEES
    for number, (start, length) in enumerate(places, 1):
        bee = to_mono(read(RECORDED / file, filters, start, length))
        near = [min(1.0, 2.2 * i / len(bee), 2 - 2 * i / len(bee)) for i in range(len(bee))]
        save(f"bee_{number}", as_loud_as([value * sin(pi / 2 * part) ** 2 for value, part in zip(bee, near)]))


def make_sheep_voices() -> None:
    """Without the sharpest tones, and each one swells softly."""
    for name, bleats in SHEEP_VOICES.items():
        for number, (file, start, length) in enumerate(bleats, 1):
            bleat = to_mono(read(RECORDED / file, "highpass=140,highpass=140,lowpass=5000", start, length))
            save(f"{name}_{number}", as_loud_as(fade(bleat, 0.10, 0.35)))


def make_shell() -> Sound:
    """A seashell is a horn: a warm tone that slides up while the breath gets stronger."""
    length = 1.5
    tone = ((0, 196), (0.16, 228), (0.35, 233), (1.2, 233), (1.5, 218))
    loud = ((0, 0), (0.12, 0.55), (0.5, 1), (1.15, 0.95), (1.5, 0))
    result, phase = [], 0.0
    breath = resonate(noise(length), lambda t: 900, 1.2)
    for i in range(int(length * RATE)):
        t = i / RATE
        strength = between(loud, t)
        phase += between(tone, t) * (1 + 0.006 * sin(2 * pi * 5.2 * t) * min(t, 1)) / RATE
        # The stronger the breath, the more high tones.
        horn = sum(sin(2 * pi * n * phase) * (0.40 + 0.22 * strength) ** (n - 1) for n in range(1, 11))
        result.append((horn + 0.35 * breath[i]) * strength)
    return fade(add_echo(as_loud_as(result), ((0.17, 0.30), (0.33, 0.24), (0.55, 0.17), (0.80, 0.10)), 3.0), 0.005, 1.0)


def ring(pitch: float, length: float) -> Sound:
    """A small soft bell. Its high tones die first."""
    tones = ((1, 1.0, 1.0), (2.0, 0.28, 0.6), (3.01, 0.12, 0.35), (4.17, 0.06, 0.2))
    result = []
    for i in range(int(length * RATE)):
        t = i / RATE
        result.append(sum(
            sin(2 * pi * pitch * n * t) * loudness * exp(-5.5 * t / (length * lasts)) for n, loudness, lasts in tones
        ))
    return fade(result, 0.006, 0.2)


def glow(pitch: float, length: float) -> Sound:
    """A warm tone that comes and goes slowly, like many voices far away."""
    result = [0.0] * int(length * RATE)
    for apart in (0.996, 1.0, 1.004):
        start = rng.random()
        for i in range(len(result)):
            place = pitch * apart * i / RATE + start
            result[i] += sin(2 * pi * place) + 0.30 * sin(4 * pi * place) + 0.10 * sin(6 * pi * place)
    return [value / 3 * sin(pi * (i / len(result)) ** 0.7) ** 1.5 for i, value in enumerate(result)]


def add_hall(sound: Sound, loudness: float) -> list[Sound]:
    """A big stone hall: the sound returns from many walls. The left ear hears other walls than the right one."""
    channels = []
    for walls in ((1557, 1617, 1491, 1422, 1277, 1356), (1580, 1640, 1514, 1445, 1300, 1379)):
        hall = [0.0] * len(sound)
        for size in walls:
            line, last = [0.0] * size, 0.0
            for i, value in enumerate(sound):
                back = line[i % size]
                last = back * 0.65 + last * 0.35
                line[i % size] = value + last * 0.86
                hall[i] += back
        for size in (225, 556):  # blurs the single returns
            line = [0.0] * size
            for i, value in enumerate(hall):
                back = line[i % size]
                line[i % size] = value + back * 0.5
                hall[i] = back - value * 0.5
        channels.append([a + b * loudness / len(walls) for a, b in zip(sound, hall)])
    return channels


def make_level_up(notes: tuple) -> list[Sound]:
    """A gentle reward, like light that slowly grows. No sharp beginnings: they would hurt the ears."""
    length = 4.2
    result = [0.0] * int(length * RATE)
    for start, instrument, step, lasts, loudness in notes:
        first = int(start * RATE)
        for i, value in enumerate(instrument(D * 2 ** (step / 12), lasts)[:len(result) - first]):
            result[first + i] += value * loudness
    left, right = add_hall(result, 0.55)
    highest = max(map(abs, left + right))
    return [fade([value * 0.85 / highest for value in c], 0.003, 1.2) for c in (left, right)]


def make_boom() -> Sound:
    """Something as heavy as a rock hits the ground."""
    dirt = soften(soften(noise(1.1), 420), 420)
    result, phase = [], 0.0
    for i, grain in enumerate(dirt):
        t = i / RATE
        phase += (42 + 60 * exp(-t * 16)) / RATE
        result.append(tanh(1.6 * (sin(2 * pi * phase) * exp(-t * 5.5) + 9 * grain * exp(-t * 9))))
    return fade(result, 0.002, 0.5)


def make_heavy_stone() -> Sound:
    """The ground groans under a stone that somebody tries to lift: deep, slow and soft."""
    length = 1.9
    groan = resonate(noise(length), lambda t: 58 + 14 * sin(pi * t / length), 5)
    sand = soften(noise(length), 420)
    groan, sand = as_loud_as(groan, 1.0), as_loud_as(sand, 1.0)
    result, wobble = [], 0.0
    for i, (deep, dry) in enumerate(zip(groan, sand)):
        t = i / RATE
        wobble += (rng.uniform(-1, 1) - wobble) * 0.0006  # it catches and lets go
        result.append((deep + 0.35 * dry * min(abs(wobble) * 60, 1)) * sin(pi * t / length) ** 1.3)
    return fade(add_echo(result, ((0.13, 0.25), (0.29, 0.15)), 2.4), 0.05, 0.5)


def make_chisel_blow(number: int) -> Sound:
    """A hammer on a chisel, and the chisel on a stone, in a small room of stone: dry and not too sharp."""
    tones = ((930, 1.0, 48), (1480, 0.55, 60), (2390, 0.30, 75), (3340, 0.12, 95))  # pitch, loudness, how quickly it dies
    higher = 1 + 0.045 * (number - 2.5)
    grains, thud = soften(noise(0.35), 2600), soften(soften(noise(0.35), 330), 330)
    result = []
    for i, (grain, deep) in enumerate(zip(grains, thud)):
        t = i / RATE
        metal = sum(sin(2 * pi * pitch * higher * t) * loudness * exp(-lasts * t) for pitch, loudness, lasts in tones)
        dust = grain * 0.5 * exp(-28 * max(t - 0.012, 0)) * min(t / 0.012, 1)  # chips fly off a moment later
        result.append((0.45 * metal + grain * exp(-190 * t) + dust * 0.5 + deep * 5 * exp(-32 * t)) * min(t / 0.0012, 1))
    room = ((0.017, 0.42), (0.029, 0.34), (0.046, 0.28), (0.071, 0.20), (0.108, 0.13), (0.163, 0.08), (0.240, 0.04))
    return fade(add_echo(soften(result, 3800), room, 0.9), 0.001, 0.4)


def make_crack() -> Sound:
    """Icarus falls out of a tree: branches crack one after another, leaves rustle, and he lands on the grass.

    All of it is from recordings: burning wood, a pulled out plant, hay and a fall.
    """
    result = [0.0] * int(3.0 * RATE)

    def add(file: str, start: float, length: float, times: float, at: float, loudness: float, filters: str = "highpass=80") -> None:
        piece = as_loud_as(fade(slower(to_mono(read(RECORDED / file, filters, start, length)), times), 0.002, length * times * 0.6), loudness)
        for i, value in enumerate(piece, int(at * RATE)):
            result[i] += value

    for at, start, loudness in ((0.0, 7.12, 0.45), (0.20, 5.20, 0.35), (0.42, 10.35, 0.8), (0.55, 4.05, 0.7), (0.78, 6.90, 0.6), (0.95, 9.11, 0.5)):
        add("0988.ogg", start, 0.10, 2.4, at, loudness)  # slower: thicker wood
    for at, start, loudness in ((0.0, 7.45, 0.25), (0.40, 8.53, 0.6), (0.74, 3.30, 0.45), (0.98, 11.83, 0.4)):
        add("0990.ogg", start, 0.30, 1.4, at, loudness)
    for at, start, loudness in ((0.30, 2.75, 0.25), (0.75, 5.35, 0.35), (1.20, 6.05, 0.28), (1.70, 7.40, 0.14)):
        add("0497.ogg", start, 0.60, 1.5, at, loudness, "highpass=150")
    add("2452.ogg", 0.05, 0.65, 1.1, 1.33, 0.7, "lowpass=2500")
    return result


def make_wading(splash: Sound) -> list[Sound]:
    """A giant leg pushes through the sea: a splash slowed down in different ways, twice at once."""
    results = []
    for big, small, later in ((1.9, 1.3, 0.12), (2.1, 1.2, 0.20), (1.7, 1.45, 0.08), (2.3, 1.35, 0.16)):
        heavy, light = slower(splash, big), slower(splash, small)
        first = int(later * RATE)
        for i, value in enumerate(light[:len(heavy) - first]):
            heavy[first + i] += value * 0.7
        results.append(fade(heavy[:int(1.8 * RATE)], 0.005, 1.0))
    return results


def make_dread() -> Sound:
    """Something is coming: low strings that do not fit together grow louder, and a drum beats faster and faster."""
    length, peak = 8.0, 5.4  # the cyclops roars at the peak
    tones = [  # pitch and loudness; neighbors like 110 and 116.5 rub against each other
        (55, 0.9), (58.3, 0.7), (82.4, 0.5), (110, 0.8), (116.5, 0.7), (164.8, 0.35), (174.6, 0.35), (311, 0.12), (329.6, 0.12),
    ]
    grows = ((0, 0.05), (2.0, 0.30), (peak, 1.0), (peak + 0.5, 0.65), (length, 0))
    phases = [rng.random() for _ in range(2 * len(tones))]
    strings = []
    for i in range(int(length * RATE)):
        t = i / RATE
        value = 0.0
        for n, (pitch, loudness) in enumerate(tones):
            for k, apart in enumerate((0.997, 1.004)):  # two players never play quite the same
                phases[2 * n + k] = (phases[2 * n + k] + pitch * apart * (1 + 0.02 * t / peak) / RATE) % 1
                value += (2 * phases[2 * n + k] - 1) * loudness
        shaking = 1 - 0.35 * between(((1, 0), (peak, 1)), t) * (0.5 + 0.5 * sin(2 * pi * 9 * t))
        strings.append(value * shaking * between(grows, t))
    dull, bright = soften(soften(strings, 260), 260), soften(strings, 1100)
    result = [a + b * 1.1 * between(((0, 0), (peak, 1)), i / RATE) for i, (a, b) in enumerate(zip(dull, bright))]
    result = as_loud_as(result, 0.6)
    skin = soften(noise(0.5), 700)
    for number, beat in enumerate((0.0, 1.15, 2.2, 3.1, 3.85, 4.45, 4.95, 5.4)):
        loudness, phase = 0.35 + 0.05 * number, 0.0
        for i, hit in enumerate(skin):
            t = i / RATE
            phase += (62 + 70 * exp(-t * 30)) / RATE
            result[int(beat * RATE) + i] += (sin(2 * pi * phase) * exp(-t * 8) + 1.5 * hit * exp(-t * 28)) * loudness
    return fade([tanh(value) for value in result], 0.01, 1.5)


# The sound of a new level: when, what plays, how many half tones above D, how long (seconds), how loud.
# Only tones of D major, so everything fits together.
D = 293.66
LEVEL_UP = (
    (0.00, glow, -12, 3.4, 0.40), (0.00, glow, -5, 3.4, 0.32), (0.12, glow, 0, 3.4, 0.34), (0.26, glow, 7, 3.3, 0.28),
    (0.42, glow, 12, 3.2, 0.24), (0.58, glow, 16, 3.1, 0.20), (0.74, glow, 19, 3.0, 0.14),
    (0.30, ring, 12, 2.0, 0.20), (0.60, ring, 19, 2.2, 0.22), (0.95, ring, 24, 2.6, 0.26), (1.25, ring, 28, 2.4, 0.14),
)

# The gift from under the heavy stone: the same soft voices, but deeper and slower, like the sea itself.
GIFT = (
    (0.00, glow, -24, 4.1, 0.42), (0.00, glow, -17, 4.0, 0.34), (0.35, glow, -12, 3.8, 0.34), (0.70, glow, -5, 3.5, 0.28),
    (1.05, glow, 2, 3.1, 0.22), (1.35, glow, 7, 2.8, 0.20), (1.60, glow, 14, 2.5, 0.12), (1.60, ring, 7, 2.4, 0.10),
)


def make_storm() -> list[Sound]:
    """Wind that rises and falls, and rain. The two ears hear different drops."""
    length = 26.0 + JOIN
    gusts = [(t * 2.0, rng.random()) for t in range(int(length / 2) + 2)]

    def gust(t: float) -> float:
        return between(tuple(gusts[int(t / 2):int(t / 2) + 2]), t)

    channels = []
    for _ in range(2):
        air = noise(length)
        howl = resonate(air, lambda t: 240 + 260 * gust(t), 5)
        low = resonate(air, lambda t: 110 + 60 * gust(t), 1.2)
        hiss = [a - b for a, b in zip(air, soften(air, 2600))]
        channels.append([
            howl[i] * (0.4 + 1.3 * gust(i / RATE)) + low[i] * 0.9 + hiss[i] * 0.13 for i in range(len(air))
        ])
    return [make_loop(channel) for channel in channels]


def make_big_water(length: float, layers: tuple, loudness: tuple[tuple[float, float], ...]) -> list[Sound]:
    """The usual waves, played slower: then they sound big and heavy.

    layers: where in the recording, how many times slower, how loud, and higher than which pitch it is softened.
    loudness: (second, how loud) of the whole.
    """
    channels = [[0.0] * int(length * RATE) for _ in range(2)]
    for start, times, part, pitch in layers:
        for channel, piece in zip(channels, read(RECORDED / LOOPS["waves"][0], "", start, length / times + 0.1)):
            for i, value in enumerate(soften(slower(as_loud_as(piece), times), pitch)[:len(channel)]):
                channel[i] += value * part
    return [
        fade([value * between(loudness, i / RATE) for i, value in enumerate(channel)], 0.3, 2.0) for channel in channels
    ]


def make_deep() -> list[Sound]:
    """How the sea sounds from its bottom: the usual waves, slow and dull."""
    length = 30.0 + JOIN
    channels = [[0.0] * int(length * RATE) for _ in range(2)]
    for name, start, times, part, pitch in (("waves", 60.0, 2.6, 1.0, 260), ("waves", 82.0, 1.7, 0.35, 420), ("stream", 24.0, 3.2, 0.16, 700)):
        for channel, piece in zip(channels, read(RECORDED / LOOPS[name][0], "", start, length / times + 0.1)):
            for i, value in enumerate(soften(soften(slower(as_loud_as(piece), times), pitch), pitch)[:len(channel)]):
                channel[i] += value * part
    return [make_loop(channel) for channel in channels]


def make_owl() -> list[Sound]:
    """A scops owl, the little owl of Greek nights: one soft whistle that goes down at its end."""
    length, whistle, turn = 2.6, 0.30, 0.0
    sound = [0.0] * int(length * RATE)
    for i in range(int(whistle * RATE)):
        t = i / RATE / whistle
        turn += 2 * pi * between(((0.0, 1180.0), (0.25, 1290.0), (1.0, 1130.0)), t) / RATE
        sound[i] = (sin(turn) + 0.08 * sin(2 * turn)) * sin(pi * t) ** 1.2
    return [fade(channel, 0.01, 0.8) for channel in add_hall(sound, 0.8)]


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (file, starts, length, filters) in RECORDINGS.items():
        for number, start in enumerate(starts, 1):
            piece = to_mono(read(RECORDED / file, filters, start, length))
            piece = as_loud_as(fade(piece, min(0.02, length / 10), length * 0.4))
            save(f"{name}_{number}" if len(starts) > 1 else name, piece)
    for name, (file, start, length, filters, loudness) in LOOPS.items():
        channels = [make_loop(c) for c in read(RECORDED / file, filters, start, length + JOIN)]
        save_loop(name, channels, loudness)
    splash = to_mono(read(RECORDED / "1519.ogg", "", 0.27, 1.8))
    for number, wading in enumerate(make_wading(splash), 1):
        save(f"wade_{number}", as_loud_as(wading, 0.9))
    save("dread", as_loud_as(make_dread(), 0.9))
    save("roar", as_loud_as(make_roar(), 0.9))
    for name, voices in BOAR_VOICES.items():
        for number, voice in enumerate(voices, 1):
            save(f"{name}_{number}", as_loud_as(make_boar_voice(*voice, flutter=24 if name == "grunt" else 31)))
    make_wolf_voices()
    make_bees()
    make_sheep_voices()
    save("shell", as_loud_as(make_shell()))
    save("crack", as_loud_as(make_crack()))
    save("boom", as_loud_as(make_boom(), 0.9))
    for number in range(1, 5):
        save(f"chisel_{number}", as_loud_as(make_chisel_blow(number)))
    save("stone", as_loud_as(make_heavy_stone()))
    save("level_up", *make_level_up(LEVEL_UP))
    save("gift", *make_level_up(GIFT))
    save_loop("storm", make_storm(), 0.12)
    # The wave rises in the sea, reaches the shore after 3 seconds, and stops after 12.
    flood = make_big_water(
        22.0, ((62.0, 3.2, 1.0, 700), (75.0, 1.9, 0.8, 2500), (88.0, 1.0, 0.45, 6000)),
        ((0.0, 0.0), (2.0, 0.35), (4.0, 1.0), (7.0, 0.9), (12.0, 0.45), (16.0, 0.2), (22.0, 0.0)),
    )
    save("flood", *map(as_loud_as, flood))
    surge = make_big_water(
        4.6, ((62.0, 1.7, 1.0, 1900), (75.0, 1.25, 0.6, 4200), (88.0, 2.6, 0.8, 600)),
        ((0.0, 0.0), (0.35, 0.22), (0.85, 1.0), (1.35, 0.85), (2.2, 0.35), (3.4, 0.10), (4.6, 0.0)),
    )
    save("surge", *map(as_loud_as, surge))
    voice = make_big_water(6.0, ((70.0, 4.5, 1.0, 420), (90.0, 2.6, 0.35, 1100)), ((0.0, 0.0), (1.6, 1.0), (2.6, 0.7), (6.0, 0.0)))
    save("sea_voice", *map(as_loud_as, voice))
    save_loop("deep", make_deep(), 0.10)
    save("owl", *(as_loud_as(channel, 0.6) for channel in make_owl()))


def save_loop(name: str, channels: list[Sound], loudness: float) -> None:
    now = average(to_mono(channels))
    save(name, *([max(-0.95, min(0.95, value * loudness / now)) for value in c] for c in channels))


if __name__ == "__main__":
    RECORDED, OUT = Path(sys.argv[1]), Path(sys.argv[2])
    main()
