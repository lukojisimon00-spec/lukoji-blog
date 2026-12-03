#!/usr/bin/env python3
"""Build a synthetic 2-person interview + synthetic editing references, to test the pipeline
end-to-end without copyrighted material.

Needs: espeak-ng (TTS), scikit-image (public-domain NASA astronaut portrait used as both faces).
The "mouth" of the person speaking is animated from the audio envelope so lip activity exists.
Output: <out>/interview.mp4, <out>/ref_1.mp4, <out>/ref_2.mp4, <out>/ref_3.png
"""
import subprocess
import sys
import wave
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FPS = 25
SCRIPT = [
    ("J", "Bonjour et bienvenue. Aujourd'hui je reçois une entrepreneuse de Kinshasa. Comment avez-vous démarré votre entreprise ?"),
    ("G", "Honnêtement, j'ai commencé avec seulement 500 dollars. C'était en 2015, à Kinshasa. Je vendais du jus de "
          "fruits devant une école. Tout le monde me disait que c'était impossible. Mais j'ai compris une chose : le "
          "client veut de la qualité et de la régularité. Après deux ans, nous avions déjà 12 employés."),
    ("J", "D'accord. Et quel a été le plus grand problème que vous avez rencontré ?"),
    ("G", "Le plus grand problème, c'était l'électricité. Sans courant, impossible de garder les fruits au frais. "
          "Nous avons perdu presque 30 % de notre stock la première année. C'était très difficile. J'ai failli "
          "tout arrêter. Finalement, nous avons investi dans des panneaux solaires, et ça a changé notre entreprise."),
    ("J", "Vous exportez aujourd'hui. Pourquoi avoir choisi la Belgique ?"),
    ("G", "Parce que la diaspora congolaise en Belgique cherche des produits de chez nous. Nous avons commencé avec "
          "un seul client à Bruxelles. Aujourd'hui, nous livrons 40 boutiques. Mon conseil : commencez petit, "
          "mais commencez. Il faut tester le marché avant d'investir beaucoup d'argent."),
    ("J", "Si vous deviez recommencer demain, que feriez-vous différemment ?"),
    ("G", "Je chercherais un financement plus tôt. Pendant trois ans, j'ai tout payé avec mes économies. C'était "
          "une erreur. Avec un investisseur, notre croissance aurait été deux fois plus rapide. Mais je ne regrette "
          "rien, car cette période m'a appris la discipline."),
    ("J", "Merci beaucoup pour ce témoignage."),
]


def tts(text, voice, path):
    subprocess.run(["espeak-ng", "-v", voice, "-s", "160", "-w", str(path), text], check=True)


def load(path):
    with wave.open(str(path)) as w:
        sr = w.getframerate()
        x = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
    return x, sr


def face_img():
    from skimage import data
    return cv2.cvtColor(data.astronaut(), cv2.COLOR_RGB2BGR)  # 512x512, face around (250,150)


def person(base, tint, mouth_open):
    img = base.copy()
    img = cv2.addWeighted(img, 0.8, np.full_like(img, tint), 0.2, 0)
    # astronaut mouth approx at (244, 196) in 512px image
    h = int(2 + mouth_open * 16)
    cv2.ellipse(img, (244, 198), (18, h), 0, 0, 360, (40, 30, 60), -1, cv2.LINE_AA)
    return img


