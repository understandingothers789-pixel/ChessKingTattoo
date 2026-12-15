"""Create OBS import files with absolute paths to the bundled Lua scripts."""
import json
from pathlib import Path


def main():
    folder = Path(__file__).resolve().parent
    output = folder / 'Import'
    for template in sorted(folder.glob('Chess_V604_*.json')):
        collection = json.loads(template.read_text(encoding='utf-8'))
        for entry in collection['modules']['scripts-tool']:
            script = folder / 'Lua' / Path(entry['path']).name
            if not script.is_file():
                raise SystemExit(f'Missing Lua script: {script}')
            entry['path'] = script.as_posix()
        output.mkdir(exist_ok=True)
        target = output / template.name
        target.write_text(json.dumps(collection, ensure_ascii=False, indent=2) + '\n',
                          encoding='utf-8')
        print(target)


if __name__ == '__main__':
    main()
