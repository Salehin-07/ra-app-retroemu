"""Extra screen shaders, downloaded from libretro's repository in the form EmulatorJS loads."""
import posixpath, re, urllib.request

BASE = "https://raw.githubusercontent.com/libretro/glsl-shaders/master/"
CATALOG = {  # id: (title, preset)
    "lcd3x": ("LCD 3x (handheld)", "handheld/lcd3x.glslp"),
    "zfast-lcd": ("LCD fast (handheld)", "handheld/zfast-lcd.glslp"),
    "lcd-grid": ("LCD grid (handheld)", "handheld/lcd-grid-v2.glslp"),
    "dot": ("Dot matrix (handheld)", "handheld/dot.glslp"),
    "crt-pi": ("CRT Pi", "crt/crt-pi.glslp"),
    "fakelottes": ("CRT fake Lottes", "crt/fakelottes.glslp"),
    "scanline": ("Scanlines", "scanlines/scanline.glslp"),
    "sharp": ("Sharp bilinear", "interpolation/sharp-bilinear-simple.glslp"),
    "4xbrz": ("4xBRZ smooth", "xbrz/4xbrz-linear.glslp"),
}


def _get(path):
    with urllib.request.urlopen(BASE + path, timeout=30) as r:
        return r.read(500_000).decode("utf-8", "replace")


def download(key):
    """The preset plus its programs, flattened into one folder."""
    preset = CATALOG[key][1]
    text, files = _get(preset), {}

    def take(m):
        path = posixpath.normpath(posixpath.join(posixpath.dirname(preset), m[2]))
        name = posixpath.basename(path)
        files[name] = _get(path)
        return m[1] + name

    text = re.sub(r'^(shader\d+\s*=\s*)"?([^"\r\n]+?)"?[ \t]*$', take, text, flags=re.M)
    return {"shader": {"type": "text", "value": text},
            "resources": [{"name": n, "type": "text", "value": v} for n, v in files.items()]}
