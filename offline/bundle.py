"""Private, local build. Repack a known signed launcher with a verified offline pack."""
import os,sys,zipfile,struct,hashlib,copy,shutil,re,json
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED,ZIP_STORED
OLD="com.refluxplayer.app"
NEW="com.gusigame.offline"
APK_SHA="3072a43b04d664804bda5ca20fdc17bf3205681f4a7171a8757aa625c580f4fd"
def sha(p):
    with open(p,"rb") as f:return hashlib.file_digest(f,'sha256').hexdigest()
def le(s):return s.encode("utf-16le")
def manifest(raw):
    assert len(NEW)==len(OLD) and raw.count(le(OLD))==7
    for suf in ('','.DYNAMIC_RECEIVER_NOT_EXPORTED_PERMISSION','.androidx-startup','.playgamesinitprovider'):
        token=le(OLD+suf+'\0')
        assert raw.count(token)==1
        raw=raw.replace(token,le(NEW+suf+'\0'))
    # Retain all fully-qualified application class names and disable the upstream debug flag.
    data=bytearray(raw)
    offset=8
    changed=0
    while offset<len(raw):
        kind,head,size=struct.unpack_from('<HHI',raw,offset)
        assert size>0 and offset+size<=len(data)
        if kind==0x0180:
            res=struct.unpack_from('<%dI'%((size-head)//4),raw,offset+head)
            debug=res.index(0x0101000f)
        if kind==0x0102:
            attr,step,n=struct.unpack_from('<HHH',raw,offset+head+8)
            for i in range(n):
                base=offset+head+attr+step*i
                if struct.unpack_from('<I',raw,base+4)[0]==debug:
                    assert data[base+15]==0x12
                    struct.pack_into('<I',data,base+16,0)
                    changed+=1
        offset+=size
    assert changed==3 and offset==len(raw)
    return bytes(data)
def resources(raw):
    # Rename the application string, not resource IDs or any native class names.
    assert raw.count(le(OLD))==1
    data=bytearray(raw.replace(le(OLD),le(NEW)))
    base=12
    kind,head,size,count,styles,flags,start,style_start=struct.unpack_from('<HHIIIIII',data,base)
    assert (kind,head,styles,flags,style_start)==(1,28,0,256,0)
    old=b"Reflux Player"
    label=b"Drunken Goddess Reflux"
    pos=bytes(data).index(bytes([len(old)]*2)+old+b'\0')
    offsets=struct.unpack_from(f'<{count}I',data,base+head)
    assert offsets.count(pos-base-start)==1
    delta=len(label)-len(old)
    padding=(-delta)%4
    for idx,rel in enumerate(offsets):
        if base+start+rel>pos:struct.pack_into('<I',data,base+head+idx*4,rel+delta)
    data[base+size:base+size]=bytes(padding)
    data[pos:pos+len(old)+3]=bytes([len(label)]*2)+label+b'\0'
    struct.pack_into('<I',data,base+4,size+delta+padding)
    struct.pack_into('<I',data,4,len(data))
    return bytes(data)
def index(root):
    paths=sorted((f for f in root.rglob('*') if f.is_file()),key=lambda x:(x.name=='manifest.json',str(x)))
    assert paths and paths[-1]==root/'manifest.json'
    lines=[]
    for f in paths:
        name=f.relative_to(root).as_posix()
        assert name and not f.is_symlink() and all(c not in name for c in ('\r','\n','\t','\\')) and f.resolve().is_relative_to(root.resolve())
        lines.append(f'{f.stat().st_size}\t{sha(f)}\t{name}\n')
    return paths,''.join(lines).encode()
def bundle(apk,root,out):
    assert sha(apk)==APK_SHA
    files,tsv=index(root)
    dex=Path("build/dex/classes.dex").read_bytes()
    print('Data files:',len(files),'index:',hashlib.sha256(tsv).hexdigest(),flush=True)
    with ZipFile(apk) as src, ZipFile(out,"x",allowZip64=False,compression=ZIP_DEFLATED,compresslevel=5) as z:
        mods={'AndroidManifest.xml':manifest(src.read('AndroidManifest.xml')),
              'resources.arsc':resources(src.read('resources.arsc')),
              'classes15.dex':dex}
        for e in src.infolist():
            if re.fullmatch(r'META-INF/(?:[^/]+\.(?:MF|SF|RSA|DSA|EC)|SIG-[^/]+)',e.filename,re.I):continue
            new=copy.copy(e);new.extra=b''
            if e.filename in mods:z.writestr(new,mods[e.filename])
            else:
                with src.open(e) as rd,z.open(new,'w') as wr:shutil.copyfileobj(rd,wr,1<<20)
        z.writestr('assets/OfflineGame/index.tsv',tsv)
        for i,p in enumerate(files):
            ext=p.suffix.lower()
            level=1 if ext in ('.mp4','.binka') else 5
            z.write(p,'assets/OfflineGame/content/'+p.relative_to(root).as_posix(),compress_type=ZIP_DEFLATED,compresslevel=level)
            if (i+1)%500==0:print('Packaged',i+1,'files',flush=True)
    print('APK bytes before signing:',out.stat().st_size,flush=True)
if __name__=='__main__':
    bundle(*map(Path,sys.argv[1:]))
