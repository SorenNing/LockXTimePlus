#!/usr/bin/env python3
"""Download declarations, not replacement implementations, from pinned Theos headers."""
import hashlib, json, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
PIN='25ef5c99a31d600cf3a7b88922c1f7a4029c1417'
FILES={'PSListController.h':'79bee5d9721fafb744021e0cddeeb1cfa01544f1a0d9f0d6546090905b8453ea',
       'PSSpecifier.h':'ca43d8e846a6d5c42d290f6618d87ac74ee5cb2b63850b709b79eb17dd93c815',
       'PSTableCell.h':'7e95eb94dc7fb4ff1b12efabf56eeef0a5b3f3b1cb45b779818d063a3eee121c',
       'PSViewController.h':'457d10b986052cbadc33e8418789a68cadff49da9006e0675ff42121fff1ecc8'}
def prepare():
    out=ROOT/'build/include/Preferences'; out.mkdir(parents=True,exist_ok=True)
    receipts=[]
    for name in FILES:
        url=f'https://raw.githubusercontent.com/theos/headers/{PIN}/Preferences/{name}'
        data=urllib.request.urlopen(url,timeout=60).read()
        assert hashlib.sha256(data).hexdigest()==FILES[name],name+' checksum mismatch'
        assert b'@interface' in data and b'<html' not in data.lower(),name
        (out/name).write_bytes(data)
        receipts.append({'file':name,'sha256':hashlib.sha256(data).hexdigest(),'url':url})
    (ROOT/'build/headers-receipt.json').write_text(json.dumps(receipts,indent=2)+'\n')
    print('Pinned Preferences declarations ready:',PIN)
    return out.parent
if __name__=='__main__': prepare()
