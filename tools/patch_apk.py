#!/usr/bin/env python3
"""Build a clearly labelled GusiGame variant of the signed Reflux Player release."""
from __future__ import annotations

import argparse
import configparser
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = "com.refluxplayer.app"
RELEASES = {
    "0.2.2": "c1f3dc59039b6a4d00b89b738239ba7d548dc01ad7a2cdde563b92d6334bfd5c",
    "0.2.1": "27761c549d006e7a69af63014f83d802b62144ab8941de773baedbe0a6a996f0",
    "0.2.0": "e37592e8fd54c8b6ad290a969863bec2c7350d2f5f2464089053fafbc067cfa4",
    "0.1.3": "4c635c3bc139bc4e9e2cda45b861585aab8008e5f54c82965be2298823a68668",
    "0.1.2": "068b1c2c6e439999cbcee4ded52b837d1e9fd1e43c750bc67a00cd26ab4cfcf7",
}
SIGNER = "ce76eca7ba2fc70958b15e34c69a6fde51781c0166220137e8780ff670d50060"
HELPER = "Lorg/gusigame/welcome/Welcome;"
OBB = "assets/main.obb.png"
ENGINE_INI_SHA = "9b9659feb18234f362693befb0f480666ffb4465a64d5e1c949df7484b3c4621"
APKTOOL_SHA = "dbf930b076c6b9be08d57c449cacefc3bdd6b71ebd59b3066fc0e1f5b14f9423"
OLD_SIG = re.compile(r"META-INF/(?:[^/]+\.(?:MF|SF|RSA|DSA|EC)|SIG-[^/]+)", re.I)
DEX = re.compile(r"classes([1-9][0-9]*)?\.dex")
SECRETS = ("KS_PASS", "KEY_PASS", "ANDROID_KEYSTORE_B64")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def sha(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def run(*args, sensitive=False, raw=False):
    env = os.environ.copy()
    for name in SECRETS:
        if not sensitive or name == "ANDROID_KEYSTORE_B64":
            env.pop(name, None)
    if sensitive:
        env["KEY_PASS"] = env.get("KEY_PASS") or env["KS_PASS"]
    p = subprocess.run([str(x) for x in args], capture_output=True, env=env)
    if p.returncode:
        err = (p.stdout + p.stderr)[-3000:].decode("utf-8", "replace")
        raise RuntimeError(f"{Path(args[0]).name} exited with {p.returncode}\n{err}")
    return p.stdout if raw else p.stdout.decode("utf-8")


def release_version(path):
    digest = sha(path)
    for version, known in RELEASES.items():
        if digest == known:
            return version
    raise ValueError("APK checksum mismatch. Supported upstream releases: " + ", ".join(RELEASES))


def certificate(path):
    info = run("apksigner", "verify", "--print-certs", path)
    certs = re.findall(r"^Signer #\d+ certificate SHA-256 digest: ([0-9a-fA-F]{64})$", info, re.M)
    require(len(certs) == 1, "Expected one APK signer")
    return certs[0].lower()


def inspect_apk(path):
    data = run("aapt2", "dump", "badging", path)
    package = re.search(r"^package: name='([^']+)'.*?versionName='([^']+)'", data, re.M)
    require(package and package[1] == PACKAGE and package[2] in RELEASES, "Unexpected package or version")
    launch = re.findall(r"^launchable-activity: name='([^']+)'", data, re.M)
    require(len(launch) == 1, "One LAUNCHER activity is required")
    name = launch[0]
    if name.startswith("."):
        name = PACKAGE + name
    require(re.fullmatch(r"[a-zA-Z0-9_$]+(?:\.[a-zA-Z0-9_$]+)+", name), "Bad launcher")
    tree = run("aapt2", "dump", "xmltree", path, "--file", "AndroidManifest.xml")
    meta = dict(re.findall(r'android:name\([^)]*\)="com\.epicgames\.unreal\.GameActivity\.(\w+)"[^\n]*\n[^\n]*?android:value\([^)]*\)="([^"]*)"', tree))
    require(meta.get("EngineVersion") == "5.8.4" and meta.get("CookedFlavors") == "ASTC",
            "Wrong Unreal version or cooked texture format")
    require(meta.get("ProjectName") == "DrunkenGoddess", "Unexpected Unreal project")
    require(meta.get("StartupPermissions") == "", "New startup permission flow needs review")
    return name, meta, package[2]


def redirect(src, owner, signature):
    method = re.compile(r"^\.method [^\n]* " + re.escape(signature) + r"\n.*?^\.end method", re.M | re.S)
    blocks = list(method.finditer(src))
    require(len(blocks) == 1, "Method layout changed: " + signature)
    m = blocks[0]
    code = m[0]
    tail = re.compile(r"    iget-object (?P<r>v\d+), p0, " + re.escape(owner) +
                      r"->GameActivityIntent:Landroid/content/Intent;\s+"
                      r"invoke-virtual \{p0, (?P=r)\}, " + re.escape(owner) +
                      r"->startActivity\(Landroid/content/Intent;\)V\s+(?:\.line \d+\s+)?"
                      r"invoke-virtual \{p0\}, " + re.escape(owner) +
                      r"->finish\(\)V\s+(?:\.line \d+\s+)?"
                      r"invoke-virtual \{p0, v\d+, v\d+\}, " + re.escape(owner) +
                      r"->overridePendingTransition\(II\)V(?=\s+(?:\.line \d+\s+)?:cond_\w+\s+return-void)")
    # Reuse the stock Intent and registers. Both grant and normal paths end in return-void.
    def replace(match):
        reg = match["r"]
        return (f"    iget-object {reg}, p0, {owner}->GameActivityIntent:Landroid/content/Intent;\n"
                f"    invoke-static {{p0, {reg}}}, {HELPER}->show({owner}Landroid/content/Intent;)V")
    edited, n = tail.subn(replace, code)
    require(n == 1, "Unrecognized handoff to GameActivity in " + signature)
    return src[:m.start()] + edited + src[m.end():]


def edit_launcher(src, owner):
    require(f".class public {owner}\n" in src and ".super Landroid/app/Activity;\n" in src,
            "Unsupported launcher class or parent")
    require("gusiWelcome" not in src and not re.search(r"^\.method .* on(?:Resume|Destroy)\(", src, re.M),
            "Already patched or lifecycle methods changed")
    for signature in ("onCreate(Landroid/os/Bundle;)V", "onRequestPermissionsResult(I[Ljava/lang/String;[I)V"):
        src = redirect(src, owner, signature)
    field = ".field private WaitForPermission:Z"
    require(src.count(field) == 1, "Missing permission field")
    src = src.replace(field, field + f"\n.field public gusiWelcome:{HELPER}")
    pause = "    invoke-super {p0}, Landroid/app/Activity;->onPause()V"
    require(src.count(pause) == 1, "Missing stock onPause")
    # The original splash calls finish even when opening a browser. Keep it alive while needed.
    src = src.replace(pause, pause + f"""
    iget-object v0, p0, {owner}->gusiWelcome:{HELPER}
    if-eqz v0, :gusi_stock_pause
    return-void
    :gusi_stock_pause""")
    return src + f"""
.method protected onResume()V
    .locals 1
    invoke-super {{p0}}, Landroid/app/Activity;->onResume()V
    iget-object v0, p0, {owner}->gusiWelcome:{HELPER}
    if-eqz v0, :end
    invoke-virtual {{v0}}, {HELPER}->resume()V
    :end
    return-void
.end method

.method protected onDestroy()V
    .locals 1
    iget-object v0, p0, {owner}->gusiWelcome:{HELPER}
    if-eqz v0, :end
    invoke-virtual {{v0}}, {HELPER}->dispose()V
    const/4 v0, 0x0
    iput-object v0, p0, {owner}->gusiWelcome:{HELPER}
    :end
    invoke-super {{p0}}, Landroid/app/Activity;->onDestroy()V
    return-void
.end method
"""


def build_dex(work, apk, name, jar):
    require(sha(jar) == APKTOOL_SHA, "Expected verified Apktool 3.0.3")
    with zipfile.ZipFile(apk) as z:
        nums = sorted(int(m[1] or "1") for x in z.namelist() if (m := DEX.fullmatch(x)))
        require(nums and nums == list(range(1, len(nums)+1)), "Unexpected DEX numbering")
    new_num = max(nums) + 1
    decoded = work / "decoded"
    command = ["java", "-Dfile.encoding=UTF-8", "-jar", jar]
    run(*command, "d", "-r", "-o", decoded, apk)
    rel = name.replace(".", "/")
    candidates = list(decoded.glob(f"smali*/{rel}.smali"))
    require(len(candidates) == 1, "Cannot identify one real LAUNCHER implementation")
    require(not list(decoded.glob("smali*/" + HELPER[1:-1] + ".smali")), "Duplicate helper")
    root = candidates[0].relative_to(decoded).parts[0]
    original = "classes.dex" if root == "smali" else root.removeprefix("smali_") + ".dex"
    owner = "L" + rel + ";"
    # Assemble only two DEX files. Preserve every other DEX, all libs and binary resources directly.
    small = work / "assembly"
    small.mkdir()
    for f in ("apktool.yml", "AndroidManifest.xml", "resources.arsc"):
        shutil.copy2(decoded / f, small / f)
    shutil.move(decoded / root, small / root)
    launcher = small / root / (rel + ".smali")
    launcher.write_text(edit_launcher(launcher.read_text(encoding="utf-8"), owner), encoding="utf-8")
    new = small / f"smali_classes{new_num}" / (HELPER[1:-1]+".smali")
    new.parent.mkdir(parents=True)
    smali = (ROOT / "tools/Welcome.smali").read_text(encoding="utf-8").replace("@OWNER@", owner)
    new.write_text(smali, encoding="utf-8")
    out = work / "code.apk"
    run(*command, "b", small, "-o", out)
    extra = f"classes{new_num}.dex"
    with zipfile.ZipFile(out) as z:
        changes = {x: z.read(x) for x in [original, extra]}
    for text in ("https://t.me/GusiGame_TG", "Подписаться на канал", "Пропустить",
                 "ЭТОТ ПОРТ БЫЛ СДЕЛАН С ЛЮБОВЬЮ ОТ GusiGame", "android.intent.action.VIEW"):
        require(text.encode() in changes[extra], "Bad DEX string " + text)
    require(HELPER.encode() in changes[original] and HELPER.encode() in changes[extra], "Broken class link")
    return changes



def engine_layer(original, edits):
    def parser():
        cp = configparser.ConfigParser(interpolation=None)
        cp.optionxform = str
        return cp
    base, diff = parser(), parser()
    base.read_string(original.decode("utf-8-sig"))
    diff.read_string(edits.decode("utf-8-sig"))
    require(diff.sections() == ["SystemSettings"], "Only runtime SystemSettings can be merged")
    require("SystemSettings" in base and "/Script/Engine.RendererSettings" in base, "Missing Android settings")
    base["SystemSettings"].update(diff["SystemSettings"])
    out = io.StringIO()
    base.write(out, space_around_delimiters=False)
    return out.getvalue().encode("utf-8-sig")


def add_config(work, apk, project):
    with zipfile.ZipFile(apk) as z:
        require(z.getinfo(OBB).compress_type == zipfile.ZIP_STORED, "Unexpected compressed OBB")
        obb = work / "main.obb.png"
        obb.write_bytes(z.read(OBB))
    pak_dir = project + "/Content/Paks/"
    with zipfile.ZipFile(obb) as z:
        require(all(e.compress_type == zipfile.ZIP_STORED for e in z.infolist()), "Unexpected compressed member")
        packs = [n for n in z.namelist() if n.startswith(pak_dir) and n.endswith(".pak")]
        require(len(packs) == 1 and packs[0].endswith("-Android_ASTC.pak"), "Unexpected base pak layout")
        orig = work / "base.pak"
        orig.write_bytes(z.read(packs[0]))
        stamp = z.comment
        previous = {i.filename: (i.CRC, i.file_size) for i in z.infolist()}
    folder = project + "/Config/Android/"
    targets = {"Engine": "AndroidEngine.ini", "DeviceProfiles": "AndroidDeviceProfiles.ini",
               "Scalability": "AndroidScalability.ini"}
    index = set(run("repak", "list", orig).splitlines())
    require(folder + targets["Engine"] in index, "No project AndroidEngine.ini")
    for group in ("DeviceProfiles", "Scalability"):
        require(folder + targets[group] not in index, "Refusing to overwrite an existing Android override")
    source = run("repak", "get", orig, folder + targets["Engine"], raw=True)
    require(hashlib.sha256(source).hexdigest() == ENGINE_INI_SHA, "Original AndroidEngine.ini changed")
    built = work / "overlay"
    (built / folder).mkdir(parents=True)
    files = {}
    for group, target in targets.items():
        data = (ROOT / "Config" / ("Default"+group+".ini")).read_bytes()
        if group == "Engine":
            data = engine_layer(source, data)
        else:
            data = data.decode("utf-8-sig").encode("utf-8-sig")
        files[folder+target] = data
        (built / folder / target).write_bytes(data)
    patch = work / (Path(packs[0]).stem + "_1_P.pak")
    run("repak", "pack", "--version", "V11", "--mount-point", "../../../", built, patch)
    require(set(run("repak", "list", patch).splitlines()) == set(files), "Unexpected patch entries")
    for name, data in files.items():
        require(run("repak", "get", patch, name, raw=True) == data, "INI readback failed: " + name)
    member = pak_dir + patch.name
    with zipfile.ZipFile(obb, "a") as z:
        z.writestr(member, patch.read_bytes(), compress_type=zipfile.ZIP_STORED)
    with zipfile.ZipFile(obb) as z:
        require(z.testzip() is None and z.comment == stamp and z.read(member) == patch.read_bytes(), "Invalid OBB")
        require(all((z.getinfo(k).CRC, z.getinfo(k).file_size) == v for k,v in previous.items()),
                "Original OBB files changed")
        require(z.read(packs[0]) == orig.read_bytes(), "Original pak changed")
    return obb.read_bytes(), {"overlay": member, "files": sorted(files), "base_pak_sha256": sha(orig),
                              "overlay_sha256": sha(patch)}


def rewrite(original, target, changes):
    with zipfile.ZipFile(original) as src, zipfile.ZipFile(target, "w", allowZip64=False) as dst:
        names = set(src.namelist())
        require(len(names) == len(src.namelist()), "Duplicate entries")
        for entry in src.infolist():
            if OLD_SIG.fullmatch(entry.filename):
                continue
            # Recompute alignment separately. Never carry the old signing block.
            entry.extra = b""
            if entry.filename in changes:
                dst.writestr(entry, changes[entry.filename])
            else:
                with src.open(entry) as inp, dst.open(entry, "w") as out:
                    shutil.copyfileobj(inp, out, length=1024*1024)
        for name, data in changes.items():
            if name not in names:
                dst.writestr(name, data, compress_type=zipfile.ZIP_STORED)


def verify_contents(original, target, changes):
    with zipfile.ZipFile(original) as a, zipfile.ZipFile(target) as b:
        expected = {p for p in a.namelist() if not OLD_SIG.fullmatch(p)} | set(changes)
        require(expected == {p for p in b.namelist() if not OLD_SIG.fullmatch(p)}, "Unexpected files")
        require(len(b.namelist()) == len(set(b.namelist())), "Duplicate output members")
        for name in sorted(expected):
            if name in changes:
                require(b.read(name) == changes[name], "Mismatch: " + name)
                require(b.getinfo(name).compress_type == zipfile.ZIP_STORED, "Compressed DEX or OBB")
            else:
                require(a.getinfo(name).compress_type == b.getinfo(name).compress_type, "Compression changed")
                with a.open(name) as x, b.open(name) as y:
                    require(hashlib.file_digest(x, "sha256").digest() == hashlib.file_digest(y, "sha256").digest(),
                            "Changed original data: " + name)
        return len(expected) - len(changes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--apktool", type=Path, default=os.environ.get("APKTOOL_JAR"))
    parser.add_argument("--keystore", type=Path, help="Omit to sign once with a temporary test key")
    parser.add_argument("--alias")
    parser.add_argument("--stock-graphics", action="store_true", help="Dialog only, for A/B tests")
    args = parser.parse_args()
    src, dst = args.input.resolve(), args.output.resolve()
    require(not dst.exists() and not dst.with_suffix(".json").exists(), "Choose a new output file name")
    require(dst.suffix == ".apk" and dst != src, "Use a separate .apk")
    require(args.apktool, "Set APKTOOL_JAR or --apktool")
    require(not (args.alias or os.getenv("KS_PASS") or os.getenv("KEY_PASS")) or args.keystore,
            "Incomplete keystore configuration")
    if args.keystore:
        require(args.keystore.is_file() and args.alias and os.getenv("KS_PASS"), "Missing keystore, alias or KS_PASS")
    version = release_version(src)
    require(certificate(src) == SIGNER, "Original certificate mismatch")
    name, meta, declared = inspect_apk(src)
    require(declared == version, "Release and manifest differ")
    print("Verified", PACKAGE, version, name, meta["EngineVersion"], flush=True)
    with tempfile.TemporaryDirectory(prefix="reflux-") as tmp:
        work = Path(tmp)
        changes = build_dex(work, src, name, args.apktool)
        details = {"overlay": None}
        if not args.stock_graphics:
            changes[OBB], details = add_config(work, src, meta["ProjectName"])
        print("Patched:", ", ".join(sorted(changes)), flush=True)
        modified, aligned, final = [work / f"{n}.apk" for n in ("modified", "aligned", "signed")]
        rewrite(src, modified, changes)
        run("zipalign", "-P", "16", "-f", "4", modified, aligned)
        ks, alias = args.keystore, args.alias
        if not ks:
            import secrets
            ks, alias = work / "ephemeral.p12", "gusitest"
            os.environ["KS_PASS"] = secrets.token_hex(24)
            run("keytool", "-genkeypair", "-noprompt", "-keystore", ks, "-alias", alias,
                "-storetype", "PKCS12", "-storepass:env", "KS_PASS", "-keyalg", "RSA", "-keysize", "3072",
                "-validity", "3650", "-dname", "CN=GusiGame Local Test, O=Unofficial Build", sensitive=True)
            print("Temporary signature. A different key cannot update this APK.", flush=True)
        run("apksigner", "sign", "--ks", ks, "--ks-key-alias", alias, "--ks-pass", "env:KS_PASS",
            "--key-pass", "env:KEY_PASS", "--v4-signing-enabled", "false", "--out", final, aligned, sensitive=True)
        run("zipalign", "-c", "-P", "16", "4", final)
        fingerprint = certificate(final)
        require(inspect_apk(final) == (name, meta, version), "Manifest changed")
        kept = verify_contents(src, final, changes)
        report = {"package": PACKAGE, "version": version, "launcher": name, "ue": meta["EngineVersion"],
                  "source_sha256": RELEASES[version], "modified": sorted(changes), "unchanged_entries": kept,
                  "graphics": details, "temporary_key": args.keystore is None, "certificate_sha256": fingerprint,
                  "apk_sha256": sha(final), "zipalign": "ok", "signature": "ok", "device_test": "not run"}
        dst.parent.mkdir(parents=True, exist_ok=True)
        with dst.open("xb") as stream, final.open("rb") as src_file:
            shutil.copyfileobj(src_file, stream, length=1024*1024)
        require(sha(dst) == report["apk_sha256"], "Output copy check failed")
        dst.with_suffix(".json").write_text(json.dumps(report, indent=2)+"\n", encoding="utf-8")
        print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

