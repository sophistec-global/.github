# Rebuilds the profile's brand images from the owner's source files.
#
#   python scripts/make-brand-assets.py <what> [slug ...]
#     what: logos | mascots | tiles | diagram | all      slug: e.g. sophistec-dev-house (default: all 29)
#
#   logos    assets/logos/main_<brand>_01.png   <- Logo Sophistec/V2/Default/PNG/MAIN/<NAME>.png
#   mascots  assets/mascots/<slug>-stand|badge  <- Marketing/Character/Mascot/<Brand - Mascot>/Full Body/... Default.png
#            assets/mascots/<slug>-wave|hi      <- Marketing/Character/Stickers - Animation/.../WhatsApp/01 Hi ...webp
#   tiles    assets/town/<slug>.webp            <- Marketing/Bangunan 3D/<Brand - Mascot>/Animasi/... Transparan.webm
#                                                  (motion at 2x speed, 15 fps, then the rest as one held frame)
#   diagram  the 19 logos embedded in assets/svg/product-constellation.svg
#
# Source folder: SOPHISTEC_SOURCE (default C:/Users/imd09.EVERBIZ/Downloads/Check), holding
# "Logo Sophistec" and "Marketing". Needs Pillow and an ffmpeg with libvpx-vp9 (imageio-ffmpeg's or one on PATH).
# After a rebuild, bump the ?v=N of the changed images in profile/README*.md: GitHub caches images by URL.
import base64, glob, io, os, re, shutil, subprocess, sys, tempfile
from PIL import Image, ImageSequence

CHECK = os.environ.get('SOPHISTEC_SOURCE', 'C:/Users/imd09.EVERBIZ/Downloads/Check').rstrip('/\\') + '/'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'assets').replace('\\', '/') + '/'
try:
    import imageio_ffmpeg
    FF = imageio_ffmpeg.get_ffmpeg_exe()
except ImportError:
    FF = shutil.which('ffmpeg') or 'ffmpeg'

# folder prefix (before " - Mascot") -> slug used in the profile
def slug_of(folder):
    brand = folder.split(' - ')[0]
    return 'sophistec-' + brand.lower().replace(' ', '-')

FOLDERS = sorted(os.path.basename(p) for p in glob.glob(CHECK + 'Marketing/Character/Mascot/*'))
BY_SLUG = {slug_of(f): f for f in FOLDERS}


def trim(im):
    bb = im.split()[-1].point(lambda v: 255 if v > 8 else 0).getbbox()
    return im.crop(bb)


def fit(im, w, h):
    im = im.copy()
    im.thumbnail((w, h), Image.LANCZOS)
    return im


def stand_image(slug, h):
    f = BY_SLUG[slug]
    im = Image.open(f'{CHECK}Marketing/Character/Mascot/{f}/Full Body/{f} - Default.png').convert('RGBA')
    # Every source mascot is drawn at one scale on one ground line (2048 canvas, feet at y~2004).
    # Crop all of them to the same top and bottom so a fixed display height shows people the same
    # size; only the left and right edges follow each mascot (Nexus is a pair, so it stays wide).
    bb = im.split()[-1].point(lambda v: 255 if v > 8 else 0).getbbox()
    top = 40
    if bb[1] > 300:
        # Nexus: Neo and Nia are drawn smaller to fit both on one canvas; owner wants them as tall
        # as the others, so give them the same headroom a typical mascot has (top ~100 of 2035).
        top = bb[1] - round((2035 - bb[1]) * (100 - 40) / (2035 - 100))
    im = im.crop((bb[0], top, bb[2], 2035))
    return im.resize((max(1, round(im.width * h / im.height)), h), Image.LANCZOS)


