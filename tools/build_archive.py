#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Create a deterministic ZIP from the verified explicit release inventory.

The folder inside the archive and every file's date come from RELEASE-MANIFEST.json (version and preparedAt),
so the same source always gives the same bytes and a new version never reuses an old folder name.
"""
import datetime,json,pathlib,re,sys,zipfile
from verify_release import verify,ROOT

VERSION=re.compile(r'^\d+\.\d+\.\d+(?:-[0-9A-Za-z.-]+)?$')

def release_info(root=ROOT):
    manifest=json.loads((root/'RELEASE-MANIFEST.json').read_text())
    version=manifest.get('version','')
    if not VERSION.match(version):raise ValueError(f'RELEASE-MANIFEST.json version {version!r} is not a semantic version')
    prepared=datetime.date.fromisoformat(manifest.get('preparedAt',''))
    return manifest,f'sparks-learning-graph-{version}',(prepared.year,prepared.month,prepared.day,0,0,0)

def build(output,root=ROOT):
    output=pathlib.Path(output).resolve()
    if output==root or root in output.parents:raise ValueError('Archive must be outside the source package')
    verify(root)
    manifest,prefix,stamp=release_info(root)
    names=[r['path'] for r in manifest['files']]+['RELEASE-MANIFEST.json']
    with zipfile.ZipFile(output,'w',compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name in sorted(names):
            info=zipfile.ZipInfo(prefix+'/'+name,date_time=stamp)
            info.compress_type=zipfile.ZIP_DEFLATED
            info.external_attr=0o100644<<16
            archive.writestr(info,(root/name).read_bytes(),compresslevel=9)
    print(output)
    return prefix
if __name__=='__main__':
    if len(sys.argv)!=2:raise SystemExit('Usage: python3 tools/build_archive.py OUTPUT.zip')
    build(sys.argv[1])
