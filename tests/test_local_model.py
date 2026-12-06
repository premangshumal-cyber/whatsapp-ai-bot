import io, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
import local_model as lm

class LocalModelTests(unittest.TestCase):
    def test_installed_tag_reused_without_import_or_prompt(self):
        with patch.object(lm,'installed',return_value=True), patch.object(lm,'import_model') as imp, patch('builtins.input') as prompt:
            lm.prepare('ollama')
        imp.assert_not_called(); prompt.assert_not_called()
    def test_only_exact_model_tag_accepted(self):
        for tags, result in [([{'name':'deepseek-r1:8b'}],False),([{'model':lm.MODEL}],True),([{'name':lm.MODEL}],True)]:
            with patch.object(lm.urllib.request,'build_opener') as op:
                op.return_value.open.return_value.__enter__.return_value=io.BytesIO(json.dumps({'models':tags}).encode())
                self.assertEqual(lm.installed(),result)
    def test_missing_model_cancel_never_downloads(self):
        with patch.object(lm,'installed',return_value=False), patch.object(lm,'candidates',return_value=iter([])), patch('builtins.input',return_value=''), patch.object(lm.subprocess,'run') as run:
            with self.assertRaisesRegex(RuntimeError,'No local file'): lm.prepare('ollama')
            run.assert_not_called()
    def test_invalid_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'model.gguf'; f.write_bytes(b'HTML')
            with self.assertRaisesRegex(ValueError,'header'): lm.validate(f)
            f.write_bytes(b'GGUF')
            with self.assertRaisesRegex(ValueError,'size'): lm.validate(f)
    def test_import_local_file_no_pull(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'model with spaces.gguf'; f.write_bytes(b'GGUF')
            def fake_run(args, **kwargs):
                self.assertEqual(args[:4],['ollama','create',lm.MODEL,'-f'])
                self.assertEqual(Path(args[4]).read_text(),f'FROM "{f.as_posix()}"\n')
                self.assertEqual(kwargs['env']['OLLAMA_HOST'],lm.URL)
            with patch.object(lm,'validate',return_value=f), patch.object(lm,'installed',return_value=True), patch.object(lm.subprocess,'run',side_effect=fake_run) as run:
                lm.import_model('ollama',f)
                run.assert_called_once()
    def test_import_failure_does_not_fallback_to_download(self):
        with patch.object(lm,'installed',return_value=False), patch.object(lm,'import_model',side_effect=RuntimeError('failed')) as imp:
            with self.assertRaisesRegex(RuntimeError,'failed'): lm.prepare('ollama','file.gguf')
            imp.assert_called_once()
if __name__=='__main__': unittest.main()
