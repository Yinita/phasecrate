"""Phasecrate. Edit existing recordings, entirely on this machine."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "docs"
CACHE = ROOT / ".cache"
INBOX = ROOT / "inbox"
RENDERS = ROOT / "renders"
RATE = 48000
AUDIO_EXT = {".wav", ".aiff", ".aif", ".m4a", ".aac", ".mp3", ".flac", ".ogg", ".opus", ".mp4", ".webm"}
