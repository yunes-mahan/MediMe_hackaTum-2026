"""Infant heart with a ventricular septal defect: S1, S2 and a harsh pansystolic murmur between them.
Usage: heart_sound.py out.wav [rate per minute]"""
import math, random, struct, sys, wave

random.seed(11)
SR = 22050
RATE = int(sys.argv[2]) if len(sys.argv) > 2 else 164
beat = 60 / RATE
total = int(SR * 8)
out = [0.0] * total


def thump(pos: int, freq: float, amp: float, ms: float) -> None:
    for i in range(int(SR * ms / 1000)):
        if pos + i < total:
            out[pos + i] += amp * math.exp(-i / (SR * ms / 4000)) * math.sin(2 * math.pi * freq * i / SR)


lp = bp = 0.0
t = 0.15
while t + beat < 8:
    s1 = int(SR * t)
    thump(s1, 55, 0.9, 70)                       # S1
    systole = beat * 0.42
    thump(int(SR * (t + systole)), 75, 0.6, 55)  # S2
    # Murmur: band-limited noise, starts with S1 and lasts to S2, plateau shape, harsh.
    for i in range(int(SR * 0.02), int(SR * systole) - int(SR * 0.01)):
        x = random.uniform(-1, 1)
        lp += 0.35 * (x - lp)
        bp += 0.08 * (lp - bp)
        out[s1 + i] += 0.55 * (lp - bp)
    t += beat
peak = max(abs(v) for v in out)
with wave.open(sys.argv[1], "w") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(b"".join(struct.pack("<h", int(32767 * 0.7 * v / peak)) for v in out))
