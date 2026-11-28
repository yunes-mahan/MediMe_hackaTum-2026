import math, random, struct, sys, wave
random.seed(7)
SR = 22050
INS, EXP, GAP = 1.3, 2.5, 0.5          # prolonged expiration (COPD)
cycles = 4
total = int(SR * (cycles * (INS + EXP + GAP) + 0.5))
out = [0.0] * total
# Breath noise: white noise, low-passed twice (stethoscope damps highs), shaped per phase.
lp1 = lp2 = 0.0
noise = []
for _ in range(total):
    lp1 += 0.08 * (random.uniform(-1, 1) - lp1)
    lp2 += 0.08 * (lp1 - lp2)
    noise.append(lp2)
t0 = int(SR * 0.3)
for c in range(cycles):
    start = t0 + int(c * SR * (INS + EXP + GAP))
    n_in, n_ex = int(SR * INS), int(SR * EXP)
    for i in range(n_in):                       # inspiration: rises, slightly reduced (hyperinflation)
        x = i / n_in
        out[start + i] += noise[start + i] * 2.2 * math.sin(math.pi * min(1, x * 1.15)) ** 1.5
    for i in range(n_ex):                       # expiration: long and quieter, fades slowly
        x = i / n_ex
        out[start + n_in + i] += noise[start + n_in + i] * 1.5 * (1 - x) ** 1.4 * min(1, x * 12)
    # Faint expiratory wheeze in 3 of 4 breaths: soft tone with a slow glide.
    if c != 2:
        f0 = 410 + random.uniform(-25, 25)
        ph = 0.0
        for i in range(int(n_ex * 0.75)):
            x = i / (n_ex * 0.75)
            f = f0 - 40 * x + 6 * math.sin(2 * math.pi * 5 * i / SR)
            ph += 2 * math.pi * f / SR
            env = 0.045 * math.sin(math.pi * x) ** 2
            out[start + n_in + int(n_ex * 0.1) + i] += env * (math.sin(ph) + 0.3 * math.sin(2 * ph))
    # A few coarse crackles early in inspiration (right upper zone): short damped clicks.
    for _ in range(random.randint(3, 5)):
        pos = start + int(n_in * random.uniform(0.1, 0.45))
        fr, amp = random.uniform(180, 320), random.uniform(0.06, 0.11)
        for i in range(int(SR * 0.012)):
            out[pos + i] += amp * math.exp(-i / (SR * 0.0025)) * math.sin(2 * math.pi * fr * i / SR)
peak = max(abs(v) for v in out)
with wave.open(sys.argv[1], "w") as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
    w.writeframes(b"".join(struct.pack("<h", int(32767 * 0.7 * v / peak)) for v in out))
