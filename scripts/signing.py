"""[INPUT] Fixed release signing secrets. [OUTPUT] Runner-local Gradle credentials.
[POS] Android runner only. [PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import base64
import os
from pathlib import Path

keys = ['KEYSTORE','STORE_PASSWORD','KEY_PASSWORD','KEY_ALIAS']
if not all(os.getenv(key) for key in keys):
    raise SystemExit('Android releases require the fixed signing key')

os.umask(0o077)
Path('android/app/keystore.jks').write_bytes(base64.b64decode(''.join(os.environ['KEYSTORE'].split()), validate=True))
with Path('android/local.properties').open('a') as out:
    for prop, key in zip(['storePassword', 'keyPassword', 'keyAlias'], keys[1:]):
        value = os.environ[key]
        if any(char in value for char in '\r\n'):
            raise ValueError('Invalid multiline signing property')
        print(f'\n{prop}=' + value.replace('\\', '\\\\').replace(' ', '\\ '), file=out)
