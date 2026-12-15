"""From the repository root, pass the compiled board HTML as the first argument."""
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import zipfile

name = 'ChessKingTattoo-6.1.0-OBS-V604-Studio-QuickStart'
previous = Path('downloads/ChessKingTattoo-6.1.0-OBS-V604-Studio-Vertical.zip')
output = previous.with_name(name+'.zip')
studio = Path('obs/studio')
html = Path(sys.argv[1])
assert b'/state?wait=1' in html.read_bytes()
with zipfile.ZipFile(previous) as old, zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as new:
    for member in old.namelist():
        file = member.split('/',1)[1]
        if file.startswith('Files/Live King/') or file in ('Files/Board-License.txt','OBS Chess Board.html'):
            new.writestr(f'{name}/{file}', old.read(member))
    for file in ('START-HERE.txt','Start_Studio.py','prepare_studio.py','board_server.py',
                 'Shorts Placeholder.png','board-capture.patch'):
        folder = '' if file in ('START-HERE.txt','Start_Studio.py') else 'Files/'
        new.write(studio/file,f'{name}/{folder}{file}')
    new.write(html, f'{name}/Files/Board.html')
    new.write(studio/'Chess_Studio.lua',f'{name}/Files/OBS/Lua/Chess_Studio.lua')
    templates = Path('obs/v604')
    for file in [*templates.glob('*.json'), *templates.glob('Lua/*.lua')]:
        new.write(file, f'{name}/Files/OBS/{file.relative_to(templates)}')

with tempfile.TemporaryDirectory(prefix='Studio Extract ') as directory, zipfile.ZipFile(output) as z:
    assert z.testzip() is None
    z.extractall(directory)
    root = Path(directory)/name
    for mode in ([], ['--native'], ['--normal']):
        subprocess.run([sys.executable,str(root/'Start_Studio.py'),'--setup-only',*mode],check=True)
    paths = list(root.glob('Import*.json'))
    assert len(paths) == 3
    for path in paths:
        c=json.loads(path.read_text(encoding='utf-8'))
        sources = c['sources'] + c['groups']
        lookup={s['uuid']:s for s in sources}
        assert len(lookup)==len(sources)
        for source in sources:
            for item in source['settings'].get('items', []):
                assert lookup[item['source_uuid']]['name']==item['name']
        assert c['current_scene']==c['current_program_scene'] and c['current_scene'].startswith('03E |')
        vertical=next(s for s in sources if s['name'].startswith('09 | Shorts - OBS Chess Board'))
        assert vertical['canvas_uuid']==c['canvases'][0]['info']['uuid']
        assert [s for s in sources if s['settings'].get('canvas_active')] == [vertical]
        item=next(i for i in vertical['settings']['items'] if i['name']=='LIVE | OBS CHESS BOARD')
        assert item['bounds']=={'x':932.5,'y':932.5}
        assert lookup[item['source_uuid']]['settings']['url']=='http://127.0.0.1:18767/#capture=studio'
        group=next(g for g in c['groups'] if g['name'].startswith('OBS CHESS BOARD |'))
        assert any(i['source_uuid']==item['source_uuid'] and i['locked'] for i in group['settings']['items'])
        assert all(Path(s['settings']['file']).is_file() for s in sources if s['id']=='image_source')
        scripts = c['modules']['scripts-tool']
        assert len(scripts)==4 and all(Path(s['path']).is_file() for s in scripts)
        mode = 'normal' if 'Normal' in path.name else 'native' if 'Native' in path.name else 'browser'
        assert scripts[-1]['settings']=={'mode':mode,'auto':False}
        camera=next(s for s in sources if s['name'].startswith('LIVE | FACECAM'))
        assert camera['id']==dict(normal='dshow_input',native='chess_potter_native_camera',browser='browser_source')[mode]
        if mode=='browser':
            assert camera['settings']['fps']==60 and camera['settings']['fps_custom']
print('Verified',output)
