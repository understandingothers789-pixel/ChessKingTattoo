"""Prepare the selected OBS collection and start its matching camera feed."""
import argparse
from pathlib import Path
import subprocess
import sys
import webbrowser


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--native', action='store_const', const='native', dest='mode',
                      help='Use the installed Chess Potter native plugin.')
    mode.add_argument('--normal', action='store_const', const='normal', dest='mode',
                      help='Prepare the direct webcam collection without starting Live King.')
    parser.add_argument('--setup-only', action='store_true',
                        help='Generate the OBS import file and exit.')
    args = parser.parse_args()
    folder = Path(__file__).resolve().parent
    files = folder / 'Files'
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(files))
    from prepare_studio import prepare

    mode = args.mode or 'browser'
    target = prepare(folder, mode)
    if target is None:
        parser.error('The OBS template is missing. Extract the entire ZIP.')
    if args.setup_only:
        return 0

    from board_server import BoardServer, URL

    app = files / 'Live King'
    command = [sys.executable, str(app / 'Start_ChessKingTattoo_v6.1.0.py')]
    if mode == 'browser':
        command.append('--browser-feed')
    try:
        board = BoardServer((files/'Board.html').read_bytes())
    except OSError as error:
        parser.error(f'Cannot start the board service. Close the previous Studio session and retry. {error}')
    with board:
        webbrowser.open(URL)
        if mode == 'normal':
            input('Board service is running. Press Enter here to stop it. ')
            return 0
        return subprocess.run(command, cwd=app).returncode



if __name__ == '__main__':
    raise SystemExit(main())
