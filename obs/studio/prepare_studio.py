"""Prepare portable V604 OBS collections with a dedicated board scene."""
import copy
import gzip
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

SCENE = '03E | OBS CHESS BOARD — CAPTURE VIEW'
CAPTURE = 'LIVE | OBS CHESS BOARD'
VERTICAL = '09 | Shorts - OBS Chess Board + Facecam'
BOARD_URL = 'http://127.0.0.1:18767/#capture=studio'


def clone(source, name):
    result = copy.deepcopy(source)
    result.update(name=name, uuid=str(uuid5(NAMESPACE_URL, 'ChessKingTattoo/V604/'+name)), hotkeys={})
    return result


def add_board(collection):
    sources, groups = collection['sources'], collection['groups']
    base = next(s for s in sources if s['name'].startswith('03C | LICHESS — PLAY'))
    board = next(g for g in groups if '03C BOARD —' in g['name'])
    capture = next(s for s in sources if s['name'].startswith('LIVE | LICHESS —'))
    new_scene = clone(base, SCENE)
    new_board = clone(board, 'OBS CHESS BOARD | MOVE / RESIZE TOGETHER')
    new_capture = clone(capture, CAPTURE)
    new_capture.update(id='browser_source', versioned_id='browser_source', mixers=0,
                       settings=dict(url=BOARD_URL, is_local_file=False, width=960,
                                     height=960, shutdown=False))
    vertical_base = next(s for s in sources if s['name'] == '05 | Shorts - Facecam + Board (No Title)')
    vertical = clone(vertical_base, VERTICAL)
    canvas_id = vertical['canvas_uuid']
    vertical['settings']['order'] = max(
        s.get('settings', {}).get('order', 0) for s in sources if s.get('canvas_uuid') == canvas_id
    ) + 1
    for source in sources:
        if source.get('canvas_uuid') == canvas_id and source['id'] == 'scene':
            source['settings']['canvas_active'] = False
    vertical['settings']['canvas_active'] = True
    vertical_items = vertical['settings']['items']
    vertical_items[:] = [i for i in vertical_items if 'Board square highlights' not in i['name']]
    board_item = next(i for i in vertical_items if i['name'].startswith('V5.60 | UNIVERSAL BOARD CAPTURE'))
    board_item.update(name=CAPTURE, source_uuid=new_capture['uuid'],
                      crop_left=0, crop_top=0, crop_right=0, crop_bottom=0)
    for parent in (new_scene, new_board):
        items = parent['settings']['items']
        # The editor draws its own coordinates. Drop both hidden Lichess overlays.
        items[:] = [i for i in items if '03C | UNIFORM MARGIN + COORDINATES' not in i['name']]
        for item in items:
            if item['source_uuid'] == board['uuid']:
                item.update(name=new_board['name'], source_uuid=new_board['uuid'])
            if item['source_uuid'] == capture['uuid']:
                # Fit the complete capture window into the original square footprint.
                size = 850 * (1.086 if item.get('group_item_backup') else 1)
                item.update(name=CAPTURE, source_uuid=new_capture['uuid'], locked=True,
                            crop_left=0, crop_top=0, crop_right=0, crop_bottom=0,
                            bounds_type=2, bounds_align=0, bounds_crop=False,
                            bounds={'x': size, 'y': size},
                            bounds_rel={'x': size/540, 'y': size/540},
                            scale={'x': 1., 'y': 1.}, scale_rel={'x': 1., 'y': 1.})

    sources.extend((new_scene, vertical, new_capture))
    groups.append(new_board)
    order = collection['scene_order']
    index = next(i for i,s in enumerate(order) if s['name'].startswith('03D |'))
    order.insert(index+1, {'name': SCENE})



