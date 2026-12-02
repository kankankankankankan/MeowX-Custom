"""[INPUT] Signing secrets. [OUTPUT] Ephemeral Gradle credentials or marked test mode.
[POS] Android runner only. [PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import base64
import os
from pathlib import Path

keys = ['KEYSTORE','STORE_PASSWORD','KEY_PASSWORD','KEY_ALIAS']
configured = [bool(os.getenv(k)) for k in keys]
if any(configured) and not all(configured):
    raise SystemExit('Incomplete Android signing configuration')
if os.environ['RELEASE_CHANNEL'] == 'stable' and not all(configured):
    raise SystemExit('Stable Android builds require a fixed signing key')
if all(configured):
    Path('android/app/keystore.jks').write_bytes(base64.b64decode(''.join(os.environ['KEYSTORE'].split()), validate=True))
    with Path('android/local.properties').open('a') as out:
        for prop,key in zip(['storePassword','keyPassword','keyAlias'],keys[1:]):
            value = os.environ[key]
            if any(c in value for c in '\r\n'): raise ValueError('Invalid multiline signing property')
            print(f'\n{prop}='+value.replace('\\','\\\\').replace(' ','\\ '), file=out)
else:
    with open(os.environ['GITHUB_ENV'],'a') as out: print('TEST_KEY=true',file=out)
