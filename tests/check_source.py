#!/usr/bin/env python3
"""Structural checks supplement (not replace) native UIKit runtime tests."""
from pathlib import Path
import ast, plistlib, re, struct
P=Path(__file__).resolve().parents[1]
checks=[]
def check(ok,label):
    if not ok: raise AssertionError(label)
    checks.append(label)
root=plistlib.loads((P/'prefs/Resources/Root.plist').read_bytes())
controller=(P/'prefs/LXTRootListController.m').read_text()
source=(P/'Tweak.m').read_text()
control=dict(line.split(': ',1) for line in (P/'control').read_text().splitlines() if ': ' in line)
check(control['Author']=='Ning&xien999','Author includes upstream')
check(control['Package']=='com.ning.lockxtimeplus','Independent package ID')
check(control['Homepage']=='https://github.com/ning682/LockXTimePlus','Independent repository')
check('com.xien999.lockxtime' in control['Conflicts'],'No double original hook')
check('preferenceloader' in control['Depends'],'Settings loader dependency')
check('Xien999' in (P/'LICENSE').read_text() and 'MIT License' in (P/'LICENSE').read_text(),'MIT notice preserved')
for item in root['items']:
    action=item.get('action')
    if action: check(bool(re.search(r'-\s*\(void\)'+re.escape(action)+r'\b',controller)),f'Action {action} implemented')
    if 'key' in item:
        check(item['key'] in ['Enabled','StretchX','StretchY'],'Known preference key')
        check(item['defaults']==control['Package'],'Matching preferences domain')
info=plistlib.loads((P/'prefs/Resources/Info.plist').read_bytes())
check(info['CFBundleExecutable']=='LockXTimePlusPrefs','Preference bundle executable')
check(info['NSPrincipalClass']=='LXTRootListController','Principal class')
prefs_make=(P/'prefs/Makefile').read_text()
check('LockXTimePlusPrefs_RESOURCE_FILES = Resources/Root.plist' in prefs_make,'Preference Root.plist included in bundle')
for resource in ['Resources/Icon.png','Resources/Icon@2x.png','Resources/Icon@3x.png']:
    check(resource in prefs_make,'Preference icon included: '+resource)
entry=plistlib.loads((P/'layout/Library/PreferenceLoader/Preferences/LockXTimePlusPrefs.plist').read_bytes())['entry']
check(entry['bundle']==info['CFBundleExecutable'],'PreferenceLoader bundle matches')
check(entry['detail']==info['NSPrincipalClass'],'PreferenceLoader controller matches')
for rel,size in [('prefs/Resources/Icon.png',29),('prefs/Resources/Icon@2x.png',58),('prefs/Resources/Icon@3x.png',87),('assets/package-icon-128.png',128),('assets/package-icon-256.png',256),('layout/usr/share/icons/com.ning.lockxtimeplus.png',512)]:
    b=(P/rel).read_bytes(); check(b[:8]==b'\x89PNG\r\n\x1a\n' and struct.unpack('>II',b[16:24])==(size,size),'Icon '+rel)
check('CSProminentTimeView' in source,'Scoped time view only')
check('setFrame:' not in source,'No geometry-setter hook')
check('LXTHooksInstalled = YES' in source,'Install-once guard')
check('@finally' in source and 'state.applying = NO' in source,'Exception-safe per-view guard')
check('weakObjectsHashTable' in source,'No strong view retention')
check('LXTRestore(view, state);' in source,'Reversible ownership-aware transforms')
check('dispatch_get_main_queue()' in source,'Main queue refresh')
for forbidden in ['SBSRelaunchAction','FBSSystemService','killall','posix_spawn','system(','doRespring','m34 =']:
    check(forbidden not in source+controller,'No unsafe/fake path '+forbidden)
check(not (P/'Tweak.xm').exists(),'No obsolete source built by mistake')
workflow=(P/'.github/workflows/build.yml').read_text()
check('workflow_dispatch:' in workflow and '\n  push:' not in workflow,'Manual-only trigger')
check('runs-on: macos-15-intel' in workflow,'x64 macOS runner avoids arm64 capacity queue')
check(workflow.index('tools/build_native.py') < workflow.index('tests/run_uikit.py'),
    'Packages are built before the optional simulator gate')
check('continue-on-error: true' in workflow.split('tests/run_uikit.py')[0],
    'Simulator gate cannot hide a verified package')
runner_text=(P/'tests/run_uikit.py').read_text()
check('v<=(18,)' in runner_text and 'arm64-only' in runner_text,
    'Simulator gate skips arm64-only runtimes on x86_64 hosts')
check('TimeoutExpired' in runner_text,'Simulator boot timeout is treated as infrastructure')
check('sys.platform' in (P/'tools/build_native.py').read_text(),'Package script requires genuine macOS toolchain')
check('lxtSpecifiers' not in controller,'Settings controller keeps the inherited specifier cache')
controller_code='\n'.join(l for l in controller.splitlines() if not l.strip().startswith('//')).replace('@"_specifiers"','""')
check(not re.search(r'(?<![@\w])_specifiers\b', controller_code),
    'No direct private ivar reference (it has no exported link symbol)')
check('[self valueForKey:@"_specifiers"]' in controller and '[super reloadSpecifiers]' in controller,
    'Inherited specifier cache is reached through KVC')
runner=ast.parse((P/'tests/run_uikit.py').read_text())
compile_args=[]
for node in ast.walk(runner):
    if isinstance(node,ast.Call) and isinstance(node.func,ast.Name) and node.func.id=='run':
        args=[arg.value if isinstance(arg,ast.Constant) else None for arg in node.args]
        if 'clang' in args and 'tests/UIKitTests.m' in args: compile_args.append(args)
check(len(compile_args)==1,'One explicit UIKit test compilation command')
args=compile_args[0]
frameworks={args[i+1] for i in range(len(args)-1) if args[i]=='-framework'}
check({'UIKit','Foundation','QuartzCore','CoreGraphics','CoreFoundation'} <= frameworks,
    'UIKit test links all directly used frameworks')
check('-Werror' in args,'UIKit tests retain strict warning checks')
check('UIScreen.mainScreen' not in (P/'tests/UIKitTests.m').read_text(),
    'UIKit test does not use deprecated global screen accessor')
for file in P.rglob('*.plist'):
    if '.git' not in file.parts: plistlib.loads(file.read_bytes())
print(f'{len(checks)} source/resource checks PASS')
