"""No actual game data or personal APK is used in Actions."""
from android_window import adb, sh, require, read_dialog, bounds
import hashlib
from pathlib import Path
import time

package = "com.gusigame.offline"
launcher = "com.epicgames.unreal.SplashActivity"
where = "/sdcard/Android/data/" + package + "/files/Pack/"

def launch():
    adb("logcat", "-c")
    print(sh("am", "start", "-W", "-a", "android.intent.action.MAIN", "-c",
             "android.intent.category.LAUNCHER", "-n", package+"/"+launcher))
    nodes = read_dialog(package, 6)
    a = bounds(nodes["пропустить"],420)["px"]
    sh("input","tap",(a[0]+a[2])//2,(a[1]+a[3])//2)
    for i in range(60):
        jumps=adb("logcat","-d","-s","ActivityTaskManager:I","ActivityManager:I")
        hits=[line for line in jumps.splitlines() if " START " in line and "com.epicgames.unreal.GameActivity" in line]
        if hits:
            require(len(hits)==1,"Multiple handoffs")
            break
        time.sleep(0.25)
    else:
        raise RuntimeError("No handoff to GameActivity")
    sh("am","force-stop",package)
    for f in Path("offline/testdata").rglob("*"):
        if f.is_file():
            name=f.relative_to("offline/testdata").as_posix()
            with f.open("rb") as stream:
                expected=hashlib.file_digest(stream,"sha256").hexdigest()
            require(sh("sha256sum",where+name).split()[0]==expected,"Mismatch: "+name)
    return sh("stat","-c","%Y",where+"manifest.json")

try:
    for app in [package, "com.refluxplayer.app"]:
        require("package:" in sh("pm","path",app),"Missing "+app)
    first=launch()
    print("OK: both installed, initial extraction, files and one GameActivity handoff")
    time.sleep(2)
    second=launch()
    require(first==second,"Manifest was restaged")
    print("OK: warm start, content intact and manifest unchanged")
except Exception:
    print(adb("logcat","-d","-s","AndroidRuntime:E","ActivityTaskManager:I")[-3600:])
    raise