def logos(slugs):
    for slug in slugs:
        name = BY_SLUG[slug].split(' - ')[0].upper()
        src = f'{CHECK}Logo Sophistec/V2/Default/PNG/MAIN/{name}.png'
        im = trim(Image.open(src).convert('RGBA'))
        canvas = Image.new('RGBA', (256, 256), (0, 0, 0, 0))
        im = fit(im, 240, 240)
        canvas.alpha_composite(im, ((256 - im.width) // 2, (256 - im.height) // 2))
        out = OUT + 'logos/main_' + slug.replace('sophistec-', '').replace('-', '_') + '_01.png'
        if slug == 'sophistec-global':
            out = OUT + 'logos/main_sophistec_global_01.png'
        canvas.save(out, optimize=True)
        print('logo', os.path.basename(out))


def mascots(slugs):
    for slug in slugs:
        f = BY_SLUG[slug]
        stand_image(slug, 360).save(OUT + f'mascots/{slug}-stand.webp', quality=90, method=6)
        stand_image(slug, 160).save(OUT + f'mascots/{slug}-badge.webp', quality=90, method=6)
        hi = Image.open(f'{CHECK}Marketing/Character/Stickers - Animation/{f}/WhatsApp/01 Hi WhatsApp (512 x 512).webp')
        frames, durs = [], []
        for fr in ImageSequence.Iterator(hi):
            frames.append(fr.convert('RGBA')); durs.append(fr.info.get('duration', 56))
        for kind, size in (('hi', 300), ('wave', 168)):
            p = OUT + f'mascots/{slug}-{kind}.webp'
            if kind == 'hi' and not os.path.exists(p):
                continue  # only the brands that already had a "hi" sticker
            fs = [fr.resize((size, size), Image.LANCZOS) for fr in frames]
            fs[0].save(p, save_all=True, append_images=fs[1:], duration=durs, loop=0, quality=80, method=6, lossless=False)
        print('mascot', slug)


def building_frames(slug, fps=12, move_s=10):
    f = BY_SLUG[slug]
    src = glob.glob(f'{CHECK}Marketing/Bangunan 3D/{f}/Animasi/*Transparan.webm')[0]
    with tempfile.TemporaryDirectory() as td:
        subprocess.run([FF, '-hide_banner', '-loglevel', 'error', '-c:v', 'libvpx-vp9', '-i', src,
                        '-t', str(move_s), '-vf', f'fps={fps}', f'{td}/%03d.png'], check=True)
        return [Image.open(p).convert('RGBA') for p in sorted(glob.glob(td + '/*.png'))]


def tiles(slugs, W=300, H=255, fps=15, speed=2.0, quality=68):
    # fps: playback frames per second. speed: how much faster than the source (owner: the source
    # motion is too slow). The source's 10 s of motion plays in 10 / speed s, its 5 s rest in 5 / speed s.
    k = W / 400  # layout was drawn for the old 400 x 340 tile
    for slug in slugs:
        frames = building_frames(slug, fps / speed)
        L = lambda v: round(v * k)
        # one crop box for every frame, so the building does not jump
        boxes = [fr.split()[-1].point(lambda v: 255 if v > 8 else 0).getbbox() for fr in frames]
        boxes = [b for b in boxes if b]
        box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
        bw, bh = box[2] - box[0], box[3] - box[1]
        s = min(L(300) / bw, L(326) / bh)
        tw, th = round(bw * s), round(bh * s)
        man = stand_image(slug, L(150))
        x0 = L(15) + (L(300) - tw) // 2
        out_frames = []
        for fr in frames:
            b = fr.crop(box).resize((tw, th), Image.LANCZOS)
            c = Image.new('RGBA', (W, H), (0, 0, 0, 0))
            c.alpha_composite(b, (x0, L(336) - th))
            c.alpha_composite(man, (L(396) - man.width, L(336) - man.height))
            out_frames.append(c)
        # the source rests 5 s after its motion: hold the last frame for that rest, sped up the same
        durs = [round(1000 / fps)] * len(out_frames)
        durs[-1] = round(5000 / speed)
        p = OUT + f'town/{slug}.webp'
        out_frames[0].save(p, save_all=True, append_images=out_frames[1:], duration=durs, loop=0,
                           quality=quality, method=4, lossless=False, minimize_size=True)
        print('tile', slug, len(out_frames), 'frames', os.path.getsize(p) // 1024, 'KB')


def diagram(_slugs=None):
    p = OUT + 'svg/product-constellation.svg'
    s = open(p, encoding='utf8').read()
    out, last, n = [], 0, 0
    for m in re.finditer(r'href="data:image/png;base64,([^"]+)"', s):
        name = re.findall(r'>Sophistec ([^<>]{2,40})</text>', s[m.end():m.end() + 900])[0]
        old = Image.open(io.BytesIO(base64.b64decode(m.group(1)))).convert('RGBA')
        bb = old.split()[-1].getbbox()
        box = max(bb[2] - bb[0], bb[3] - bb[1])  # keep the logo as big as before inside its 96 px square
        new = fit(trim(Image.open(f'{CHECK}Logo Sophistec/V2/Default/PNG/MAIN/{name.upper()}.png').convert('RGBA')), box, box)
        c = Image.new('RGBA', (96, 96), (0, 0, 0, 0))
        c.alpha_composite(new, ((96 - new.width) // 2, (96 - new.height) // 2))
        b = io.BytesIO(); c.save(b, 'PNG', optimize=True)
        out += [s[last:m.start(1)], base64.b64encode(b.getvalue()).decode()]; last = m.end(1); n += 1
    out.append(s[last:])
    open(p, 'w', encoding='utf8', newline='').write(''.join(out))
    print('diagram', n, 'logos')


if __name__ == '__main__':
    what = sys.argv[1]
    slugs = sys.argv[2:] or sorted(BY_SLUG)
    if what in ('logos', 'all'): logos(slugs)
    if what in ('mascots', 'all'): mascots(slugs)
    if what in ('tiles', 'all'): tiles(slugs)
    if what in ('diagram', 'all'): diagram()
