"""[INPUT] Validated compiler output. [OUTPUT] Named release asset.
[POS] Platform staging. [PROTOCOL]: Update this header on change, then check AGENTS.md
"""
import json
import os
from pathlib import Path

brand=json.loads(Path('customization/config/branding.json').read_text())
android=os.environ['PLATFORM']=='android'
abi='universal' if os.getenv('APK_ARCH')=='universal' else 'arm64-v8a'
suffix=f'android-{abi}.apk' if android else 'windows-amd64-setup.exe'
asset,=Path('dist').glob('*.apk' if android else '*-setup.exe')
marker='-testkey' if os.getenv('TEST_KEY')=='true' else ''
out=Path('delivery'); out.mkdir()
asset.rename(out/f"{brand['packageName']}-{os.environ['VERSION']}{marker}-{suffix}")
