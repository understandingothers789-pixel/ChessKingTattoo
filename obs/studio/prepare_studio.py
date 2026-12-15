"""Prepare portable V604 OBS collections with a dedicated board scene."""
import copy
import json
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

SCENE = '03E | OBS CHESS BOARD — CAPTURE VIEW'
CAPTURE = 'LIVE | OBS CHESS BOARD — SELECT CAPTURE WINDOW'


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
    new_capture.update(mixers=0)
    new_capture['settings'].update(
        capture_audio=False, window='OBS Chess Board — Capture - Brave:Chrome_WidgetWin_1:brave.exe',
        priority=1)
    for parent in (new_scene, new_board):
        for item in parent['settings']['items']:
            if item['source_uuid'] == board['uuid']:
                item.update(name=new_board['name'], source_uuid=new_board['uuid'])
            if item['source_uuid'] == capture['uuid']:
                # Fit the complete capture window into the original square footprint.
                size = 850 * (1.086 if item.get('group_item_backup') else 1)
                item.update(name=CAPTURE, source_uuid=new_capture['uuid'],
                            crop_left=0, crop_top=0, crop_right=0, crop_bottom=0,
                            bounds_type=2, bounds_align=0, bounds_crop=False,
                            bounds={'x': size, 'y': size},
                            bounds_rel={'x': size/540, 'y': size/540},
                            scale={'x': 1., 'y': 1.}, scale_rel={'x': 1., 'y': 1.})
            if '03C | UNIFORM MARGIN + COORDINATES' in item['name']:
                item['visible'] = False
    sources.extend((new_scene, new_capture))
    groups.append(new_board)
    order = collection['scene_order']
    index = next(i for i,s in enumerate(order) if s['name'].startswith('03D |'))
    order.insert(index+1, {'name': SCENE})


def prepare(folder, mode=None):
    output = folder if mode else folder / 'Import'
    output.mkdir(exist_ok=True)
    templates = folder / 'Files' / 'OBS' if mode else folder / 'OBS'
    for template in sorted(templates.glob('Chess_V604_*.json')):
        if mode and (('Normal' in template.name) != (mode == 'normal')):
            continue
        collection = json.loads(template.read_text(encoding='utf-8'))
        for entry in collection['modules']['scripts-tool']:
            path = templates/'Lua'/Path(entry['path']).name
            if not path.is_file():
                raise FileNotFoundError(path)
            entry['path'] = path.as_posix()
        add_board(collection)
        collection['name'] += ' + OBS Chess Board'
        variants = [(template.name, collection)]
        if 'LiveKing' in template.name:
            browser = copy.deepcopy(collection)
            browser['name'] += ' (Browser Facecam)'
            camera = next(s for s in browser['sources'] if s['id']=='chess_potter_native_camera')
            camera.update(id='browser_source', versioned_id='browser_source')
            camera['settings'] = dict(url='http://127.0.0.1:8765/', is_local_file=False,
                                      width=1920, height=1080, shutdown=False)
            old = camera['name']
            camera['name'] = 'LIVE | FACECAM — ChessKingTattoo Browser Feed'
            for source in browser['sources']+browser['groups']:
                for item in source.get('settings', {}).get('items', []):
                    if item.get('name') == old:
                        item['name'] = camera['name']
            variants.append((template.stem+'_Browser.json', browser))
        for filename, data in variants:
            if mode:
                if ('_Browser' in filename) != (mode == 'browser'):
                    continue
                label = {'browser': 'Live King (Browser)', 'native': 'Live King (Native)',
                         'normal': 'Normal (Direct Webcam)'}[mode]
                data.update(name=f'Chess Studio V604 - {label}', current_scene=SCENE,
                            current_program_scene=SCENE)
                filename = f'Import into OBS - {label}.json'
            target = output/filename
            target.write_text(json.dumps(data, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')
            print(target)
            if mode:
                return target


if __name__ == '__main__':
    prepare(Path(__file__).resolve().parent)