def main(out: Path):
    out.mkdir(parents=True, exist_ok=True)
    tmp = out / "tmp"
    tmp.mkdir(exist_ok=True)
    segs = []
    for k, (who, text) in enumerate(SCRIPT):
        p = tmp / f"s{k}.wav"
        tts(text, "fr+m3" if who == "J" else "fr+f4", p)
        x, sr = load(p)
        segs.append((who, x, sr))
    sr = segs[0][2]
    gap = np.zeros(int(sr * 0.6), np.float32)
    track, spans, t = [], [], 0.0
    for who, x, _ in segs:
        spans.append((who, t, t + len(x) / sr))
        track += [x, gap]
        t += len(x) / sr + 0.6
    audio = np.concatenate(track)
    with wave.open(str(tmp / "voice.wav"), "wb") as w:
        w.setnchannels(1), w.setsampwidth(2), w.setframerate(sr)
        w.writeframes((audio * 32767).astype(np.int16).tobytes())
    dur = len(audio) / sr
    env = np.abs(audio)
    base = face_img()
    W, H = 1920, 1080
    vw = cv2.VideoWriter(str(tmp / "video.avi"), cv2.VideoWriter_fourcc(*"MJPG"), FPS, (W, H))
    for f in range(int(dur * FPS)):
        t = f / FPS
        a = env[int(t * sr): int((t + 1 / FPS) * sr)]
        level = float(np.clip(a.mean() * 12, 0, 1)) if len(a) else 0
        who = next((s[0] for s in spans if s[1] <= t <= s[2]), None)
        flick = level * (0.5 + 0.5 * np.sin(t * 40))
        J = person(base, (40, 20, 0), flick if who == "J" else 0)
        G = person(base, (0, 30, 60), flick if who == "G" else 0)
        G = cv2.flip(G, 1)
        bg = np.full((H, W, 3), (48, 40, 36), np.uint8)
        cv2.rectangle(bg, (0, 760), (W, H), (30, 26, 24), -1)
        # camera plan: wide shot, with guest close-ups during long answers (cut every ~7 s)
        span = next((s for s in spans if s[1] <= t <= s[2] + 0.6), spans[-1])
        close = span[0] == "G" and int((t - span[1]) / 7) % 2 == 1
        if close:
            fr = cv2.resize(G, (1080, 1080))
            bg[:, 420:1500] = fr
        else:
            bg[200:200 + 512, 220:220 + 512] = J
            bg[200:200 + 512, 1180:1180 + 512] = G
        # subtle sensor noise so the frame is not perfectly static
        vw.write(cv2.add(bg, np.random.default_rng(f).integers(0, 4, bg.shape, dtype=np.uint8)))
    vw.release()
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", tmp / "video.avi", "-i", tmp / "voice.wav", "-c:v", "libx264",
                    "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest", out / "interview.mp4"], check=True)
    make_refs(out)
    print("fixture ready:", out, f"{dur:.1f}s")


def make_refs(out: Path):
    """Two vertical 'reference' edits with known properties (fast cuts, yellow karaoke captions, zooms)."""
    font = ImageFont.truetype("/usr/share/fonts/opentype/inter/Inter-Black.otf", 90)
    for r, (accent, shot_len) in enumerate((((255, 212, 0), 1.6), ((255, 60, 120), 2.4)), 1):
        W, H = 1080, 1920
        vw = cv2.VideoWriter(str(out / f"ref_{r}.avi"), cv2.VideoWriter_fourcc(*"MJPG"), 30, (W, H))
        words = "VOICI COMMENT J'AI GAGNÉ MES PREMIERS CLIENTS SANS AUCUN BUDGET".split()
        rng = np.random.default_rng(r)
        for f in range(30 * 12):
            t = f / 30
            shot = int(t / shot_len)
            z = 1 + 0.08 * ((t % shot_len) / shot_len)
            col = tuple(int(c) for c in rng.integers(30, 90, 3)) if f % int(30 * shot_len) == 0 else None
            if col:
                cur_bg = col
            img = Image.new("RGB", (W, H), cur_bg if f else (40, 40, 60))
            d = ImageDraw.Draw(img)
            cx, cy = W / 2, H * 0.4
            rad = 260 * z
            d.ellipse([cx - rad, cy - rad, cx + rad, cy + rad], fill=(200, 160, 130) if shot % 2 == 0 else accent)
            k = int(t * 3) % (len(words) - 2)
            line = words[k:k + 3]
            x = 80
            for j, wd in enumerate(line):
                fill = accent if j == 1 else (255, 255, 255)
                d.text((x, H * 0.7), wd, font=font, fill=fill, stroke_width=8, stroke_fill=(0, 0, 0))
                x += font.getlength(wd + " ")
            vw.write(cv2.cvtColor(np.array(img), cv2.COLOR_RGB2BGR))
        vw.release()
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", out / f"ref_{r}.avi", "-c:v", "libx264", "-pix_fmt",
                        "yuv420p", out / f"ref_{r}.mp4"], check=True)
        (out / f"ref_{r}.avi").unlink()
    img = Image.new("RGB", (1080, 1920), (20, 20, 30))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([140, 600, 940, 900], 40, fill=(255, 212, 0))
    d.text((200, 690), "500 $", font=font, fill=(0, 0, 0))
    d.text((120, 1350), "LE SECRET", font=font, fill=(255, 255, 255), stroke_width=8, stroke_fill=(0, 0, 0))
    img.save(out / "ref_3.png")


if __name__ == "__main__":
    main(Path(sys.argv[1] if len(sys.argv) > 1 else "fixture"))
