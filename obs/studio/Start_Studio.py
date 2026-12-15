"""Prepare the selected OBS collection and start its matching camera feed."""
import argparse
import base64
import json
from pathlib import Path
import socket
import subprocess
from uuid import uuid4
import sys
import webbrowser


def board_html(folder):
    """Prefer user-supplied files. Never include these in public builds."""
    html = (folder/'OBS Chess Board.html').read_bytes()
    clips = {}
    for name in ('Move','Capture','move-self','capture','move-check','game-end','castle','promote'):
        path = folder/'Sounds'/(name+'.mp3')
        # Separate case-insensitive Capture.mp3 names by site if both exist.
        site = 'Lichess' if name[0].isupper() else 'Chess.com'
        specific = path.parent/site/path.name
        if specific.is_file():
            path = specific
        if path.is_file() and 0 < path.stat().st_size <= 350000:
            clips[site+name] = 'data:audio/mpeg;base64,' + base64.b64encode(path.read_bytes()).decode()
    if clips:
        script = b'<script>window.studioSounds='+json.dumps(clips).encode()+b'</script>'
        html = html.replace(b'</head>', script+b'</head>', 1)
    return html


def camera_ready():
    try:
        with socket.create_connection(('127.0.0.1', 8765), timeout=.2):
            return True
    except OSError:
        return False


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--native', action='store_const', const='native', dest='mode',
                      help='Use the installed Chess Potter native plugin.')
    mode.add_argument('--normal', action='store_const', const='normal', dest='mode',
                      help='Prepare the direct webcam collection without starting Live King.')
    parser.add_argument('--setup-only', action='store_true',
                        help='Generate both OBS imports and exit.')
    parser.add_argument('--from-obs', action='store_true', help=argparse.SUPPRESS)
    parser.add_argument('--preview', action='store_true', help='Show the extra camera preview.')
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent
    files = folder / 'Files'
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(files))
    from prepare_studio import prepare_pair

    mode = args.mode or 'browser'
    if args.setup_only:
        prepare_pair(folder, mode)
        return 0

    from board_server import BoardServer, URL
    try:
        board = BoardServer(board_html(folder))
    except OSError as error:
        import errno
        if args.from_obs and (error.errno == errno.EADDRINUSE or getattr(error, "winerror", None) == 10048):
            return 0
        parser.error(f'Cannot start the board service. Close the previous Studio session and retry. {error}')

    with board:
        if not args.from_obs:
            prepare_pair(folder, mode)
        lua = files / 'OBS' / 'Lua'
        ready = lua / 'board.ready'
        camera = lua / 'camera.ready'
        session = uuid4().hex
        camera.unlink(missing_ok=True)
        ready.write_text(session, encoding='ascii')
        try:
            webbrowser.open(URL)
            if mode == 'normal':
                input('Board service is running. Press Enter here to stop it. ')
                return 0
            app = files / 'Live King'
            command = [sys.executable, str(app / 'Start_ChessKingTattoo_v6.1.0.py')]
            if not args.preview:
                command.append('--no-preview')
            if mode == 'browser':
                if camera_ready():
                    parser.error('Camera port 8765 is busy. Close the other filter before starting Studio.')
                command.append('--browser-feed')
            with subprocess.Popen(command, cwd=app) as process:
                if mode == 'browser':
                    while process.poll() is None:
                        if camera_ready():
                            camera.write_text(session, encoding='ascii')
                            break
                        try:
                            process.wait(timeout=.4)
                        except subprocess.TimeoutExpired:
                            pass
                return process.wait()
        finally:
            ready.unlink(missing_ok=True)
            camera.unlink(missing_ok=True)

if __name__ == '__main__':
    raise SystemExit(main())
