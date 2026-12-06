"""Reuse or import a local DeepSeek model. Never invoke ollama pull/run."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import tempfile
import urllib.request

MODEL = 'deepseek-r1:7b'
URL = 'http://127.0.0.1:11434'
FILENAME = 'DeepSeek-R1-Distill-Qwen-7B.Q4_K_M.gguf'


def installed():
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(URL + '/api/tags', timeout=5) as response:
        models = json.load(response)['models']
    return any(m.get('name') == MODEL or m.get('model') == MODEL for m in models)


def candidates():
    for directory in (Path(__file__).resolve().parent, Path.home() / 'Downloads',
                      Path.home() / 'Desktop', Path('D:/AI/Models'), Path('C:/AI/Models')):
        p = directory / FILENAME
        if p.is_file():
            yield p.resolve()


def validate(path):
    path = Path(path).expanduser().resolve(strict=True)
    if not path.is_file() or path.suffix.lower() != '.gguf':
        raise ValueError('Select the downloaded .gguf model file, not a webpage or installer.')
    with path.open('rb') as f:
        if f.read(4) != b'GGUF':
            raise ValueError('This file does not have a GGUF header.')
    if not 4_000_000_000 <= path.stat().st_size <= 5_500_000_000:
        raise ValueError('Unexpected file size for the selected 4.7 GB model. Check the download.')
    if any(c in str(path) for c in ('\n', '\r', '"')):
        raise ValueError('Unsupported path. Move the GGUF file to a simple folder first.')
    return path


def import_model(ollama, path):
    path = validate(path)
    # Import the local GGUF; Ollama derives the chat template from model metadata.
    # A quoted absolute path is supported by the Modelfile parser.
    with tempfile.TemporaryDirectory(prefix='rill-import-') as tmp:
        file = Path(tmp) / 'Modelfile'
        file.write_text(f'FROM "{path.as_posix()}"\n', encoding='utf-8')
        env = dict(os.environ, OLLAMA_HOST=URL)
        subprocess.run([ollama, 'create', MODEL, '-f', str(file)], env=env, check=True)
    if not installed():
        raise RuntimeError('Import returned but model is not listed by the local Ollama server.')


def prepare(ollama, source=None):
    if installed():
        print('Existing deepseek-r1:7b found. Reusing it; no model download.')
        return
    print('The local Ollama server does not list deepseek-r1:7b yet.')
    print('Import your already downloaded DeepSeek-R1-Distill-Qwen-7B Q4_K_M GGUF.')
    if source is None:
        found = next(candidates(), None)
        if found:
            print('Found: ' + str(found))
            if input('Use this file? [y/N]: ').strip().lower() == 'y':
                source = str(found)
        if not source:
            source = input('Paste the full .gguf file path (or Enter to cancel): ').strip().strip('"')
    if not source:
        raise RuntimeError('No local file selected. No model was downloaded.')
    print('Importing locally; Ollama may need another 5 GB of disk space.')
    import_model(ollama, source)
    print('Local model ready. No model download performed.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--ollama', default='ollama')
    parser.add_argument('--gguf')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    try:
        if args.check:
            if not installed():
                raise RuntimeError('deepseek-r1:7b missing. Run START-RILL-AI.bat first.')
            print('Local model is registered and Ollama is responding.')
        else:
            prepare(args.ollama, args.gguf)
    except (Exception, KeyboardInterrupt) as e:
        parser.exit(1, f'Local model setup stopped: {e}\nNo automatic model download is enabled.\n')


if __name__ == '__main__':
    main()
