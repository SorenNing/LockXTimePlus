#!/usr/bin/env python3
"""Xcode-produced arm64 / arm64e binaries; no header patching or fake architectures."""
import gzip, hashlib, io, json, os, plistlib, re, struct, subprocess, sys, tarfile
from pathlib import Path
from prepare_headers import prepare
ROOT=Path(__file__).resolve().parents[1]
NAME='LockXTimePlus'
DYNAMIC='Library/MobileSubstrate/DynamicLibraries'
BUNDLE='Library/PreferenceBundles/LockXTimePlusPrefs.bundle'

def run(*args,capture=False):
    print('+',*map(str,args),flush=True)
    r=subprocess.run(list(map(str,args)),cwd=ROOT,check=True,text=True,stdout=subprocess.PIPE if capture else None,timeout=240)
    return r.stdout.strip() if capture else None

def tar_gz(files):
    buf=io.BytesIO(); dirs=set()
    for name in files:
        parts=name.split('/'); assert all(x not in ('','.','..') for x in parts),name
        for n in range(1,len(parts)): dirs.add('/'.join(parts[:n]))
    with tarfile.open(fileobj=buf,mode='w',format=tarfile.USTAR_FORMAT) as tar:
        for name in sorted(dirs):
            item=tarfile.TarInfo('./'+name+'/');item.type=tarfile.DIRTYPE;item.mode=0o755;tar.addfile(item)
        for name,(data,mode) in sorted(files.items()):
            item=tarfile.TarInfo('./'+name);item.size=len(data);item.mode=mode
            item.uid=item.gid=0;item.uname=item.gname='root';tar.addfile(item,io.BytesIO(data))
    return gzip.compress(buf.getvalue(),mtime=0)

def deb_archive(parts):
    data=bytearray(b'!<arch>\n')
    for name,body in parts:
        head=f'{name+"/":<16}{0:<12}{0:<6}{0:<6}{0o100644:<8o}{len(body):<10}`\n'.encode()
        assert len(head)==60;data.extend(head);data.extend(body)
        if len(body)%2: data.extend(b'\n')
    return bytes(data)

def verify_macho(path,arch,kind,expected_id=None):
    data=path.read_bytes();magic,cpu,sub,ft,n,cmdsize,flags,res=struct.unpack_from('<8I',data)
    assert (magic,cpu,ft)==(0xfeedfacf,0x100000c,kind),(path,hex(magic),hex(cpu),ft)
    assert sub==(0x80000002 if arch=='arm64e' else 0),(path,hex(sub))
    cursor=32;signature=False;image_id=None;deps=[]
    for _ in range(n):
        command,size=struct.unpack_from('<2I',data,cursor);assert size>=8 and cursor+size<=32+cmdsize
        if command in (0xc,0xd,0x80000018,0x8000001f):
            off=struct.unpack_from('<I',data,cursor+8)[0]
            value=data[cursor+off:cursor+size].split(b'\0',1)[0].decode()
            if command==0xd: image_id=value
            else: deps.append(value)
        if command==0x1d:
            off,length=struct.unpack_from('<2I',data,cursor+8);signature=length>0 and off+length<=len(data)
        cursor+=size
    assert signature,path
    if expected_id is not None: assert image_id==expected_id,(image_id,expected_id)
    # No build-machine or absolute jailbreak paths: RootHide can relocate every file.
    assert all(dep.startswith(('/System/Library/','/usr/lib/')) for dep in deps),deps
    run('codesign','--verify','--strict',path)
    return {'subtype':hex(sub),'filetype':ft,'install_name':image_id,'dependencies':deps,'strict_signature':True}

