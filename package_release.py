"""打包当前 dist，解压自检，同时生成源码压缩包。"""

from pathlib import Path
import subprocess, zipfile, hashlib, os, time, tempfile, argparse

out = Path("releases")
out.mkdir(exist_ok=True)
parser = argparse.ArgumentParser()
parser.add_argument("--dist", type=Path, default=Path("dist/OptiCalc"))
dist = parser.parse_args().dist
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
assert (dist / "_internal/VERSION").read_text(encoding="utf8").strip() == version
# Only ship maintained documents and sources. Never include local review drafts.
manual = [
    Path("README.md"), Path("CHANGELOG.md"), Path("VERSION"),
    *(doc / name for name in ("flow-guide.txt", "typography.txt", "formulas.md",
                              "roadmap.md", "tests.txt", "asphere-sag-plan.md", "asphere-comparison.csv")),
    *sorted((doc / "licenses").glob("*.txt")),
    *(doc / (name + ".png") for name in
      "angle asphere camera curve diffraction fabrication lens_power mini sag steepness triangle trig".split()),
]
assert all(p.is_file() for p in manual)
_pack(
    release,
    [(p, p.relative_to(dist)) for p in sorted(dist.rglob("*"))]
    + [(p, p) for p in manual],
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
    r.check_returncode()
with zipfile.ZipFile(release) as z:
    assert not any(name.endswith("PROMPT_v1.2.md") for name in z.namelist())
win_digest = hashlib.sha256(release.read_bytes()).hexdigest()
report += f"{release.name}  {release.stat().st_size} bytes  CRC OK\n"
report += f"SHA256  {win_digest}\n"
(doc / "release.txt").write_text(report, "utf8")
sources = [
    Path(name) for name in (
        ".gitattributes .gitignore .github/workflows/ci-release.yml OptiCalc.spec "
        "bootstrap.bat build.bat run.bat main.py optical.ico package_release.py "
        "requirements.txt screens.py validate.py pytest.ini ui/chevron.svg ui/chevron-up.svg"
    ).split()
]
for directory in ("core", "ui", "services", "visualization", "tests"):
    sources.extend(p for p in sorted(Path(directory).glob("*.py"))
                   if p.name != "test_sag_pilot.py")
assert all(p.is_file() for p in sources)
source = out / f"OptiCalc-{version}-Source.zip"
_pack(source, [(p, p) for p in manual + sources + [doc / "release.txt"]])
with zipfile.ZipFile(source) as z:
    assert not any(name.endswith("PROMPT_v1.2.md") for name in z.namelist())
src_digest = hashlib.sha256(source.read_bytes()).hexdigest()
checksums = [
    f"{win_digest}  {release.name}",
    f"{src_digest}  {source.name}",
]
(out / f"OptiCalc-{version}-SHA256.txt").write_text("\n".join(checksums) + "\n", "ascii")
print(report + f"{source.name}  {source.stat().st_size} bytes  CRC OK\nSHA256  {src_digest}\n")
