#!/usr/bin/env python3
"""Emit a standalone, readable build.yml for a blank GitHub repo. No opaque payloads."""
from pathlib import Path
import textwrap
import sys

root = Path(__file__).resolve().parents[1]
src = (root / ".github/workflows/build.yml").read_text(encoding="utf-8")
files = [
    ["tools/build_importer.sh", "tools/importer-cli.patch", "tools/importer-linux.patch", "tools/LinuxMedia.cs", "tests/RuCheck.csproj", "tests/RuCheck.cs", "tools/check_ru.py"],
    ["tools/prepare_android.sh", "tools/patch_apk.py", "tools/Welcome.smali",
     "Config/DefaultEngine.ini", "Config/DefaultDeviceProfiles.ini", "Config/DefaultScalability.ini",
     "tools/sign_build.sh", "tests/verify_apk.py"]
]
for group in files:
    start = src.index("      - name: Checkout kit\n")
    end = src.index("      - uses: actions/setup-", start)
    steps = []
    for path in group:
        data = (root / path).read_text(encoding="utf-8")
        if "END_GUSI_SOURCE" in data or "$" + "{{" in data:
            raise ValueError(f"Unescaped workflow expression in {path}")
        command = f"mkdir -p {Path(path).parent}\ncat > {path} <<'END_GUSI_SOURCE'\n{data.rstrip()}\nEND_GUSI_SOURCE\n"
        steps.append("      - name: Write " + path + "\n        shell: bash\n        run: |\n" + textwrap.indent(command, "          "))
    src = src[:start] + "".join(steps) + src[end:]
target = Path(sys.argv[1])
if target.resolve() == root / ".github/workflows/build.yml":
    raise ValueError("Choose a separate output location")
target.write_text("# Standalone Android workflow. Save as .github/workflows/build.yml\n"+src, encoding="utf-8")

