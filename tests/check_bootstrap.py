"""Inject an in-process assertion only into the synthetic emulator fixture.

The release code and manifest never grant the adb shell access to user files.
"""
from pathlib import Path
import hashlib

fixture = Path("testdata")
dest = Path("code/org/gusigame/welcome/Welcome.java")
source = dest.read_text()
begin = "OfflineData.ensure(apk,base,"
end = "owner.runOnUiThread(this::play);"
assert source.count(begin) == 1 and source.count(end) == 1
checks = []
for path in sorted(fixture.rglob("*")):
    if path.is_file():
        name = path.relative_to(fixture).as_posix()
        with path.open("rb") as f:
            digest = hashlib.file_digest(f, "sha256").hexdigest()
        checks.append(f'FixtureProbe.check(base,"{name}","{digest}");')
assert len(checks) == 4
checks.append('android.util.Log.i("GGFixture", copied?"FILES_VERIFIED_INSTALL":"FILES_VERIFIED_WARM");')
dest.write_text(source.replace(begin,"boolean copied="+begin).replace(end, "\n".join(checks+[end])))
dest.with_name("FixtureProbe.java").write_text("""
package org.gusigame.welcome;
import java.io.*;
import java.security.*;
final class FixtureProbe {
    static void check(File base,String name,String expected) throws Exception {
        File root=new File(base, "Pack");
        MessageDigest md=MessageDigest.getInstance("SHA-256");
        try (FileInputStream in=new FileInputStream(new File(root,name))) {
            byte[] buf = new byte[65536];
            int n;
            while((n=in.read(buf))!=-1) md.update(buf,0,n);
        }
        byte[] actual = md.digest();
        for(int i=0;i<actual.length;i++) if ((actual[i]&255)!=Integer.parseInt(expected.substring(2*i,2*i+2),16))
            throw new IOException("Synthetic fixture mismatch");
    }
}
""")
