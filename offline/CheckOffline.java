import java.nio.file.*;
import java.util.concurrent.atomic.*;
import java.io.*;
import java.util.*;
import org.gusigame.welcome.OfflineData;
public class CheckOffline {
  public static void main(String[] args) throws Exception {
    File apk=new File(args[0]); File base=new File(args[1]);
    if(base.exists())throw new AssertionError("Choose a fresh test directory");
    File live=new File(base,"Pack");
    final AtomicLong last=new AtomicLong();
    OfflineData.Status normal=(done,total)->{
       if(done<last.getAndSet(done) || done>total) throw new AssertionError("bad progress");
    };
    boolean stop=false;
    try {
       OfflineData.ensure(apk,base,(done,total)->{if(done>total/9)throw new InterruptedIOException();});
    } catch (InterruptedIOException expected){stop=true;}
    if(!stop || live.exists())throw new AssertionError("interruption not isolated");
    System.out.println("OK interrupted installation not visible");
    if(!OfflineData.ensure(apk,base,normal))throw new AssertionError("did not resume");
    System.out.println("OK installation complete, checked "+last.get()+" bytes");
    long begin=System.nanoTime();
    if(OfflineData.ensure(apk,base,(a,b)->{}))throw new AssertionError("repeated install");
    System.out.println("OK warm start, host filesystem check: "+(System.nanoTime()-begin)/1000000+" ms");
    Path manifest=new File(live,"manifest.json").toPath();
    byte[] orig=Files.readAllBytes(manifest);
    byte[] broken=orig.clone();broken[0]^=1;Files.write(manifest,broken);
    Path sentinel=new File(base,"do-not-modify").toPath();
    Files.write(sentinel,new byte[]{42});
    if(!OfflineData.ensure(apk,base,(a,b)->{}))throw new AssertionError("manifest not repaired");
    if(!Arrays.equals(orig,Files.readAllBytes(manifest))||Files.readAllBytes(sentinel)[0]!=42)throw new AssertionError();
    System.out.println("OK repaired manifest, sentinel unchanged");
  }
}
