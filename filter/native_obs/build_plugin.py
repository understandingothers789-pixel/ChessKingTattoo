"""Build a Windows x64 OBS plugin using the official OBS plugin template.
Run from any cwd. Does not modify OBS until --install is requested.
"""
import argparse, json, os, pathlib, shutil, subprocess, sys
HERE=pathlib.Path(__file__).resolve().parent
TEMPLATE=HERE/'_build_template'
STAGE=HERE/'dist'/'chess-potter-native-camera'
NAME='chess-potter-native-camera'

def run(args,cwd=None):
    print('>',subprocess.list2cmdline([str(a) for a in args]),flush=True)
    subprocess.run([str(a) for a in args],cwd=cwd,check=True)

def build():
    for executable in ('git','cmake'):
        if not shutil.which(executable):
            raise RuntimeError(f'{executable} not found in PATH. See README.txt for build prerequisites.')
    if not TEMPLATE.exists():
        run(['git','clone','--depth','1','https://github.com/obsproject/obs-plugintemplate.git',TEMPLATE])
    if not (TEMPLATE/'.git').is_dir():
        raise RuntimeError(f'{TEMPLATE} exists but is not an official template checkout. Rename it and retry.')
    origin=subprocess.check_output(['git','remote','get-url','origin'],cwd=TEMPLATE,text=True).strip()
    if origin!='https://github.com/obsproject/obs-plugintemplate.git':
        raise RuntimeError('Unexpected template origin; refusing to run this checkout.')
    revision=subprocess.check_output(['git','rev-parse','HEAD'],cwd=TEMPLATE,text=True).strip()
    for f in ('plugin-main.c','frame_protocol.h'):
        shutil.copy2(HERE/f,TEMPLATE/'src'/f)
    spec=TEMPLATE/'buildspec.json';data=json.loads(spec.read_text(encoding='utf-8'))
    data.update(name=NAME,displayName='Chess Potter Native Camera',version='1.0.0',author='Chess Potter',website='https://www.youtube.com/@ChessPotterexe',email='')
    spec.write_text(json.dumps(data,indent=2)+'\n',encoding='utf-8')
    cmake=TEMPLATE/'CMakeLists.txt';txt=cmake.read_text(encoding='utf-8')
    marker='# Chess Potter: compile C17'
    if marker not in txt:
        txt+='\n'+marker+'\nset_property(TARGET ${CMAKE_PROJECT_NAME} PROPERTY C_STANDARD 17)\nset_property(TARGET ${CMAKE_PROJECT_NAME} PROPERTY C_STANDARD_REQUIRED ON)\n'
        cmake.write_text(txt,encoding='utf-8')
    print('Official template commit:',revision,'| OBS SDK:',data['dependencies']['obs-studio']['version'],flush=True)
    run(['cmake','--preset','windows-x64','-DENABLE_FRONTEND_API=OFF','-DENABLE_QT=OFF'],TEMPLATE)
    run(['cmake','--build','--preset','windows-x64'],TEMPLATE)
    candidates=list((TEMPLATE/'build_x64').rglob(NAME+'.dll'))
    candidates=[p for p in candidates if p.is_file() and 'RelWithDebInfo' in p.parts]
    if not candidates:raise RuntimeError('Build completed but plugin DLL was not found.')
    dll=max(candidates,key=lambda p:p.stat().st_mtime_ns)
    STAGE.mkdir(parents=True,exist_ok=True);(STAGE/'data').mkdir(exist_ok=True)
    shutil.copy2(dll,STAGE/(NAME+'.dll'))
    (STAGE/'data'/'README.txt').write_text('Chess Potter Native Camera. No locale data required.\n',encoding='utf-8')
    (STAGE/'BUILD_INFO.txt').write_text(f'Template commit: {revision}\nOBS SDK: {data["dependencies"]["obs-studio"]["version"]}\n',encoding='utf-8')
    print('Built plugin:',STAGE/(NAME+'.dll'),flush=True)
    print('Close OBS, then run py -3.12 native_obs/build_plugin.py --install (OBS 33+ installed version).',flush=True)

def install(root=None):
    dll=STAGE/(NAME+'.dll')
    if not dll.is_file():raise RuntimeError('Build the plugin first; no compiled DLL is included.')
    if root is None:root=pathlib.Path(os.environ['ProgramData'])/'obs-studio'/'plugins'
    target=root/NAME
    # Check OBS is closed before replacing a loaded module. No elevation or policy change.
    result=subprocess.check_output(['tasklist','/FI','IMAGENAME eq obs64.exe','/NH'],text=True,errors='replace')
    if 'obs64.exe' in result.lower():raise RuntimeError('Close OBS Studio before installing the plugin.')
    if (target/'bin'/'64bit'/(NAME+'.dll')).exists():raise RuntimeError(f'An older layout exists in {target}. Remove that duplicate manually before installing.')
    target.mkdir(parents=True,exist_ok=True);(target/'data').mkdir(exist_ok=True)
    shutil.copy2(dll,target/dll.name)
    shutil.copy2(STAGE/'data'/'README.txt',target/'data'/'README.txt')
    print('Installed:',target/dll.name,flush=True)
    print('Open OBS and confirm Sources > + > Chess Potter Live Camera (Native).',flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--install',action='store_true');p.add_argument('--plugin-root',type=pathlib.Path,help='Custom OBS 33+ plugin directory (e.g. portable OBS/plugins)');a=p.parse_args()
    try:
        if sys.platform!='win32':raise RuntimeError('Run this build script on Windows x64.')
        if a.install:install(a.plugin_root)
        else:build()
    except (OSError,RuntimeError,subprocess.CalledProcessError,KeyError) as e:
        print('ERROR:',e,file=sys.stderr);sys.exit(1)
