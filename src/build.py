"""Rebuild on Windows using the bundled EXE as the offline runtime source."""
import io, os, re, sys, tempfile, subprocess, zipfile, py_compile, hashlib
from pathlib import Path
src=Path(__file__).resolve().parent
modules='app team accounts checked_cache core directory dolphin filters live photo phone_api screening ui vault'.split()
scripts='vk.cjs names.cjs contact.cjs estimate.cjs probe.cjs'.split()

def runtime(exe):
    data=exe.read_bytes()
    for mark in re.finditer(rb'PK\x05\x06',data):
        try:z=zipfile.ZipFile(io.BytesIO(data[:mark.end()+18]))
        except zipfile.BadZipFile:continue
        if 'pythonw.exe' in z.namelist():
            if z.testzip():raise ValueError('Bad runtime')
            return z
    raise ValueError('Runtime missing')

def package(folder,exe):
    old=runtime(exe)
    with zipfile.ZipFile(folder/'AX_TEAM_AX.zip','w',zipfile.ZIP_DEFLATED) as lib:
        for name in modules:
            path=folder/(name+'.pyc')
            py_compile.compile(str(src/(name+'.py')),str(path),name+'.py',doraise=True,optimize=1)
            lib.write(path,path.name)
    with zipfile.ZipFile(folder/'runtime.zip','w',zipfile.ZIP_DEFLATED) as z:
        for f in old.infolist():
            if f.filename in scripts+['AX_TEAM_AX.zip']:continue
            if '..' in Path(f.filename).parts or Path(f.filename).is_absolute():raise ValueError('Bad file')
            z.writestr(f.filename,old.read(f))
        z.write(folder/'AX_TEAM_AX.zip','AX_TEAM_AX.zip')
        for script in scripts:z.write(src/script,script)
    with zipfile.ZipFile(folder/'app.zip','w',zipfile.ZIP_DEFLATED) as z:
        z.write(src/'bootstrap.py','app.py')

if __name__=='__main__':
    if sys.version_info[:2]!=(3,12):raise SystemExit('Use Python 3.12')
    exe=Path(sys.argv[1]) if len(sys.argv)>1 else src.parent/'AX_TEAM_AX.exe'
    output=src.parent/'dist'
    output.mkdir(exist_ok=True)
    compiler=Path(os.environ['WINDIR'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    with tempfile.TemporaryDirectory() as tmp:
        folder=Path(tmp)
        package(folder,exe)
        tag=hashlib.sha256((folder/'runtime.zip').read_bytes()).hexdigest()[:10]
        launcher=(src/'Launcher.cs').read_text('utf-8-sig').replace('ax-runtime-20261221d','ax-runtime-'+tag)
        (folder/'Launcher.cs').write_text(launcher,'utf-8-sig')
        subprocess.run([compiler,'/nologo','/target:winexe','/platform:x64','/out:'+str(output/'AX_TEAM_AX.exe'),
            '/r:System.IO.Compression.dll','/r:System.IO.Compression.FileSystem.dll','/r:System.Windows.Forms.dll',
            '/resource:runtime.zip,runtime.zip','/resource:app.zip,app.zip','Launcher.cs'],cwd=tmp,check=True)