def build(arch,sdk,includes,version,commit):
    out=ROOT/'build'/arch;out.mkdir(parents=True,exist_ok=True)
    common=['xcrun','--sdk','iphoneos','clang','-target',arch+'-apple-ios14.0','-isysroot',sdk,
            '-fobjc-arc','-fblocks','-O2','-Wall','-Wextra','-Werror','-I'+str(includes)]
    objects=[]
    for source,name in [('Tweak.m','Tweak.o'),('prefs/LXTRootListController.m','Prefs.o')]:
        obj=out/name;run(*common,'-c',ROOT/source,'-o',obj);objects.append(obj)
    # Only class-symbol link declarations; iOS supplies the actual Preferences implementation.
    frameworks=out/'frameworks';stub=frameworks/'Preferences.framework';stub.mkdir(parents=True,exist_ok=True)
    (stub/'Preferences.tbd').write_text('--- !tapi-tbd\ntbd-version: 4\ntargets: [ '+arch+'-ios ]\ninstall-name: /System/Library/PrivateFrameworks/Preferences.framework/Preferences\nexports:\n  - targets: [ '+arch+'-ios ]\n    objc-classes: [ PSListController ]\n...\n')
    image_id='@rpath/'+NAME+'.dylib' if arch=='arm64e' else '/var/jb/'+DYNAMIC+'/'+NAME+'.dylib'
    dylib=out/(NAME+'.dylib')
    run(*common,'-dynamiclib',objects[0],'-Wl,-install_name,'+image_id,'-framework','UIKit','-framework','CoreGraphics','-framework','QuartzCore','-framework','Foundation','-framework','CoreFoundation','-o',dylib)
    bundle=out/'LockXTimePlusPrefs.bundle';bundle.mkdir(exist_ok=True)
    for source in (ROOT/'prefs/Resources').iterdir():
        if source.is_file(): (bundle/source.name).write_bytes(source.read_bytes())
    executable=bundle/'LockXTimePlusPrefs'
    prefs_id='@rpath/LockXTimePlusPrefs' if arch=='arm64e' else '/var/jb/'+BUNDLE+'/LockXTimePlusPrefs'
    run(*common,'-dynamiclib',objects[1],'-Wl,-install_name,'+prefs_id,'-F'+str(frameworks),'-framework','Preferences','-framework','UIKit','-framework','CoreGraphics','-framework','Foundation','-framework','CoreFoundation','-o',executable)
    run('codesign','--force','--sign','-','--timestamp=none',dylib)
    run('codesign','--force','--sign','-','--timestamp=none',bundle)
    binary_receipts={NAME:verify_macho(dylib,arch,6,image_id),'Preferences':verify_macho(executable,arch,6,prefs_id)}
    run('codesign','--verify','--strict',bundle)
    prefix='' if arch=='arm64e' else 'var/jb/'
    files={prefix+DYNAMIC+'/'+NAME+'.dylib':(dylib.read_bytes(),0o755),
           prefix+DYNAMIC+'/'+NAME+'.plist':((ROOT/(NAME+'.plist')).read_bytes(),0o644)}
    for source in bundle.rglob('*'):
        if source.is_file(): files[prefix+BUNDLE+'/'+str(source.relative_to(bundle))]=(source.read_bytes(),0o755 if source==executable else 0o644)
    for source in (ROOT/'layout').rglob('*'):
        if source.is_file(): files[prefix+str(source.relative_to(ROOT/'layout'))]=(source.read_bytes(),0o644)
    files[prefix+'usr/share/doc/com.ning.lockxtimeplus/copyright']=((ROOT/'LICENSE').read_bytes(),0o644)
    control=(ROOT/'control').read_text()
    control=re.sub(r'^Architecture:.*$', 'Architecture: iphoneos-'+arch,control,flags=re.M)
    icon='https://raw.githubusercontent.com/ning682/LockXTimePlus/main/assets/package-icon-512.png' if arch=='arm64e' else 'file:///usr/share/icons/com.ning.lockxtimeplus.png'
    control=re.sub(r'^Icon:.*$','Icon: '+icon,control,flags=re.M)
    package=ROOT/'dist'/f'com.ning.lockxtimeplus_{version}_iphoneos-{arch}.deb';package.parent.mkdir(exist_ok=True)
    data_tar=tar_gz(files)
    package.write_bytes(deb_archive([('debian-binary',b'2.0\n'),('control.tar.gz',tar_gz({'control':(control.encode(),0o644)})),('data.tar.gz',data_tar)]))
    # Reopen payload independently, byte-check every entry, then verify extracted signatures.
    extracted=out/'extracted';extracted.mkdir(exist_ok=True)
    with tarfile.open(fileobj=io.BytesIO(data_tar),mode='r:gz') as archive:
        members=[m for m in archive.getmembers() if m.isfile()]
        assert len(members)==len(files)
        for member in members:
            name=member.name.removeprefix('./');body=archive.extractfile(member).read();assert body==files[name][0]
            dest=extracted/name;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(body);dest.chmod(member.mode)
    verify_macho(extracted/(prefix+DYNAMIC+'/'+NAME+'.dylib'),arch,6,image_id)
    verify_macho(extracted/(prefix+BUNDLE+'/LockXTimePlusPrefs'),arch,6,prefs_id)
    run('codesign','--verify','--strict',extracted/(prefix+BUNDLE))
    receipt={'package':package.name,'architecture':'iphoneos-'+arch,'version':version,'source_commit':commit,
             'size':package.stat().st_size,'sha256':hashlib.sha256(package.read_bytes()).hexdigest(),
             'binaries':binary_receipts,'payload_files':sorted(files),'post_extract_strict_signatures':True}
    (ROOT/'dist'/f'verification-{arch}.json').write_text(json.dumps(receipt,indent=2)+'\n')
    return receipt

def main():
    assert sys.platform=='darwin','Build on a macOS runner with genuine Xcode ld64, not Linux.'
    run(sys.executable,'tests/check_source.py')
    includes=prepare();sdk=run('xcrun','--sdk','iphoneos','--show-sdk-path',capture=True)
    control=(ROOT/'control').read_text();version=re.search(r'^Version:\s*(\S+)',control,re.M).group(1)
    commit=run('git','rev-parse','HEAD',capture=True)
    receipts=[build(arch,sdk,includes,version,commit) for arch in ('arm64','arm64e')]
    (ROOT/'dist/build-manifest.json').write_text(json.dumps({'source_commit':commit,'packages':receipts},indent=2)+'\n')
    (ROOT/'dist/headers-receipt.json').write_bytes((ROOT/'build/headers-receipt.json').read_bytes())
    (ROOT/'dist/SHA256SUMS').write_text(''.join(r['sha256']+'  '+r['package']+'\n' for r in receipts))
    print('Dual architecture compile, real Mach-O subtypes, packaging and strict signatures PASS')
if __name__=='__main__':main()
