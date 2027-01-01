"""Build dist\\FairyAI-Setup-<version>.exe: Python, the libraries in .venv and Fairy in one installer.

    .\\.venv\\Scripts\\python.exe tools\\build_installer.py

Pass --public to exclude the local eye image from a public release.
Needs Inno Setup 6. Fairy starts parts of itself with `python -m`, so Python is packed as it is.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "packaging")]
import art  # noqa: E402

from fairy import __version__  # noqa: E402
from fairy.model_files import load_catalog  # noqa: E402

STAGE = ROOT / "build" / "package"
SKIP_LIB = ("test", "idlelib", "tkinter", "turtledemo", "ensurepip", "lib2to3", "site-packages")
SKIP_PACKAGES = (
    "pip", "pip-*", "ruff", "ruff-*", "__editable__*", "fairy_ai*", "PyWin32.chm", "pythonwin", "__pycache__",
    "direct_url.json",  # pip notes there which folder of this PC a wheel came from
)  # fmt: skip
SKIP_QT = (
    "qml", "metatypes", "typesystems", "include", "doc", "support", "scripts", "glue", "*.lib",
    "*.pyi", "*debug*", "assistant.exe", "balsam*.exe", "designer.exe", "linguist.exe", "l*.exe",
    "qml*.exe", "qsb.exe", "rcc.exe", "svgtoqml.exe", "uic.exe", "__pycache__",
)  # fmt: skip


def downloads() -> dict[str, int]:
    """Bytes to fetch for each choice in the install window. A model to talk with brings the engine along."""
    catalog = load_catalog()
    engine = catalog.engine.file.bytes
    model = {m.key: m.file.bytes + m.mmproj.bytes for m in catalog.models}
    return {
        "engine": engine,
        "e4b": model["e4b"] + engine,
        "e2b": model["e2b"] + engine,
        "holo": model["holo"],
        "voice": sum(item.bytes for item in catalog.speech.files),
    }


def copy_eye(data: Path, app: Path, *, public: bool) -> None:
    eye = data / "fairy-eye.png"
    if not public and eye.is_file():
        shutil.copy2(eye, app / eye.name)
        print("This build carries your eye picture: whoever gets the installer gets it too.")


def main() -> None:
    compilers = [
        Path(os.environ.get(base, "")) / where / "ISCC.exe"
        for base, where in (
            ("LOCALAPPDATA", r"Programs\Inno Setup 6"),
            ("ProgramFiles(x86)", "Inno Setup 6"),
        )
    ]
    inno = next((path for path in compilers if path.is_file()), None)
    if inno is None:
        raise SystemExit("Inno Setup 6 is missing: https://jrsoftware.org/isdl.php")
    if STAGE.exists():
        shutil.rmtree(STAGE)
    runtime = STAGE / "runtime"
    base = Path(sys.base_prefix)
    runtime.mkdir(parents=True)
    for name in ("*.exe", "*.dll", "LICENSE.txt"):
        for file in base.glob(name):
            shutil.copy2(file, runtime)
    cache = shutil.ignore_patterns("__pycache__")
    shutil.copytree(base / "DLLs", runtime / "DLLs", ignore=cache)
    shutil.copytree(
        base / "Lib", runtime / "Lib", ignore=shutil.ignore_patterns("__pycache__", *SKIP_LIB)
    )
    source, packages = ROOT / ".venv" / "Lib" / "site-packages", runtime / "Lib" / "site-packages"
    shutil.copytree(source, packages, ignore=shutil.ignore_patterns("PySide6", *SKIP_PACKAGES))
    shutil.copytree(
        source / "PySide6", packages / "PySide6", ignore=shutil.ignore_patterns(*SKIP_QT)
    )
    for file in (source / "PySide6").glob("msvcp140*.dll"):
        shutil.copy2(file, runtime)  # A fresh PC may not have Microsoft's C++ runtime
    (packages / "fairy.pth").write_text("..\\..\\..\\app\n", encoding="utf-8")
    listed = subprocess.run(
        ["git", "ls-files", "-z", "-co", "--exclude-standard", "fairy", "plugins/minecraft",
         "site/motion", "site/motion.html", "site/eye.webp", "site/eye.js", "site/gallery.js",
         "THIRD_PARTY_NOTICES.md"],
        cwd=ROOT, capture_output=True, check=True,
    ).stdout.decode()  # fmt: skip
    for name in filter(None, listed.split("\0")):
        target = STAGE / "app" / name
        if (ROOT / name).is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(ROOT / name, target)
    from fairy import paths  # The eye picture lives with this PC's data, not in Git

    copy_eye(paths.data_dir(), STAGE / "app", public="--public" in sys.argv)
    pictures = ROOT / "build" / "art"
    sizes = downloads()
    art.make(pictures, sizes)
    icon = pictures / "fairy.ico"
    code = ROOT / "build" / "launcher.cs"
    text = (ROOT / "packaging" / "launcher.cs").read_text(encoding="utf-8")
    code.write_text(text.replace("@VERSION@", __version__), encoding="utf-8-sig")
    compiler = Path(os.environ["SystemRoot"], r"Microsoft.NET\Framework64\v4.0.30319\csc.exe")
    subprocess.run(
        [compiler, "/nologo", "/target:winexe", "/r:System.Windows.Forms.dll", f"/win32icon:{icon}",
         f"/out:{STAGE / 'Fairy.exe'}", code],
        check=True,
    )  # fmt: skip
    if "--stage" in sys.argv:
        return
    sizes["program"] = sum(file.stat().st_size for file in STAGE.rglob("*") if file.is_file())
    megabytes = [f"/D{name.capitalize()}Mb={size // 1_000_000 + 1}" for name, size in sizes.items()]
    subprocess.run(
        [inno, "/Q", f"/DVersion={__version__}", f"/DStage={STAGE}", f"/DArt={pictures}",
         f"/DFonts={art.FONTS}", *megabytes, f"/O{ROOT / 'dist'}",
         ROOT / "packaging" / "fairy.iss"],
        check=True,
    )  # fmt: skip
    print(ROOT / "dist" / f"FairyAI-Setup-{__version__}.exe")


if __name__ == "__main__":
    main()
