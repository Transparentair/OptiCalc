"""打包当前 dist，解压自检，同时生成源码压缩包。"""

from pathlib import Path
import subprocess, zipfile, hashlib, os, time, tempfile, shutil

out = Path("releases")
out.mkdir(exist_ok=True)
dist = Path("dist/OptiCalc")
doc = Path("docs")
version = Path("VERSION").read_text(encoding="utf-8").strip()
if not version:
    raise SystemExit("VERSION must not be empty")
release = out / f"OptiCalc-{version}-Win64.zip"


def _pack(archive, pairs):
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for p, n in pairs:
            if p.is_file():
                z.write(p, "OptiCalc/" + Path(n).as_posix())
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
    print(archive.name, archive.stat().st_size)


assert (dist / "OptiCalc.exe").exists()
_pack(
    release,
    [(p, p.relative_to(dist)) for p in dist.rglob("*")]
    + [(p, p) for p in doc.rglob("*") if p.name != "release.txt"]
    + [(Path("README.md"), "README.md")],
)
with tempfile.TemporaryDirectory(prefix="光学验证") as tmp:
    dest = Path(tmp)
    with zipfile.ZipFile(release) as z:
        z.extractall(dest)
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.upper().startswith(("PYTHON", "CONDA", "VIRTUAL_ENV", "QT_"))
    }
    env["PATH"] = r"C:\Windows\System32;C:\Windows"
    start = time.monotonic()
    r = subprocess.run(
        [str(dest / "OptiCalc/OptiCalc.exe"), "--verify"], cwd=dest, env=env, timeout=45
    )
    elapsed = time.monotonic() - start
    report = (
        release.name

        + "\nZIP CRC verified. Extracted into a fresh Chinese path. PATH = "
        + env["PATH"]
        + "\nOptiCalc.exe --verify\nExit code = "
        + str(r.returncode)
        + "\nElapsed incl. GUI checks = %.3f s\n" % elapsed
    )
    print(report)
    (doc / "release.txt").write_text(report, "utf8")
    r.check_returncode()
_pack(
    out / f"OptiCalc-{version}-Source.zip",
    [
        (p, p)
        for p in Path(".").rglob("*")
        if not set(p.parts)
        & {
            "PROMPT_v1.2.md",
            "build",
            "dist",
            "releases",
            "__pycache__",
            ".pytest_cache",
            ".ruff_cache",
            ".venv",
            ".git",
        }
    ],
)

source = out / f"OptiCalc-{version}-Source.zip"
for archive in (release, source):
    with zipfile.ZipFile(archive) as z:
        assert not any(name.endswith("PROMPT_v1.2.md") for name in z.namelist())
    report += f"{archive.name}  {archive.stat().st_size} bytes  CRC OK\n"
    report += f"SHA256  {hashlib.sha256(archive.read_bytes()).hexdigest()}\n"
(doc / "release.txt").write_text(report, "utf8")
print(report)
