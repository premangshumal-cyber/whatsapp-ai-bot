"""Optional desktop components. No downloads run during normal startup."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


def local_python():
    candidates=[]
    if not getattr(sys,"frozen",False):candidates.append([sys.executable])
    if os.name=="nt":
        path=Path(os.environ.get("LOCALAPPDATA","."))/"Programs"/"Python"
        candidates.extend([str(p)] for p in sorted(path.glob("Python3*/python.exe"),reverse=True))
        if shutil.which("py"):candidates.append([shutil.which("py"),"-3"])
    other=shutil.which("python") or shutil.which("python3")
    if other and "windowsapps" not in other.lower():candidates.append([other])
    for args in candidates:
        try:
            check=subprocess.run(args+["-c","import sys;sys.exit(not ((3,10)<=sys.version_info[:2]<=(3,13)))"],capture_output=True,timeout=8,
                                 creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0))
            if check.returncode==0:return args
        except (OSError,subprocess.TimeoutExpired):pass
    raise ValueError("Install standard Python 3.12 for the optional speech pack, then retry.")


def install_speech(root):
    root=Path(root)
    venv=root/"speech-environment"
    python=venv/("Scripts/python.exe" if os.name=="nt" else "bin/python")
    target=root/"speech-models"/"tiny"
    flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
    def run(args,timeout):
        result=subprocess.run(args,timeout=timeout,creationflags=flags,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        if result.returncode:raise ValueError("Speech setup failed. Check free disk space, Python, and access to PyPI and Hugging Face.")
    if not python.is_file():run(local_python()+["-m","venv",str(venv)],120)
    run([str(python),"-m","pip","install","--disable-pip-version-check","faster-whisper==1.2.1"],900)
    target.mkdir(parents=True,exist_ok=True)
    run([str(python),"-I","-c",
         "from huggingface_hub import snapshot_download;import sys;snapshot_download('Systran/faster-whisper-tiny',local_dir=sys.argv[1],allow_patterns=['model.bin','config.json','tokenizer.json','vocabulary.*','preprocessor_config.json'])",
         str(target)],900)
    if not (target/"model.bin").is_file():raise ValueError("Incomplete speech model. Retry setup.")
    return str(python),str(target)


def ocr_page(raw,number):
    raster,tess=shutil.which("pdftoppm"),shutil.which("tesseract")
    if not raster or not tess:raise ValueError("For local OCR install Poppler pdftoppm and Tesseract on PATH, then restart Rill.")
    with tempfile.TemporaryDirectory(prefix="rill-ocr-") as tmp:
        folder=Path(tmp);pdf=folder/"scan.pdf";pdf.write_bytes(raw)
        flags=getattr(subprocess,"CREATE_NO_WINDOW",0)
        subprocess.run([raster,"-f",str(number),"-l",str(number),"-singlefile","-scale-to","1800","-png",str(pdf),str(folder/"page")],
                       stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=True,timeout=45,creationflags=flags)
        out=subprocess.run([tess,str(folder/"page.png"),"stdout"],stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,check=True,timeout=50,creationflags=flags)
        return out.stdout.decode("utf-8","replace").strip()
