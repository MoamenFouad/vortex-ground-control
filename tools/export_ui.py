"""Export the Qt Designer design to Python. Run it after every change in Designer:

    python tools/export_ui.py

form.ui       -> UI_MainWindow.py   (pyuic5)
resources.qrc -> resources_rc.py    (pyrcc5)

Use this instead of calling pyuic5 yourself: Qt Designer 6 writes Qt::AlignmentFlag::AlignCenter where
pyuic5 only understands Qt::AlignCenter, and would export Python that does not run. form.ui is not changed.
"""
import re
import subprocess
import sys
import tempfile
from pathlib import Path

STATION = Path(__file__).resolve().parent.parent / "src" / "VortexStation"


def qt5Names(xml):
    shorten = lambda match: re.sub(r"(\w+)::\w+::(\w+)", r"\1::\2", match.group())
    return re.sub(r"<(enum|set)>.*?</\1>", shorten, xml)


def export(target=STATION):
    with tempfile.TemporaryDirectory() as folder:
        form = Path(folder) / "form.ui"
        form.write_text(qt5Names((STATION / "form.ui").read_text(encoding="utf-8")), encoding="utf-8")
        subprocess.run([sys.executable, "-m", "PyQt5.uic.pyuic", "--from-imports", "form.ui", "-o", "UI_MainWindow.py"],
                       cwd=folder, check=True)
        code = (Path(folder) / "UI_MainWindow.py").read_text(encoding="utf-8")
    compile(code, "UI_MainWindow.py", "exec")      # stop here rather than replace a working file with a broken one
    (Path(target) / "UI_MainWindow.py").write_text(code, encoding="utf-8")
    subprocess.run([sys.executable, "-m", "PyQt5.pyrcc_main", "resources.qrc", "-o", str(Path(target) / "resources_rc.py")],
                   cwd=STATION, check=True)


if __name__ == "__main__":
    export()
    print("Exported UI_MainWindow.py and resources_rc.py")
