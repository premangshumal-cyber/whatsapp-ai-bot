"""Runs only for one transcription and then releases all speech-model memory."""
import sys
from faster_whisper import WhisperModel

if __name__=="__main__":
    audio,model,language=sys.argv[1:]
    recognizer=WhisperModel(model,device="cpu",compute_type="int8",local_files_only=True,cpu_threads=2)
    segments,_=recognizer.transcribe(audio,beam_size=1,vad_filter=True,language=None if language=="auto" else language)
    sys.stdout.buffer.write(" ".join(s.text.strip() for s in segments).encode("utf-8"))
