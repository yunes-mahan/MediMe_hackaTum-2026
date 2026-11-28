import sys
import numpy as np
from PIL import Image, ImageFilter
d = sys.argv[1]
im = np.asarray(Image.open(f"{d}/AvatarHeadMale_Color_1K.jpg").convert("RGB")).astype(np.float32) / 255
r, g, b = im[..., 0], im[..., 1], im[..., 2]
mx, mn = im.max(-1), im.min(-1)
v = mx; s = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1e-6), 0)
den = np.maximum(mx - mn, 1e-6)
rc, gc, bc = (mx - r) / den, (mx - g) / den, (mx - b) / den
hue = np.where(mx == r, bc - gc, np.where(mx == g, 2 + rc - bc, 4 + gc - rc)); hue = (hue / 6 % 1) * 360
hair = ((s > 0.36) & (v < 0.82) & (hue > 8) & (hue < 48)).astype(np.float32)
blur = lambda a, k: np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(k))).astype(np.float32) / 255
H, W = hair.shape
yy, xx = np.mgrid[0:H, 0:W]
# Keep eyes, nose and ears as they are.
protect = ((yy > 250) & (yy < 485) & (xx > 330) & (xx < 690)) \
    | (((yy - 445) ** 2 + (xx - 238) ** 2) < 48 ** 2) | (((yy - 445) ** 2 + (xx - 786) ** 2) < 48 ** 2)
hair = hair * (~protect)
mask = blur(hair, 3)
beard = blur(((yy > 430) & (yy < 720) & (xx > 260) & (xx < 770)).astype(np.float32), 25)
lum = 0.3 * r + 0.59 * g + 0.11 * b
grey = np.clip(lum * 0.75 + 0.22, 0, 1)
grey_rgb = np.stack([grey, grey * 0.985, grey * 0.965], -1)
skin = np.median(im[(s < 0.33) & (v > 0.7) & (yy > 200) & (yy < 500) & (xx > 380) & (xx < 640)], axis=0)
stubble = 0.8 * skin * np.array([0.95, 0.83, 0.76]) + 0.2 * np.array([0.33, 0.32, 0.31])  # short grey stubble: a darker shadow on the skin
m = mask[..., None]; bm = beard[..., None]
hair_new = bm * stubble + (1 - bm) * grey_rgb
out = im * (1 - m) + hair_new * m
out = np.where(m < 0.2, np.clip(out * np.array([0.95, 0.83, 0.76]), 0, 1), out)  # weathered, ruddy skin
Image.fromarray((np.clip(out, 0, 1) * 255).astype(np.uint8)).save(f"{d}/brandt-head.jpg", quality=90)
t = np.asarray(Image.open(f"{d}/longsleeve_Debed_Color_1K.jpg").convert("RGB")).astype(np.float32) / 255
lt = 0.3 * t[..., 0] + 0.59 * t[..., 1] + 0.11 * t[..., 2]
shade = np.clip(lt / max(float(np.median(lt)), 1e-6), 0.5, 1.4)[..., None]
navy = np.array([0.13, 0.18, 0.30])
shirt = np.clip(navy * shade, 0, 1)
ty, tx = np.mgrid[0:lt.shape[0], 0:lt.shape[1]]
shirt[(ty > 560) & (ty < 680) & (tx > 500) & (tx < 780)] = navy
Image.fromarray((shirt * 255).astype(np.uint8)).save(f"{d}/brandt-top.jpg", quality=90)
s2 = Image.new("RGB", (1024, 512))
s2.paste(Image.open(f"{d}/brandt-head.jpg").resize((512, 512)), (0, 0)); s2.paste(Image.open(f"{d}/brandt-top.jpg").resize((512, 512)), (512, 0)); s2.save(f"{d}/tex2.jpg")
