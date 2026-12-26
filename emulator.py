"""EmulatorJS 4.2.3 from the npm registry: fetched on first use, checked against pinned hashes, cached in /tmp."""
import base64, hashlib, os, shutil, tarfile, tempfile, threading, urllib.request
from pathlib import Path

VERSION = "4.2.3"
CACHE = Path(os.environ.get("RETROEMU_CACHE") or Path(tempfile.gettempdir()) / f"retroemu-{VERSION}")
_lock = threading.Lock()
HASHES = dict(line.split() for line in """
emulatorjs 7z3qaA4LwyurhuGvdMUDF9xJpEbxC3SNy9+E9tSaOsRo8FCS2QXam/0k/lc9kqHWRFIlLKWahNjPAStyL0rFnw==
core-fceumm XX9Vv2N/hzp0TstNMCTSppEs+sg+1lpJpPdSDuRqIO/cwdt7dUcF+WjNX1yQJLRbP5+XwcNHZ6K4BKy8CJpndQ==
core-snes9x JTe9Rv9eOuCkgkG4ILwuCZUqNcVI3m9ju1NHTTjridUlFgJSqL4DUqF/vLKN9olCpsqlJFfcCayAOoikJxefwA==
core-mupen64plus_next HnnEXbOEpYxD7f2wUJQLxWUpEB0bT2kC56u5s7PLyj/xNI5ckQKka5+ay1QhU2fOv2BuPRwjjhlzmVJmk5e3hw==
core-gambatte Oq3AJL9SKnMsNAmtAP2eN934TQts3NHeaAe0z1BO9Lx/L3xDZKLpxL+XwgcSXIrl4Sx1oXxYEUwD7JjPEQ0DGg==
core-mgba daiHzZQKEr+P9fra7j5YoEAXiyYUEtBhFQ8EAV/SeCtrkvqtayU7GQ9LYgoSgzkKSwsbNSskApqGuA9EGARYPA==
core-melonds IjsEBNLPPbqU2GSeWEoEkOgAonK3JEyzvoYR3ucgOXu6InzDNdfuA5kP/mMh3d6DwCUbOwfnqGZuZXMTyNE2wA==
core-beetle_vb /e6qkA/spYw27qDmzxMiMW5ic36N5W1AVU3Qki8BTZGWKXDseZtNuV/zlPts9rwtTuH8k4+fsQLF+dHp905+/Q==
core-genesis_plus_gx D1e2XA2CPRAjfr0JurpXJgR9dePxl/xHtaE8v1T9BqD9A3DLfobIFWsWU9jCFS4NfUxCvcLdTYdY/We3QzvcTw==
core-picodrive FUxeHeJIIKi4XG+UdOoCARDjH7hV11XLb6LFUO644F7Ri08veGqMQkOJAoCP8uXGxa/JdgS7SXqc0a40+vLv2w==
core-yabause 12JwbgwoS1l4+KbsQ0jcIU71jVhn5XgXN80/1Fc8aZE4i4sEQatYKU3dZSMBlIJZaWgRN76PEjQymASMJA9/4w==
core-pcsx_rearmed mMbl/NszCryFI15X5QniOqLNL7YGZ6tLP24gr5y1q2ekFOIbtc39BcVTMDEwRndNGovh2nPoCcMjB+W3fgQCog==
core-ppsspp jSCvK+74PYFwpqbEWzAkuDalK1TQXYogVXUxs24wn0SJcMhykQuziNggn4QQgM7+4wy60Jkh0Xb00PM9fLlWvA==
core-stella2014 bs5az26pMrM6jswhZ5YxBXLpIwclwfdnWVbaEpip7yjJFQHactL7KYH7hVLts0JWDnfEK2lNxh4zlTfI6HAHmQ==
core-a5200 /9yS0/MKHp/wO9iuxWfWTGUwiVNKykEOb7fEN5UM9BfIVQ1SAqep4Ji+TigmYW4weH/mASvYzON9ett3dmD6oQ==
core-prosystem Dd+gkjtXzzO4vNRKh1AtwUL8iKveQgz3Oy+ENx7uUvpUYAoQc/UT5aDfKP5vwgJJOg6ErwDH1ShC0WW100YvZQ==
core-handy miv2nSSVIIHFcGeEdeO7BpYKsljL1j+0an4BO7xw44s9iUp2PZnHiY1mHWUIOzf4o22VuiXd/TvHOKUGaEYMNw==
core-virtualjaguar aZ5oWVrLrXwyVByK11jgcrcdqKM4MfhDucucuBk4duO2blHB8TS8f1XYUDbz0/N44Wl5+sphc5U5IaiXgvdFQw==
core-fbneo 54Yx8Kcq8DH42caTakws3pMUZc6UkBNqtZgg7Q04lNmWWc/W0wPGN0gHxG90xmlOFGHHtxp9QnicBb1NXMjGWg==
core-opera cJSZXUAtHF2DLznDEFfo5Owuc9YQh5pg1qCb1TDhtkDZ4Q4za1dTIM0WZYbARd7IN83OX1UB2wd03BSDmCQAFQ==
core-gearcoleco todwg9FhUzIBe1xkut+HOKmXvwIHgLSNKwERJm2yfJMY7gx/S1MHITHWWUHL3qxSmApacEucr9nZfpuTqVcjpA==
core-vice_x64sc gNnVRa/aXmzMXp1+7WXdlW7nIx21O2lS2j4eFt5dun8U6XnSKsqSpsyguJiotlKxzEGtzuE0BZRdSnh/YJQdFA==
core-puae at/pvoBtpVsMlUyG3LCFOX6iGP4wQzbSaiATrJe8ydiuJVTH/2Eta6veMX6VUsEKd6ClU8SnTMOjqXn70qIqPg==
""".split("\n") if line)


def _fetch(package):
    """Download one package, verify it, unpack its regular files. Only whole, verified packages appear."""
    done = CACHE / package
    with _lock:
        if done.is_dir():
            return done
        CACHE.mkdir(parents=True, exist_ok=True)
        url = f"https://registry.npmjs.org/@emulatorjs/{package}/-/{package}-{VERSION}.tgz"
        with tempfile.TemporaryDirectory(dir=CACHE) as tmp:
            archive, out, digest = Path(tmp) / "p.tgz", Path(tmp) / "out", hashlib.sha512()
            with urllib.request.urlopen(url, timeout=60) as src, open(archive, "wb") as dst:
                while chunk := src.read(65536):
                    digest.update(chunk)
                    dst.write(chunk)
            if base64.b64encode(digest.digest()).decode() != HASHES[package]:
                raise RuntimeError(f"{package}: download does not match its pinned hash")
            with tarfile.open(archive) as tar:
                for m in tar:
                    parts = Path(m.name).parts[1:]
                    if not m.isfile() or not parts or ".." in parts:
                        continue
                    target = out.joinpath(*parts)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with tar.extractfile(m) as src, open(target, "wb") as dst:
                        shutil.copyfileobj(src, dst)
            out.rename(done)
    return done


def resolve(file):
    """``(package folder, path inside it)`` for a URL below EmulatorJS's data folder."""
    if file.startswith("cores/"):
        rest = file[6:]
        stem = rest.removeprefix("reports/").removesuffix(".json").removesuffix(".data")
        for suffix in ("-wasm", "-legacy", "-thread"):
            stem = stem.removesuffix(suffix)
        if f"core-{stem}" not in HASHES:
            raise KeyError(file)
        return _fetch(f"core-{stem}"), rest
    return _fetch("emulatorjs"), "data/" + file
