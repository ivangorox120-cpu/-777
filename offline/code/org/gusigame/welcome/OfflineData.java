package org.gusigame.welcome;

import java.io.*;
import java.util.*;
import java.util.zip.*;
import java.security.*;

/** Installs one signed-in-APK pack. No network, runtime permissions or writable shared folders. */
public final class OfflineData {
    static final String INDEX = "assets/OfflineGame/index.tsv";
    static final String PREFIX = "assets/OfflineGame/content/";
    static final int BUFFER = 256 * 1024;
    public interface Status {
        void progress(long done, long total) throws InterruptedIOException;
    }
    private static void must(boolean ok, String why) throws IOException {
        if (!ok) throw new IOException(why);
    }
    private static MessageDigest sha256() {
        try { return MessageDigest.getInstance("SHA-256"); }
        catch (NoSuchAlgorithmException e) { throw new AssertionError(e); }
    }
    private static String hex(byte[] digest) {
        char[] result = new char[digest.length*2];
        String letters="0123456789abcdef";
        int pos=0;
        for (byte b : digest) {
            result[pos++]=letters.charAt((b&255)>>>4);
            result[pos++]=letters.charAt(b&15);
        }
        return new String(result);
    }
    private static final class Item {
        final String path, hash;
        final long size;
        Item(String s) throws IOException {
            String[] fields=s.split("\t",3);
            must(fields.length==3,"Повреждён список файлов.");
            path=fields[2]; hash=fields[1]; size=Long.parseLong(fields[0]);
            must(size>=0 && size<2147483648L && hash.length()==64 && path.length()>0 &&
                    !path.startsWith("/") && !path.contains("\\") && !path.contains("//") &&
                    !("/"+path+"/").contains("/../") && !("/"+path+"/").contains("/./"),
                    "Неверная запись в списке файлов.");
        }
    }
    static boolean matches(File file, Item item, byte[] buf, Status status, long done, long total) throws IOException {
        if (!file.isFile() || file.length()!=item.size) return false;
        MessageDigest md=sha256();
        try (InputStream is=new FileInputStream(file)) {
            int n;
            while((n=is.read(buf))!=-1) {
                status.progress(done,total);
                md.update(buf,0,n);
            }
        }
        return item.hash.equals(hex(md.digest()));
    }
    private static void mkdir(File dir) throws IOException {
        must(dir.isDirectory() || dir.mkdirs() || dir.isDirectory(), "Не удалось создать папку для данных.");
    }
    private static void replace(File tmp, File dst) throws IOException {
        must(tmp.renameTo(dst), "Не удалось сохранить данные. Проверь свободное место.");
    }

    /** Returns true after an installation or repair, false on an intact warm start. */
    public static synchronized boolean ensure(File apk, File base, Status status) throws IOException {
        must(base!=null, "Память приложения пока недоступна.");
        mkdir(base);
        ArrayList<Item> files=new ArrayList<>();
        Set<String> names=new HashSet<>();
        long total=0;
        String packId;
        byte[] buf=new byte[BUFFER];
        try (ZipFile zip=new ZipFile(apk)) {
            ZipEntry index=zip.getEntry(INDEX);
            must(index!=null && index.getSize()>0 && index.getSize()<=8388608,"В APK нет пакета игры.");
            MessageDigest md=sha256();
            try(BufferedReader r=new BufferedReader(new InputStreamReader(new DigestInputStream(zip.getInputStream(index),md),"UTF-8"))) {
                String line;
                while((line=r.readLine())!=null) {
                    Item it=new Item(line);
                    must(names.add(it.path),"В пакете найден повторяющийся файл.");
                    ZipEntry e=zip.getEntry(PREFIX+it.path);
                    must(e!=null && e.getSize()==it.size && !e.isDirectory(),"Файл игры отсутствует в APK.");
                    files.add(it);
                    total=Math.addExact(total,it.size);
                }
            }
            must(total>0 && !files.isEmpty() && files.get(files.size()-1).path.equals("manifest.json"),"Нет манифеста игры.");
            packId=hex(md.digest());
            File live=new File(base,"Pack");
            File marker=new File(base,".gg-ready-"+packId);
            File stage=live.isDirectory()?live:new File(base,".gg-preparing-"+packId);
            mkdir(stage);
            String prefix=stage.getCanonicalPath()+File.separator;
            long needed=0;
            boolean ready=marker.isFile() && live.isDirectory();
            for(Item it:files) {
                File dest=new File(stage,it.path);
                if (!dest.isFile() || dest.length()!=it.size) {
                    needed+=it.size;
                    ready=false;
                }
            }
            if (ready && matches(new File(live,"manifest.json"),files.get(files.size()-1),buf,status,0,total))
                return false;
            status.progress(0,total);
            if(needed>0 && base.getUsableSpace()<needed+48L*1024*1024)
                throw new IOException("Освободи ещё место в памяти телефона. Для подготовки нужно около "
                        + ((needed+1048575)/1048576+48) + " МБ.");
            long done=0;
            for(Item it:files) {
                File dest=new File(stage,it.path);
                must(dest.getCanonicalPath().startsWith(prefix),"Некорректный путь к файлу игры.");
                status.progress(done,total);
                if(!matches(dest,it,buf,status,done,total)) {
                    mkdir(dest.getParentFile());
                    File temp=File.createTempFile(".gg-", ".part", dest.getParentFile());
                    try {
                        md.reset();
                        long written=0;
                        try(InputStream is=zip.getInputStream(zip.getEntry(PREFIX+it.path));
                            FileOutputStream out=new FileOutputStream(temp)) {
                            int n;
                            while((n=is.read(buf))!=-1) {
                                written+=n;
                                must(written<=it.size,"Повреждены данные игры.");
                                out.write(buf,0,n);
                                md.update(buf,0,n);
                                status.progress(done+written,total);
                            }
                        }
                        must(written==it.size && it.hash.equals(hex(md.digest())),"Ошибка проверки данных игры.");
                        replace(temp,dest);
                    } finally {
                        if(temp.exists()) temp.delete();
                    }
                }
                done+=it.size;
            }
            must(done==total, "Не все файлы подготовлены.");
            if (!stage.equals(live)) replace(stage,live);
            must(marker.isFile() || marker.createNewFile(),"Не удалось завершить подготовку.");
            status.progress(total,total);
            return true;
        }
    }
}