def add_site_scenes(collection):
    sources = collection['sources']
    base = next(s for s in sources if s['name'] == VERTICAL)
    # Reuse the same capture UUID as the horizontal layout. OBS keeps the
    # window selection in the source and the crop on each scene item.
    for index, (name, prefix, margin) in enumerate((
        ('10 | Shorts - Lichess + Eval Bar + Facecam', 'LIVE | LICHESS —', 32),
        ('11 | Shorts - Chess.com Play + Facecam', 'LIVE | CHESS.COM —', 0),
    ), 1):
        site = next(s for s in sources if s['name'].startswith(prefix))
        horizontal = next(s for s in sources if s['name'].startswith('03C |' if margin else '03A |'))
        original = next(i for i in horizontal['settings']['items'] if i['source_uuid']==site['uuid'])
        scene = clone(base, name)
        config = scene['settings']
        config.update(canvas_active=False, order=base['settings']['order']+index)
        # Window capture already provides application audio. Avoid double playback.
        config['items'] = [i for i in config['items'] if not i['name'].startswith('AUDIO | SHORTS')]
        item = next(i for i in config['items'] if i['name']==CAPTURE)
        item.update(name=site['name'], source_uuid=site['uuid'], scale_filter='lanczos')
        for side in ('left','right','top','bottom'):
            item['crop_'+side] = original['crop_'+side]
        item['crop_left'] -= margin
        sources.append(scene)


def prepare(folder, mode='browser'):
    files = folder/'Files'
    templates = files/'OBS'
    with gzip.open(templates/'layout.gz', 'rt', encoding='utf-8') as stream:
        data = json.load(stream)
    scripts = data['modules']['scripts-tool']
    scripts.append(dict(path='Chess_Studio.lua', settings=dict(mode=mode, auto=False)))
    for entry in scripts:
        path = templates/'Lua'/Path(entry['path']).name
        if not path.is_file():
            raise FileNotFoundError(path)
        entry['path'] = path.as_posix()
    placeholder = files/'Shorts Placeholder.png'
    if not placeholder.is_file():
        raise FileNotFoundError(placeholder)
    for source in data['sources']:
        if source['id']=='image_source' and source['settings'].get('file')=='Play the Board, Not the Clock.png':
            source['settings']['file'] = placeholder.as_posix()
    add_board(data)
    add_site_scenes(data)
    # Match the board editor's desktop audio routing in both recording formats.
    vertical = next(s for s in data['sources'] if s['name']==VERTICAL)
    scene = next(s for s in data['sources'] if s['name']==SCENE)['settings']
    audio = copy.deepcopy(next(i for i in vertical['settings']['items'] if i['name'].startswith('AUDIO | SHORTS')))
    scene['id_counter'] += 1
    audio.update(id=scene['id_counter'], scale_ref=dict(x=1920., y=1080.), pos_rel=dict(x=-1920/1080, y=-1.))
    scene['items'].append(audio)
    if mode != 'normal':
        camera = next(s for s in data['sources'] if s['id']=='dshow_input' and s['name'].startswith('LIVE | FACECAM'))
        if mode == 'browser':
            kind, title = 'browser_source', 'ChessKingTattoo Browser Feed'
            camera['settings'] = dict(url='http://127.0.0.1:8765/', is_local_file=False,
                                      width=1920, height=1080, shutdown=False, fps_custom=True, fps=60)
        else:
            kind, title = 'chess_potter_native_camera', 'Chess Potter Native Camera'
        camera.update(id=kind, versioned_id=kind, name='LIVE | FACECAM — '+title)
        for source in data['sources']+data['groups']:
            if ' CAMERA / ' in source['name'] and source['name'].endswith(' setup'):
                source['settings']['text'] = 'Start Studio from Tools > Scripts\nor run Start_Studio.py.'
            for item in source['settings'].get('items', []):
                if item['source_uuid']==camera['uuid']:
                    item['name'] = camera['name']
    label = 'Normal' if mode=='normal' else 'Live King'
    data.update(name=f'Chess Studio V604 Startup Fix - {label}', current_scene=SCENE, current_program_scene=SCENE)
    target = folder/f'Import into OBS - {label}.json'
    content = (json.dumps(data, ensure_ascii=False, indent=2)+'\n').encode()
    if not target.exists() or target.read_bytes() != content:
        temp = target.with_suffix('.json.tmp')
        temp.write_bytes(content)
        temp.replace(target)
    print(target)
    return target


def prepare_pair(folder, mode):
    prepare(folder, 'native' if mode == 'native' else 'browser')
    prepare(folder, 'normal')
