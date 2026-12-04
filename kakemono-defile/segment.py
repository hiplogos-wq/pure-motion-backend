#!/usr/bin/env python3
"""Détoure chaque enfant (BiRefNet, licence MIT) et fabrique un fond sans l'enfant.

Usage : python segment.py --images DIR --model birefnet_lite.onnx --out cache/
Produit pour chaque image : <nom>_cut.png (RGBA) et <nom>_bg.jpg (fond flouté).
"""
import argparse, os
import numpy as np, cv2, onnxruntime as ort

ap = argparse.ArgumentParser()
ap.add_argument("--images", required=True)
ap.add_argument("--model", required=True)
ap.add_argument("--out", required=True)
ap.add_argument("files", nargs="+")
a = ap.parse_args()
os.makedirs(a.out, exist_ok=True)
sess = ort.InferenceSession(a.model)
mean = np.array([0.485, 0.456, 0.406], np.float32)
std = np.array([0.229, 0.224, 0.225], np.float32)

for f in a.files:
    img = cv2.imread(os.path.join(a.images, f))[:, :, ::-1]
    h, w = img.shape[:2]
    x = cv2.resize(img, (1024, 1024), interpolation=cv2.INTER_AREA).astype(np.float32) / 255
    x = ((x - mean) / std).transpose(2, 0, 1)[None]
    m = sess.run(None, {"input_image": x})[0][0, 0]
    m = 1 / (1 + np.exp(-m))
    m = cv2.resize(m, (w, h), interpolation=cv2.INTER_CUBIC).clip(0, 1)
    # ne garder que la plus grande composante (l'enfant)
    hard = (m > 0.5).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(hard)
    if n > 1:
        keep = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
        region = cv2.dilate((lab == keep).astype(np.uint8), np.ones((25, 25), np.uint8))
        m = m * region
    alpha = (m * 255).astype(np.uint8)
    rgba = np.dstack([img[:, :, ::-1], alpha])
    name = os.path.splitext(f)[0]
    cv2.imwrite(os.path.join(a.out, name + "_cut.png"), rgba)
    # fond : on efface l'enfant (inpainting à basse résolution) puis on floute
    small = cv2.resize(img[:, :, ::-1], (w // 4, h // 4), interpolation=cv2.INTER_AREA)
    msk = cv2.resize((m > 0.05).astype(np.uint8) * 255, (w // 4, h // 4))
    msk = cv2.dilate(msk, np.ones((15, 15), np.uint8))
    bg = cv2.inpaint(small, msk, 12, cv2.INPAINT_TELEA)
    bg = cv2.GaussianBlur(bg, (0, 0), 6)
    bg = cv2.resize(bg, (w, h), interpolation=cv2.INTER_CUBIC)
    cv2.imwrite(os.path.join(a.out, name + "_bg.jpg"), bg, [cv2.IMWRITE_JPEG_QUALITY, 92])
    print("ok", f, flush=True)
