#!/usr/bin/env python3
"""Read back the final signed APK, including actual DEX instructions and INIs."""
import io
import json
from pathlib import Path
import re
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from patch_apk import HELPER, OBB, ROOT, release_version, certificate, inspect_apk, run, sha, require, engine_layer


def inspect_input(z, work):
    """Only report evidence. Dynamic positions and game behavior require a device."""
    lib = work / "libUnreal.so"
    lib.write_bytes(z.read("lib/arm64-v8a/libUnreal.so"))
    symbols = run("readelf", "--dyn-syms", "--wide", lib)
    queries = ["AMotionEvent_getPointerId", "AMotionEvent_getPointerCount", "AMotionEvent_getAction"]
    stats = {"android_imports": [s for s in queries if s in symbols],
             "ui_json_files": 0, "button_nodes": 0, "offscreen_at_load": [],
             "multi_touch_runtime": "not tested", "interactive_bounds": "not tested"}

    def walk(node, file):
        if not isinstance(node, dict):
            return
        if node.get("c") == "Button":
            stats["button_nodes"] += 1
            layout = (node.get("slot") or {}).get("LayoutData") or {}
            left = (layout.get("Offsets") or {}).get("Left")
            if isinstance(left, (float, int)) and left <= -9000:
                stats["offscreen_at_load"].append(file + "/" + node.get("n", "?"))
        for ch in node.get("ch", []) or []:
            walk(ch, file)
    with zipfile.ZipFile(io.BytesIO(z.read(OBB))) as obb:
        for name in obb.namelist():
            if "/Data/UI/" in name and name.endswith(".json"):
                stats["ui_json_files"] += 1
                walk(json.loads(obb.read(name)).get("tree"), Path(name).stem)
    return stats


def verify(before, after):
    report = json.loads(after.with_suffix(".json").read_text())
    require(release_version(before) == report["version"] and sha(before) == report["source_sha256"] and sha(after) == report["apk_sha256"], "Unexpected APK hash")
    require(inspect_apk(before) == inspect_apk(after), "Bad metadata")
    require(certificate(after) == report["certificate_sha256"], "Bad signing certificate")
    run("zipalign", "-c", "-P", "16", "4", after)
    with tempfile.TemporaryDirectory() as work, zipfile.ZipFile(before) as a, zipfile.ZipFile(after) as b:
        work = Path(work)
        dex = [m for m in report["modified"] if m.endswith(".dex")]
        require(len(dex) == 2, "Expected two DEX files")
        launcher, helper = sorted(dex, key=lambda x: x not in a.namelist())
        require(launcher in a.namelist() and helper not in a.namelist(), "Incorrect DEX placement")
        for entry in dex:
            (work / entry).write_bytes(b.read(entry))
            run("dexdump", "-c", work / entry)
        code = run("dexdump", "-d", work / launcher, raw=True).decode("utf-8", "replace")
        ui = run("dexdump", "-d", work / helper, raw=True).decode("utf-8", "replace")
        require(code.count(HELPER + ".show:") == 2, "Check normal/permissions launch paths")
        for func in ("resume", "dispose"):
            require(HELPER + "." + func + ":" in code, "Missing " + func)
        for token in ("setPositiveButton:", "setNegativeButton:", "setCancelable:", "setCanceledOnTouchOutside:",
                      "dismiss:", "android.intent.action.VIEW", "Ljava/lang/Exception;", "https://t.me/GusiGame_TG"):
            require(token in ui, "Missing " + token)
        require(re.findall(r'https://t\.me/[^"]+', ui) == ["https://t.me/GusiGame_TG"], "Wrong Telegram URL")
        require(a.read("AndroidManifest.xml") == b.read("AndroidManifest.xml"), "Manifest changed")
        require(a.read("resources.arsc") == b.read("resources.arsc"), "Resources changed")
        report["input_static"] = inspect_input(b, work)
        info = report["graphics"]
        if info["overlay"] is None:
            require(a.read(OBB) == b.read(OBB), "Original graphics changed")
        else:
            with zipfile.ZipFile(io.BytesIO(a.read(OBB))) as original, zipfile.ZipFile(io.BytesIO(b.read(OBB))) as patched:
                require(set(patched.namelist()) == set(original.namelist()) | {info["overlay"]}, "New OBB files")
                require(all(original.read(n) == patched.read(n) for n in original.namelist()), "Changed base OBB")
                base = work / "base.pak"
                base.write_bytes(original.read(next(n for n in original.namelist() if n.endswith(".pak"))))
                overlay = work / "patch.pak"
                overlay.write_bytes(patched.read(info["overlay"]))
                require(sha(overlay) == info["overlay_sha256"], "Bad embedded pak")
                require(set(run("repak", "list", overlay).splitlines()) == set(info["files"]), "Bad INI set")
                for path in info["files"]:
                    name = Path(path).name.replace("Android", "Default", 1)
                    data = (ROOT / "Config" / name).read_bytes()
                    if name == "DefaultEngine.ini":
                        data = engine_layer(run("repak", "get", base, path, raw=True), data)
                    require(data.decode("utf-8-sig") == run("repak", "get", overlay, path, raw=True).decode("utf-8-sig"),
                            "Embedded INI and source differ: " + name)
    after.with_suffix(".json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
    print("OK: signed APK, metadata, DEX, dialog, OBB and graphics")


if __name__ == "__main__":
    verify(Path(sys.argv[1]), Path(sys.argv[2]))

