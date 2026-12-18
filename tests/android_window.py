"""Offline instrumentation via adb on the disposable Actions emulator only."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
import sys
import time
import xml.etree.ElementTree as ET


def adb(*args, raw=False):
    data = subprocess.check_output(["adb", *map(str, args)], timeout=25)
    return data if raw else data.decode("utf-8").replace("\r", "")


def sh(*args):
    return adb("shell", *args).strip()


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def dump_nodes():
    sh("uiautomator", "dump", "/sdcard/window.xml")
    root = ET.fromstring(sh("cat", "/sdcard/window.xml"))
    return [node.attrib for node in root.iter("node")]


def read_dialog(package, tries):
    msg = "ЭТОТ ПОРТ БЫЛ СДЕЛАН С ЛЮБОВЬЮ ОТ GusiGame"
    last = []
    for _ in range(tries):
        try:
            last = [node for node in dump_nodes() if node["package"] == package]
        except (ET.ParseError, subprocess.SubprocessError):
            last = []
        text = {n["text"].casefold(): n for n in last}
        if msg.casefold() in text and "пропустить" in text and "подписаться на канал" in text:
            return text
        time.sleep(1)
    print("Visible application text:", [n["text"] for n in last if n["text"]])
    raise RuntimeError("Dialog message or button missing")


def bounds(node, dpi):
    require(node["clickable"] == node["enabled"] == "true", "Inactive button")
    l, t, r, b = map(int, re.findall(r"-?\d+", node["bounds"]))
    require(0 <= l < r <= 2400 and 0 <= t < b <= 1080, "Button outside landscape screen")
    return dict(px=[l, t, r, b], dp=[round((r-l)*160/dpi, 1), round((b-t)*160/dpi, 1)])


def run(apk):
    out = Path("window")
    out.mkdir(exist_ok=True)
    spec = json.loads(apk.with_suffix(".json").read_text())
    with apk.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    require(digest == spec["apk_sha256"], "Unexpected artifact")
    package, launcher = spec["package"], spec["launcher"]
    require(package == "com.refluxplayer.app" and launcher == "com.epicgames.unreal.SplashActivity",
            "Review the new launch path before testing")
    dpi = int(re.findall(r"(\d+)", sh("wm", "density"))[-1])
    print("Installed APK", digest, "density", dpi, flush=True)
    adb("logcat", "-c")
    print(sh("am", "start", "-W", "-a", "android.intent.action.MAIN", "-c",
             "android.intent.category.LAUNCHER", "-n", package+"/"+launcher))
    nodes = read_dialog(package, 6)
    (out/"dialog.png").write_bytes(adb("exec-out", "screencap", "-p", raw=True))
    rects = {key: bounds(nodes[key], dpi) for key in ["пропустить", "подписаться на канал"]}
    a, b = (item["px"] for item in rects.values())
    require(a[2] <= b[0] or b[2] <= a[0] or a[3] <= b[1] or b[3] <= a[1], "Overlapping buttons")
    print("Buttons:", json.dumps(rects, ensure_ascii=False))
    require(all(min(rect["dp"]) >= 48 for rect in rects.values()), "Smaller than 48 dp")
    sh("input", "keyevent", "KEYCODE_BACK")
    read_dialog(package, 2)
    sh("input", "tap", 32, 90)
    read_dialog(package, 2)
    start_tag = "com.epicgames.unreal.GameActivity"
    def transitions():
        log = adb("logcat", "-d", "-s", "ActivityTaskManager:I", "ActivityManager:I")
        return [line for line in log.splitlines() if "START " in line]
    require(not any(start_tag in line for line in transitions()), "Game started before skip")
    # Check a point just inside the edge of Skip farthest from the other button.
    inset = max(1, round(4*dpi/160))
    x = a[0]+inset if a[0] < b[0] else a[2]-inset
    y = (a[1]+a[3])//2
    sh("input", "tap", x, y)
    for _ in range(20):
        jumps = transitions()
        if any(start_tag in line for line in jumps):
            break
        time.sleep(0.25)
    require(sum(start_tag in line for line in jumps) == 1, "Expected one handoff to GameActivity")
    require(not any("android.intent.action.VIEW" in line for line in jumps), "Skip opened external app")
    report = dict(sha256=digest, api=sh("getprop","ro.build.version.sdk"), density=dpi,
                  buttons=rects, skip_edge_tap_px=[x,y], back_ignored=True, outside_ignored=True, skip_to_game_activity=True,
                  game_data=False, tests_in_3d=False)
    (out/"dialog.json").write_text(json.dumps(report, ensure_ascii=False, indent=2)+"\n")
    print("OK: dialog text, hit bounds, Back, outside tap, Skip and Activity transition")


if __name__ == "__main__":
    try:
        run(Path(sys.argv[1]))
    except Exception:
        print(adb("logcat", "-d", "-s", "AndroidRuntime:E", "ActivityTaskManager:I")[-3200:])
        raise
