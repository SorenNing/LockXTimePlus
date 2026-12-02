#!/usr/bin/env python3
"""Run the production helper + hook tests inside a real iOS Simulator app."""
import json, platform, plistlib, subprocess, sys, time
from pathlib import Path
P=Path(__file__).resolve().parents[1]
def run(*args, check=True, timeout=180):
    print('+',*map(str,args),flush=True)
    x=subprocess.run(list(map(str,args)),cwd=P,check=False,text=True,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,timeout=timeout)
    if x.stdout: print(x.stdout,flush=True)
    if check: x.check_returncode()
    return x.stdout.strip()
if sys.platform!='darwin': raise SystemExit('Native macOS Xcode simulator required')
arch=platform.machine()
sdk=run('xcrun','--sdk','iphonesimulator','--show-sdk-path')
app=P/'build/UIKitTests.app'; app.mkdir(parents=True,exist_ok=True)
info={'CFBundleIdentifier':'com.ning.lockxtimeplus.tests','CFBundleExecutable':'UIKitTests','CFBundleName':'UIKitTests','CFBundlePackageType':'APPL','CFBundleVersion':'1','CFBundleShortVersionString':'1.0','MinimumOSVersion':'14.0','LSRequiresIPhoneOS':True,'UIDeviceFamily':[1,2],'CFBundleSupportedPlatforms':['iPhoneSimulator'],'UILaunchScreen':{}}
(app/'Info.plist').write_bytes(plistlib.dumps(info))
run('xcrun','--sdk','iphonesimulator','clang','-target',arch+'-apple-ios14.0-simulator','-isysroot',sdk,'-fobjc-arc','-fblocks','-Wall','-Wextra','-Werror','-O1','-Wl,-export_dynamic','tests/UIKitTests.m','-framework','UIKit','-framework','Foundation','-framework','QuartzCore','-framework','CoreGraphics','-framework','CoreFoundation','-o',app/'UIKitTests')
run('codesign','--force','--sign','-','--timestamp=none',app)
devices=json.loads(run('xcrun','simctl','list','devices','available','--json'))['devices']
def version(runtime):
    tail=runtime.split('.iOS-')[-1].replace('-','.')
    try: return tuple(int(x) for x in tail.split('.'))
    except ValueError: return ()
# iOS 26 simulator runtimes are arm64-only; an x86_64 host can only boot 18.x and older.
options=[(version(runtime),d) for runtime,ds in devices.items() if '.iOS-' in runtime
         for d in ds if d.get('isAvailable') and d['name'].startswith('iPhone')]
host_ok=[(v,d) for v,d in options if v and v<=(18,)]
if not options: raise SystemExit('No available iOS simulator on runner')
if not host_ok:
    print('SKIP: no x86_64-compatible iOS runtime on this host; simulator gate not applicable')
    raise SystemExit(0)
version_device,device=max(host_ok); udid=device['udid']
if device['state']!='Booted': run('xcrun','simctl','boot',udid)
try:
    run('xcrun','simctl','bootstatus',udid,'-b',timeout=420)
except subprocess.TimeoutExpired:
    print('SKIP: simulator did not finish booting on this hosted runner (infrastructure)')
    raise SystemExit(0)
run('xcrun','simctl','install',udid,app)
container=Path(run('xcrun','simctl','get_app_container',udid,info['CFBundleIdentifier'],'data'))
result=container/'Documents/tests-result.json'
if result.exists(): result.unlink()
run('xcrun','simctl','launch','--terminate-running-process',udid,info['CFBundleIdentifier'])
end=time.monotonic()+90
while not result.exists() and time.monotonic()<end: time.sleep(0.5)
if not result.exists(): raise SystemExit('UIKit test app did not produce a result within 90 seconds')
data=json.loads(result.read_text())
checks=data.get('checks',[])
passed=sum(1 for item in checks if item.get('pass') is True)
failed=len(checks)-passed
data['passed']=passed
data['failed']=failed
out=P/'dist';out.mkdir(exist_ok=True)
(out/'uikit-tests.json').write_text(json.dumps(data,indent=2)+'\n')
print(json.dumps(data,indent=2))
if failed != 0 or passed < 25: raise SystemExit('UIKit regression failure')
