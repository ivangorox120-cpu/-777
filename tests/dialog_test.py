#!/usr/bin/env python3
"""Exercise the actual helper DEX on a JVM using small Android test doubles (optional)."""
from pathlib import Path
import tempfile
import zipfile
import subprocess
import sys
import shutil

# This is a unit test, not Android rendering or device verification.
SOURCES = {
"android/content/Context.java": "package android.content; public class Context {}",
"android/content/DialogInterface.java": """package android.content;
public interface DialogInterface {
    void dismiss();
    interface OnClickListener { void onClick(DialogInterface dialog,int btn); }
}""",
"android/net/Uri.java": """package android.net;
public class Uri {
    public String text;
    public static Uri parse(String s) { Uri v=new Uri(); v.text=s; return v; }
}""",
"android/content/Intent.java": """package android.content;
public class Intent {
    public final String action; public final android.net.Uri uri;
    public Intent(String a,android.net.Uri u){action=a; uri=u;}
}""",
"android/app/Activity.java": """package android.app;
import android.content.*;
public class Activity extends Context {
    public boolean finished, destroyed, noHandler;
    public int gameStarts, urlStarts; public Intent current;
    public boolean isFinishing(){return finished;}
    public boolean isDestroyed(){return destroyed;}
    public void startActivity(Intent intent) {
        if ("android.intent.action.VIEW".equals(intent.action)){
            assert "https://t.me/GusiGame_TG".equals(intent.uri.text);
            if(noHandler)throw new RuntimeException("no handler");
            urlStarts++;
        } else {gameStarts++;current=intent;}
    }
    public void finish(){finished=true;}
    public void overridePendingTransition(int a,int b){}
}""",
"com/epicgames/unreal/SplashActivity.java": """package com.epicgames.unreal;
public class SplashActivity extends android.app.Activity {
    public org.gusigame.welcome.Welcome gusiWelcome;
}""",
"android/app/Dialog.java": """package android.app;
public class Dialog implements android.content.DialogInterface {
    public boolean showing, outside=true;
    public void setCanceledOnTouchOutside(boolean b){outside=b;}
    public void show(){showing=true;}
    public void dismiss(){showing=false;}
}""",
"android/app/AlertDialog.java": """package android.app;
import android.content.*;
public class AlertDialog extends Dialog {
    public static AlertDialog last;
    public boolean cancelable=true;
    public DialogInterface.OnClickListener pos,neg;
    public static class Builder {
        private final AlertDialog dialog=new AlertDialog();
        public Builder(Context c,int theme){}
        public Builder setTitle(CharSequence s){assert s.toString().contains("Hector6729"); return this;}
        public Builder setMessage(CharSequence s){assert s.toString().equals("ЭТОТ ПОРТ БЫЛ СДЕЛАН С ЛЮБОВЬЮ ОТ GusiGame");return this;}
        public Builder setCancelable(boolean v){dialog.cancelable=v;return this;}
        public Builder setPositiveButton(CharSequence s,DialogInterface.OnClickListener l){
            assert s.toString().equals("Подписаться на канал"); dialog.pos=l;return this;}
        public Builder setNegativeButton(CharSequence s,DialogInterface.OnClickListener l){
            assert s.toString().equals("Пропустить"); dialog.neg=l;return this;}
        public AlertDialog create(){last=dialog;return dialog;}
    }
}""",
"Test.java": """import android.app.AlertDialog;
import android.content.Intent;
import com.epicgames.unreal.SplashActivity;
import org.gusigame.welcome.Welcome;
public class Test {
    public static void main(String[] args) {
        for(int i=0;i<5;i++){
            SplashActivity owner=new SplashActivity();
            owner.noHandler=i==2; owner.destroyed=i==4;
            Intent game=new Intent("fixture",null);
            Welcome.show(owner,game);
            if(i==4){assert owner.gusiWelcome==null; continue;}
            AlertDialog d=AlertDialog.last;
            Welcome.show(owner,game);
            assert d==AlertDialog.last && d.showing && !d.cancelable && !d.outside;
            owner.gusiWelcome.resume();
            assert !owner.finished && owner.gameStarts==0 && owner.urlStarts==0;
            if(i==3){owner.gusiWelcome.dispose();assert !d.showing && owner.gameStarts==0;continue;}
            if(i==0){d.neg.onClick(d,-2);assert owner.finished;}
            else {d.pos.onClick(d,-1);}
            assert !d.showing;
            if(i==1){assert owner.urlStarts==1 && !owner.finished && owner.gameStarts==0;}
            else {assert owner.urlStarts==0 && owner.finished;}
            owner.gusiWelcome.resume(); owner.gusiWelcome.resume();
            d.neg.onClick(d,-2);
            assert owner.gameStarts==1 && owner.finished && owner.current==game;
        }
        System.out.println("OK: skip, return from VIEW, missing handler, dispose, destroyed owner, idempotency");
    }
}"""
}

def main(apk, dex_lib):
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        with zipfile.ZipFile(apk) as z:
            dex = tmp / "helper.dex"
            dex.write_bytes(z.read("classes15.dex"))
        jar = tmp / "helper.jar"
        subprocess.run(["java", "-cp", str(Path(dex_lib).resolve()/"*"), "com.googlecode.dex2jar.tools.Dex2jarCmd",
                        "-o", str(jar), str(dex)], check=True, cwd=tmp)
        paths = []
        for rel,text in SOURCES.items():
            f = tmp / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
            paths.append(str(f))
        compiler = ["javac"] if shutil.which("javac") else ["java","-m","jdk.compiler/com.sun.tools.javac.Main"]
        subprocess.run([*compiler,"-encoding","UTF-8","-cp",str(jar),"-d",str(tmp),*paths],check=True)
        # dex2jar 2.4 omits JVM stack map frames. Compute these in the test class only.
        asm = Path(dex_lib).resolve()/"asm-9.5.jar"
        frames = tmp / "Frames.java"
        frames.write_text("""import org.objectweb.asm.*;
import java.nio.file.*;
import java.util.jar.JarFile;
class Frames {
    public static void main(String[] args) throws Exception {
        String path = "org/gusigame/welcome/Welcome.class";
        try (JarFile jf = new JarFile(args[0])) {
            ClassReader rd = new ClassReader(jf.getInputStream(jf.getJarEntry(path)));
            ClassWriter wr = new ClassWriter(ClassWriter.COMPUTE_FRAMES);
            rd.accept(wr, ClassReader.SKIP_FRAMES);
            Path out = Path.of(args[1],path);
            Files.createDirectories(out.getParent());
            Files.write(out,wr.toByteArray());
        }
    }
}
""", encoding="utf-8")
        subprocess.run([*compiler,"-cp",str(asm),"-d",str(tmp),str(frames)],check=True)
        subprocess.run(["java","-cp",f"{asm}:{tmp}:{jar}","Frames",str(jar),str(tmp)],check=True)
        subprocess.run(["java","-ea","-Xverify:all","-cp",str(tmp),"Test"],check=True)


if __name__ == "__main__":
    main(*sys.argv[1:])

