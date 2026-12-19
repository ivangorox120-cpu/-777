"""No actual game data or personal APK is used in Actions."""
from android_window import adb, sh, require, read_dialog, bounds
import time

package = "com.gusigame.offline"
launcher = "com.epicgames.unreal.SplashActivity"

def session_events(log):
    # Android 11 can keep previous system-buffer lines across logcat -c.
    # Anchor both the file check and the handoff to this launcher intent.
    lines = log.splitlines()
    starts = [i for i, line in enumerate(lines) if "ActivityTaskManager: START " in line
              and "cmp="+package+"/"+launcher in line and "android.intent.category.LAUNCHER" in line]
    require(starts, "Launcher intent absent from system log")
    current = lines[starts[-1]+1:]
    hits = [line for line in current if "ActivityTaskManager: START " in line
            and "cmp="+package+"/com.epicgames.unreal.GameActivity" in line]
    verified = [line for line in current if "GGFixture" in line and "FILES_VERIFIED_" in line]
    return hits, verified

def launch():
    print(sh("am", "start", "-W", "-a", "android.intent.action.MAIN", "-c",
             "android.intent.category.LAUNCHER", "-n", package+"/"+launcher))
    nodes = read_dialog(package, 6)
    a = bounds(nodes["пропустить"],420)["px"]
    sh("input","tap",(a[0]+a[2])//2,(a[1]+a[3])//2)
    for i in range(60):
        jumps=adb("logcat","-b","main","-b","system","-d","-v","threadtime","-s","ActivityTaskManager:I","GGFixture:I")
        hits,verified=session_events(jumps)
        if hits:
            print(*verified,*hits,sep="\n")
            require(len(hits)==1,"Multiple handoffs")
            require(len(verified)==1,"Expected a single file check before handoff")
            break
        time.sleep(0.25)
    else:
        raise RuntimeError("No handoff to GameActivity")
    sh("am","force-stop",package)
    return verified[0]

try:
    for app in [package, "com.refluxplayer.app"]:
        require("package:" in sh("pm","path",app),"Missing "+app)
    first=launch()
    require("FILES_VERIFIED_INSTALL" in first, "Expected initial extraction")
    print("OK: both installed, initial extraction, files and one GameActivity handoff")
    time.sleep(2)
    second=launch()
    require("FILES_VERIFIED_WARM" in second and "FILES_VERIFIED_INSTALL" not in second,"Unexpected reinstall")
    print("OK: warm start, content intact and manifest unchanged")
except Exception:
    print(adb("logcat","-d","-s","AndroidRuntime:E","ActivityTaskManager:I")[-3600:])
    raise

