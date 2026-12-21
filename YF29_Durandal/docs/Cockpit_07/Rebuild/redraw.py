"""Optional. Write new dashboard and surface artwork under Rebuilt, leaving source art intact."""
import base64
import json
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

here = Path(__file__).resolve().parent
out = here / 'Rebuilt'
maps = out / 'Textures'
maps.mkdir(parents=True, exist_ok=True)

with sync_playwright() as p:
    chrome = Path(os.environ.get('ProgramFiles', '')) / 'Google' / 'Chrome' / 'Application' / 'chrome.exe'
    engine = {'executable_path': str(chrome)} if chrome.is_file() else {'channel': 'chrome'}
    browser = p.chromium.launch(headless=True, **engine)
    page = browser.new_page()
    page.goto((here / 'avionics.html').as_uri())
    panels = page.evaluate('imgs')
    for name, data in zip(['MFD', 'ENG', 'EW'], panels, strict=True):
        (out / (name + '.png')).write_bytes(base64.b64decode(data))
    page.add_script_tag(path=str(here / 'atlas.js'))
    props = json.loads((here / 'materials07.json').read_text(encoding='utf-8-sig'))
    atlas = page.evaluate('m=>renderMaps(m)', props)
    for name, data in zip(['BaseColor', 'Emission', 'ORM'], atlas, strict=True):
        (maps / ('T_CP07_' + name + '.png')).write_bytes(base64.b64decode(data))
    page.goto((here / 'surface.html').as_uri())
    rgba = page.evaluate("sheet.toDataURL().split(',')[1]")
    (maps / 'T_CP07_Panel.png').write_bytes(base64.b64decode(rgba))
    browser.close()
