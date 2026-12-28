# -*- coding: utf-8 -*-
"""Movie Word Mate — bilingual subtitle maker for Windows.

Loads a subtitle file, auto-detects its language through Google Translate,
translates each unique cue to Sinhala, then writes styled ASS and compatible SRT.
"""
from __future__ import annotations

import csv
import html
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from pathlib import Path
from dataclasses import dataclass

APP_NAME = "Movie Word Mate"
SUPPORTED = {".srt", ".ass", ".ssa", ".vtt"}

VOCAB_STOPWORDS = {
    "the", "and", "for", "you", "are", "but", "not", "with", "this", "that",
    "was", "were", "have", "has", "had", "his", "her", "she", "him", "they",
    "them", "their", "there", "here", "from", "your", "what", "when", "where",
    "who", "why", "how", "all", "any", "can", "could", "would", "should",
    "will", "shall", "just", "than", "then", "now", "out", "about", "into",
    "onto", "over", "under", "again", "once", "very", "more", "most", "some",
    "such", "only", "own", "same", "each", "every", "both", "few", "many",
    "much", "other", "another", "our", "ours", "its", "it's", "your", "you're",
    "you've", "you'll", "you'd", "they're", "they've", "they'll", "they'd",
    "we", "us", "we're", "we've", "we'll", "we'd", "i", "me", "my", "mine",
    "i'm", "i've", "i'll", "i'd", "he", "he's", "he'd", "he'll", "it", "it'd",
    "it'll", "a", "an", "as", "at", "by", "if", "in", "of", "on", "or", "so",
    "to", "up", "be", "is", "am", "do", "does", "did", "been", "being",
    "because", "while", "after", "before", "until", "though", "although",
    "also", "too", "well", "off", "down", "seem", "seems", "get", "got", "go", "goes", "going",
    "went", "come", "comes", "came", "make", "made", "take", "took", "see",
    "saw", "know", "knew", "think", "thought", "say", "said", "tell", "told",
    "one", "two", "three", "yeah", "yes", "no", "okay", "ok", "oh", "ah", "uh", "um"
}
ENGLISH_WORD_RE = re.compile(r"[A-Za-z]+(?:['’][A-Za-z]+)?")
VOCAB_FIELDS = ["English Word", "Sinhala Meaning", "Example Sentence", "Subtitle File", "Saved On"]


@dataclass
class Cue:
    start: float
    end: float
    text: str


def read_text_file(path: Path) -> str:
    raw = path.read_bytes()
    for encoding in ("utf-8-sig", "utf-16", "utf-8", "cp1252", "latin-1"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def parse_time(value: str) -> float:
    value = value.strip().replace(",", ".")
    parts = value.split(":")
    if len(parts) == 3:
        hours, minutes, seconds = parts
    elif len(parts) == 2:
        hours = "0"
        minutes, seconds = parts
    else:
        raise ValueError(f"Invalid subtitle time: {value}")
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def clean_subtitle_text(value: str) -> str:
    value = value.replace("\\N", " ").replace("\\n", " ").replace("\\h", " ")
    value = re.sub(r"\{[^}]*\}", "", value)
    value = re.sub(r"</?\w+[^>]*>", "", value)
    value = value.replace("\u200e", "").replace("\u200f", "")
    value = html.unescape(value)
    value = re.sub(r"\s+", " ", value).strip()
    return value


def parse_srt_vtt(text: str) -> list[Cue]:
    cues: list[Cue] = []
    timing = re.compile(
        r"(?P<start>(?:\d{1,2}:)?\d{2}:\d{2}[,.]\d{1,3})\s+-->\s+"
        r"(?P<end>(?:\d{1,2}:)?\d{2}:\d{2}[,.]\d{1,3})"
    )
    blocks = re.split(r"\r?\n\s*\r?\n", text.replace("\ufeff", ""))
    for block in blocks:
        lines = block.strip().splitlines()
        if not lines:
            continue
        match_at = next((i for i, line in enumerate(lines) if timing.search(line)), None)
        if match_at is None:
            continue
        match = timing.search(lines[match_at])
        if not match:
            continue
        try:
            start = parse_time(match.group("start"))
            end = parse_time(match.group("end"))
        except Exception:
            continue
        raw = "\n".join(lines[match_at + 1:])
        cleaned = clean_subtitle_text(raw)
        if end > start and cleaned:
            cues.append(Cue(start, end, cleaned))
    return cues


def parse_ass_ssa(text: str) -> list[Cue]:
    cues: list[Cue] = []
    section = ""
    event_format: list[str] | None = None
    for line in text.splitlines():
        line = line.strip("\ufeff\r\n")
        if line.startswith("[") and line.endswith("]"):
            section = line.casefold()
            continue
        if section != "[events]":
            continue
        if line.casefold().startswith("format:"):
            event_format = [part.strip().casefold() for part in line.split(":", 1)[1].split(",")]
            continue
        if not line.casefold().startswith("dialogue:") or not event_format:
            continue
        raw = line.split(":", 1)[1].lstrip()
        fields = raw.split(",", len(event_format) - 1)
        if len(fields) != len(event_format):
            continue
        item = dict(zip(event_format, fields))
        try:
            start = parse_time_ass(item["start"])
            end = parse_time_ass(item["end"])
            cue_text = clean_subtitle_text(item.get("text", ""))
        except Exception:
            continue
        if end > start and cue_text:
            cues.append(Cue(start, end, cue_text))
    return cues


def parse_time_ass(value: str) -> float:
    return parse_time(value)


def parse_subtitle(path: Path) -> list[Cue]:
    text = read_text_file(path)
    suffix = path.suffix.lower()
    if suffix in {".ass", ".ssa"}:
        cues = parse_ass_ssa(text)
    elif suffix in {".srt", ".vtt"}:
        cues = parse_srt_vtt(text)
    else:
        raise ValueError("මෙම subtitle format එක තවම සහාය නොදක්වයි.")
    if not cues:
        raise ValueError(
            "Subtitle cues හමු වුණේ නැහැ. File එක SRT, ASS, SSA හෝ VTT එකක්ද සහ encoding එක නිවැරදිද බලන්න."
        )
    return cues





def get_ffmpeg_executable() -> str:
    """Find the bundled FFmpeg executable, then fall back to imageio-ffmpeg or PATH."""
    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    bundled = bundle_root / "tools" / "ffmpeg.exe"
    if bundled.exists():
        return str(bundled)
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        fallback = shutil.which("ffmpeg")
        if fallback:
            return fallback
    raise RuntimeError("FFmpeg වැඩසටහන සොයාගත නොහැක. MovieWordMate Setup එක නැවත Install කරන්න.")


def parse_embedded_subtitle_tracks(ffmpeg_output: str) -> list[dict[str, str | int]]:
    """Parse subtitle stream metadata printed by FFmpeg."""
    tracks: list[dict[str, str | int]] = []
    pattern = re.compile(
        r"Stream #0:(?P<index>\d+)(?:\((?P<language>[^)]+)\))?:\s*Subtitle:\s*(?P<codec>[^,\r\n]+)",
        re.IGNORECASE,
    )
    for line in ffmpeg_output.splitlines():
        match = pattern.search(line)
        if match:
            tracks.append({
                "stream_index": int(match.group("index")),
                "language": (match.group("language") or "und").strip(),
                "codec": match.group("codec").strip().casefold().split()[0],
            })
    return tracks


TEXT_SUBTITLE_CODECS = {
    "subrip", "srt", "ass", "ssa", "mov_text", "text", "webvtt",
    "microdvd", "jacosub", "sami", "realtext", "mpl2",
}


def choose_text_subtitle_track(tracks: list[dict[str, str | int]]) -> dict[str, str | int]:
    """Prefer an English text subtitle stream, otherwise use the first text stream."""
    usable = [track for track in tracks if str(track.get("codec", "")).casefold() in TEXT_SUBTITLE_CODECS]
    if not usable:
        if tracks:
            raise ValueError(
                "Movie එකේ subtitle track එක image-based (PGS/DVD) format එකක්. "
                "මෙම Version එකට එය තවම extract/OCR කළ නොහැක. "
                "OCR mode එක භාවිත කළ හැක්කේ video රූපයටම බැඳී පෙනෙන subtitles සඳහා පමණයි."
            )
        raise ValueError("Movie ගොනුව තුළ subtitle track එකක් හමු වුණේ නැහැ.")
    for track in usable:
        if str(track.get("language", "")).casefold() in {"eng", "en", "english"}:
            return track
    return usable[0]


def extract_embedded_subtitle_cues(video_path: Path) -> tuple[list[Cue], str]:
    """Extract a text subtitle stream from a movie container and parse it."""
    ffmpeg = get_ffmpeg_executable()
    probe = subprocess.run(
        [ffmpeg, "-hide_banner", "-i", str(video_path)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=90,
    )
    diagnostic = (probe.stderr or "") + "\n" + (probe.stdout or "")
    tracks = parse_embedded_subtitle_tracks(diagnostic)
    track = choose_text_subtitle_track(tracks)
    with tempfile.TemporaryDirectory(prefix="moviewordmate_subtitle_") as temp_dir:
        extracted = Path(temp_dir) / "embedded_subtitle.srt"
        result = subprocess.run(
            [
                ffmpeg, "-y", "-hide_banner", "-loglevel", "error",
                "-i", str(video_path), "-map", f"0:{track['stream_index']}",
                "-c:s", "srt", str(extracted),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=300,
        )
        if result.returncode != 0 or not extracted.exists() or extracted.stat().st_size == 0:
            detail = (result.stderr or "").strip()
            raise ValueError(
                "Movie එකේ subtitle track එක extract කරන්න බැරි වුණා. "
                "එය PGS/DVD වැනි image subtitles විය හැකියි."
                + (f"\n\nFFmpeg: {detail[:600]}" if detail else "")
            )
        cues = parse_subtitle(extracted)
    description = f"Stream {track['stream_index']} · {track['language']} · {track['codec']}"
    return cues, description


def configure_tesseract() -> tuple[str, str]:
    """Locate the bundled Tesseract OCR binary and English trained data."""
    import pytesseract
    bundle_root = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
    bundled_dir = bundle_root / "tools" / "tesseract"
    candidates = [
        bundled_dir / "tesseract.exe",
        Path(os.environ.get("ProgramFiles", r"C:\Program Files")) / "Tesseract-OCR" / "tesseract.exe",
        Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Tesseract-OCR" / "tesseract.exe",
    ]
    exe = next((candidate for candidate in candidates if candidate.exists()), None)
    if exe is None:
        located = shutil.which("tesseract")
        if located:
            exe = Path(located)
    if exe is None:
        raise RuntimeError("OCR Engine එක හමු වුණේ නැහැ. MovieWordMate Setup එක නැවත Install කරන්න.")
    pytesseract.pytesseract.tesseract_cmd = str(exe)
    data_candidates = [exe.parent / "tessdata", bundled_dir / "tessdata"]
    tessdata_dir = next((item for item in data_candidates if (item / "eng.traineddata").exists()), None)
    if tessdata_dir is None:
        raise RuntimeError("English OCR language data (eng.traineddata) හමු වුණේ නැහැ.")
    return str(exe), str(tessdata_dir)


def normalize_ocr_text(value: str) -> str:
    value = clean_subtitle_text(value)
    value = re.sub(r"\s+", " ", value).strip()
    if len(value) < 3 or not re.search(r"[A-Za-z]{2,}", value):
        return ""
    return value


def extract_burned_in_subtitle_cues(
    video_path: Path,
    progress_callback=None,
    sample_fps: int = 1,
) -> list[Cue]:
    """Read video frames with FFmpeg and OCR the lower subtitle band (English OCR)."""
    try:
        import imageio_ffmpeg
        import pytesseract
        from PIL import Image, ImageOps, ImageFilter
    except ImportError as exc:
        raise RuntimeError("Video OCR සඳහා අවශ්‍ය package එකක් හමු වුණේ නැහැ: " + str(exc))

    _, tessdata_dir = configure_tesseract()
    # Ensure imageio-ffmpeg uses the same bundled FFmpeg executable in a frozen EXE.
    os.environ["IMAGEIO_FFMPEG_EXE"] = get_ffmpeg_executable()
    sample_rate = 1.0
    reader = imageio_ffmpeg.read_frames(
        str(video_path),
        pix_fmt="rgb24",
        output_params=["-vf", f"fps={int(sample_rate)}"],
    )
    try:
        metadata = next(reader)
    except StopIteration:
        raise ValueError("Video එකෙන් frames කියවිය නොහැකි වුණා.")
    width, height = metadata["size"]
    duration = float(metadata.get("duration") or 0.0)
    if width <= 0 or height <= 0:
        raise ValueError("Video dimensions හඳුනාගත නොහැකි වුණා.")

    cues: list[Cue] = []
    active: Cue | None = None
    active_key = ""
    last_seen = -10.0
    frame_number = 0

    try:
        for frame_bytes in reader:
            timestamp = frame_number / sample_rate
            frame_number += 1
            if duration and timestamp > duration:
                break

            image = Image.frombytes("RGB", (width, height), frame_bytes)
            crop = image.crop((0, int(height * 0.58), width, height))
            crop = crop.resize((max(1, crop.width * 2), max(1, crop.height * 2)))
            crop = ImageOps.autocontrast(crop.convert("L")).filter(ImageFilter.SHARPEN)

            try:
                raw_text = pytesseract.image_to_string(
                    crop,
                    lang="eng",
                    config=f'--oem 1 --psm 6 --tessdata-dir "{tessdata_dir}"',
                    timeout=15,
                )
            except Exception:
                raw_text = ""
            detected = normalize_ocr_text(raw_text)
            key = re.sub(r"[^a-z0-9]", "", detected.casefold())

            if detected:
                if active is not None and key == active_key and timestamp - last_seen <= 2.0:
                    active.end = timestamp + (1.0 / sample_rate)
                    if len(detected) > len(active.text):
                        active.text = detected
                else:
                    if active is not None and active.end > active.start:
                        cues.append(active)
                    active = Cue(
                        start=max(0.0, timestamp - (0.25 / sample_rate)),
                        end=timestamp + (1.0 / sample_rate),
                        text=detected,
                    )
                    active_key = key
                last_seen = timestamp
            elif active is not None and timestamp - last_seen > 1.2:
                active.end = max(active.start + 0.4, last_seen + 0.5)
                cues.append(active)
                active = None
                active_key = ""

            if progress_callback and frame_number % max(1, int(sample_rate * 5)) == 0 and duration:
                percent = min(25, int((timestamp / duration) * 25))
                progress_callback(percent, f"Video OCR scan… {int(timestamp)} / {int(duration)} seconds")

        if active is not None:
            if duration:
                active.end = min(duration, max(active.start + 0.4, last_seen + 0.8))
            cues.append(active)
    finally:
        try:
            reader.close()
        except Exception:
            pass

    cleaned: list[Cue] = []
    for cue in cues:
        cue.text = normalize_ocr_text(cue.text)
        if cue.text and cue.end > cue.start:
            if cleaned:
                previous = cleaned[-1]
                previous_key = re.sub(r"[^a-z0-9]", "", previous.text.casefold())
                this_key = re.sub(r"[^a-z0-9]", "", cue.text.casefold())
                if previous_key == this_key and cue.start - previous.end <= 1.5:
                    previous.end = max(previous.end, cue.end)
                    continue
            cleaned.append(cue)
    if not cleaned:
        raise ValueError(
            "Video එකේ පහළ subtitle ප්‍රදේශයෙන් කියවිය හැකි English text හමු වුණේ නැහැ. "
            "Subtitle පිහිටන ස්ථානය හෝ වීඩියෝ ගුණාත්මකභාවය නිසා OCR හඳුනාගැනීම අසාර්ථක විය හැකියි."
        )
    return cleaned



def write_plain_srt(path: Path, cues: list[Cue]) -> None:
    """Save extracted/OCR-recognized subtitle text with timestamps, before translation."""
    blocks = []
    for index, cue in enumerate(cues, start=1):
        blocks.append(
            f"{index}\n{srt_time(cue.start)} --> {srt_time(cue.end)}\n{cue.text}"
        )
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8-sig")


def ass_time(seconds: float) -> str:
    total_cs = max(0, int(round(seconds * 100)))
    h, rem = divmod(total_cs, 360000)
    m, rem = divmod(rem, 6000)
    s, cs = divmod(rem, 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def srt_time(seconds: float) -> str:
    total_ms = max(0, int(round(seconds * 1000)))
    h, rem = divmod(total_ms, 3600000)
    m, rem = divmod(rem, 60000)
    s, ms = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def ass_escape(value: str) -> str:
    return value.replace("{", "\\{").replace("}", "\\}")


def write_bilingual_ass(path: Path, cues: list[Cue], translations: list[str], include_original: bool) -> None:
    header = """[Script Info]
; Movie Word Mate bilingual subtitles
ScriptType: v4.00+
WrapStyle: 2
ScaledBorderAndShadow: yes
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Nirmala UI,32,&H00FFFFFF,&H0000FFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,1,2,60,60,42,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for cue, si in zip(cues, translations):
        original = ass_escape(cue.text)
        translated = ass_escape(si or "සිංහල පරිවර්තනය ලබාගත නොහැකි වුණා")
        if include_original:
            body = (
                r"{\an2\fs32\c&H00FFFFFF&\bord2\shad1}" + original
                + r"\N{\an2\fs24\c&H0000FFFF&\bord2\shad1}" + translated
            )
        else:
            body = r"{\an2\fs28\c&H0000FFFF&\bord2\shad1}" + translated
        lines.append(
            f"Dialogue: 0,{ass_time(cue.start)},{ass_time(cue.end)},Default,,0,0,0,,{body}\n"
        )
    path.write_text("".join(lines), encoding="utf-8-sig")


def write_bilingual_srt(path: Path, cues: list[Cue], translations: list[str], include_original: bool) -> None:
    blocks: list[str] = []
    for index, (cue, si) in enumerate(zip(cues, translations), start=1):
        text_lines = []
        if include_original:
            text_lines.append(cue.text)
        text_lines.append(si or "[Sinhala translation unavailable]")
        blocks.append(
            f"{index}\n{srt_time(cue.start)} --> {srt_time(cue.end)}\n" + "\n".join(text_lines)
        )
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8-sig")


def is_english_subtitle(cues: list[Cue]) -> bool:
    """Use language detection so French/Spanish/etc. words are not mislabelled as English."""
    sample = " ".join(cue.text for cue in cues[:250])[:7000]
    if len(sample.split()) < 12:
        return True
    try:
        from langdetect import DetectorFactory, detect_langs
        DetectorFactory.seed = 0
        guesses = detect_langs(sample)
        return bool(guesses and guesses[0].lang == "en" and guesses[0].prob >= 0.60)
    except Exception:
        # This check should never prevent the subtitle translation itself.
        return True


def extract_english_vocabulary(cues: list[Cue]) -> dict[str, tuple[str, str]]:
    """Collect unique English words and the first subtitle line where each appears."""
    found: dict[str, tuple[str, str]] = {}
    for cue in cues:
        for match in ENGLISH_WORD_RE.findall(cue.text):
            word = match.strip("'’")
            key = word.casefold()
            if len(re.sub(r"[^A-Za-z]", "", word)) < 3 or key in VOCAB_STOPWORDS:
                continue
            found.setdefault(key, (word, cue.text[:400]))
    return found


def vocabulary_file_path() -> Path:
    documents = Path.home() / "Documents"
    root = documents if documents.exists() else Path.home()
    folder = root / "MovieWordMate"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "Vocabulary.csv"


def load_vocabulary(path: Path) -> tuple[list[dict[str, str]], set[str]]:
    rows: list[dict[str, str]] = []
    known: set[str] = set()
    if path.exists():
        try:
            with path.open("r", encoding="utf-8-sig", newline="") as handle:
                for row in csv.DictReader(handle):
                    word = (row.get("English Word") or "").strip()
                    if word:
                        rows.append({field: row.get(field, "") or "" for field in VOCAB_FIELDS})
                        # Empty meanings are kept eligible for re-translation.
                        if (row.get("Sinhala Meaning") or "").strip():
                            known.add(word.casefold())
        except (OSError, csv.Error, UnicodeError):
            raise ValueError("Vocabulary.csv ගොනුව කියවිය නොහැක. Excel එකෙන් වසා නැවත උත්සාහ කරන්න.")
    return rows, known


def save_vocabulary(path: Path, rows: list[dict[str, str]]) -> None:
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=VOCAB_FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    temporary.replace(path)



class MovieWordMateApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Movie Word Mate — Bilingual Subtitles")
        self.root.geometry("860x700")
        self.root.minsize(760, 630)
        self.root.configure(bg="#f3f6fb")
        self.subtitle_path: Path | None = None
        self.video_path: Path | None = None
        self.output_ass: Path | None = None
        self.vocabulary_path: Path | None = None
        self.extracted_subtitle_path: Path | None = None
        self.source_mode_var = tk.StringVar(value="External subtitle file")
        self.source_mode_snapshot = "file"
        self.busy = False
        self.include_original_snapshot = True
        self._build_ui()
        self._source_mode_changed()

    def _build_ui(self):
        header = tk.Frame(self.root, bg="#172b4d", padx=22, pady=18)
        header.pack(fill="x")
        tk.Label(header, text="Movie Word Mate", bg="#172b4d", fg="white",
                 font=("Segoe UI", 21, "bold")).pack(anchor="w")
        tk.Label(header, text="Movie subtitles → Sinhala  |  මුල් භාෂාව + සිංහල", bg="#172b4d",
                 fg="#dbe7f7", font=("Nirmala UI", 10)).pack(anchor="w", pady=(4, 0))

        body = tk.Frame(self.root, bg="#f3f6fb", padx=22, pady=16)
        body.pack(fill="both", expand=True)

        source_box = tk.Frame(body, bg="white", padx=12, pady=9, highlightbackground="#d9e2ef", highlightthickness=1)
        source_box.pack(fill="x", pady=(0, 12))
        tk.Label(source_box, text="Subtitle Source / Subtitle එක ලැබෙන ආකාරය", bg="white", fg="#172b4d",
                 font=("Nirmala UI", 10, "bold")).pack(anchor="w")
        self.source_mode_combo = ttk.Combobox(
            source_box, textvariable=self.source_mode_var, state="readonly",
            values=[
                "External subtitle file",
                "Subtitle track inside the movie",
                "Subtitle text burned into the video (OCR)",
            ],
        )
        self.source_mode_combo.pack(fill="x", pady=(5, 3))
        self.source_mode_combo.bind("<<ComboboxSelected>>", self._source_mode_changed)
        self.source_hint = tk.Label(
            source_box,
            text="External .srt/.ass/.vtt file එකක් තෝරන්න.",
            bg="white", fg="#62748b", font=("Nirmala UI", 9), anchor="w", justify="left"
        )
        self.source_hint.pack(fill="x")

        tk.Label(body, text="1. External Subtitle File (file mode සඳහා පමණි)", bg="#f3f6fb", fg="#172b4d",
                 font=("Nirmala UI", 11, "bold")).pack(anchor="w")
        row1 = tk.Frame(body, bg="#f3f6fb")
        row1.pack(fill="x", pady=(6, 12))
        self.subtitle_label = tk.Label(row1, text="තවම subtitle ගොනුවක් තෝරා නැහැ", bg="white", fg="#52647c",
                                       relief="solid", bd=1, anchor="w", padx=10, pady=10)
        self.subtitle_label.pack(side="left", fill="x", expand=True)
        self.subtitle_button = ttk.Button(row1, text="Browse…", command=self.select_subtitle)
        self.subtitle_button.pack(side="left", padx=(8, 0))

        tk.Label(body, text="2. Movie / Video එක (විකල්පයි)", bg="#f3f6fb", fg="#172b4d",
                 font=("Nirmala UI", 11, "bold")).pack(anchor="w")
        row2 = tk.Frame(body, bg="#f3f6fb")
        row2.pack(fill="x", pady=(6, 12))
        self.video_label = tk.Label(row2, text="Movie එක තෝරා නැහැ", bg="white", fg="#52647c",
                                    relief="solid", bd=1, anchor="w", padx=10, pady=10)
        self.video_label.pack(side="left", fill="x", expand=True)
        self.video_button = ttk.Button(row2, text="Browse…", command=self.select_video)
        self.video_button.pack(side="left", padx=(8, 0))

        option_box = tk.Frame(body, bg="white", padx=12, pady=10, highlightbackground="#d9e2ef", highlightthickness=1)
        option_box.pack(fill="x", pady=(2, 14))
        self.include_original = tk.BooleanVar(value=True)
        ttk.Checkbutton(option_box, text="මුල් subtitle එක ඉහළින් සහ සිංහල පරිවර්තනය ඊට පහළින් පෙන්වන්න",
                        variable=self.include_original).pack(anchor="w")
        self.collect_words = tk.BooleanVar(value=True)
        ttk.Checkbutton(option_box, text="අලුත් English වචන සිංහල තේරුම් සමඟ Vocabulary List එකට Auto Save කරන්න",
                        variable=self.collect_words).pack(anchor="w", pady=(6, 0))
        tk.Label(option_box, text="එකම වචනය නැවත Save නොවේ. Excel වලින් Vocabulary.csv ගොනුව විවෘත කළ හැකියි.",
                 bg="white", fg="#62748b", font=("Nirmala UI", 9)).pack(anchor="w", pady=(5, 0))

        self.translate_button = ttk.Button(body, text="3. සිංහලට පරිවර්තනය කර Subtitle එක සාදන්න",
                                           command=self.start_translation)
        self.translate_button.pack(fill="x", ipady=7)
        self.progress = ttk.Progressbar(body, mode="determinate", maximum=100)
        self.progress.pack(fill="x", pady=(12, 5))
        self.status_var = tk.StringVar(value="සූදානම් — subtitle file එකක් තෝරන්න.")
        tk.Label(body, textvariable=self.status_var, bg="#f3f6fb", fg="#34465e",
                 font=("Nirmala UI", 9), anchor="w", justify="left", wraplength=760).pack(fill="x")

        self.success_frame = tk.Frame(body, bg="#e8f4ec", padx=12, pady=10)
        self.result_var = tk.StringVar(value="")
        tk.Label(self.success_frame, textvariable=self.result_var, bg="#e8f4ec", fg="#155b32",
                 font=("Nirmala UI", 9), justify="left", anchor="w", wraplength=740).pack(fill="x")
        result_buttons = tk.Frame(self.success_frame, bg="#e8f4ec")
        result_buttons.pack(fill="x", pady=(8, 0))
        ttk.Button(result_buttons, text="Output Folder එක විවෘත කරන්න", command=self.open_output_folder).pack(side="left")
        self.vocabulary_button = ttk.Button(result_buttons, text="Vocabulary List එක විවෘත කරන්න", command=self.open_vocabulary_list)
        self.vocabulary_button.pack(side="left", padx=8)
        ttk.Button(result_buttons, text="VLC සමඟ Movie එක බලන්න", command=self.play_with_vlc).pack(side="left")

        note = "සටහන: වෙනම subtitle file, Movie එක ඇතුළේ ඇති text subtitle track, හෝ video රූපයටම පිළිස්සූ English subtitles (OCR) භාවිත කළ හැකියි. OCR scan එකට කාලයක් ගත විය හැකියි. Image-based PGS/DVD subtitle tracks මේ Version එකේ සහාය නොදක්වයි. OCR mode එකේ දැනට English text පමණක් කියවයි. පරිවර්තනයට Internet අවශ්‍යයි."
        tk.Label(body, text=note, bg="#f3f6fb", fg="#718096", font=("Nirmala UI", 8),
                 justify="left", wraplength=760).pack(fill="x", pady=(14, 0))

    def _source_mode_changed(self, _event=None):
        mode_label = self.source_mode_var.get()
        if mode_label == "External subtitle file":
            self.subtitle_button.configure(state="normal")
            self.source_hint.configure(text="වෙනම .srt/.ass/.ssa/.vtt file එකක් තෝරන්න. Movie file එකත් අවශ්‍ය නම් තෝරන්න.")
        elif mode_label == "Subtitle track inside the movie":
            self.subtitle_button.configure(state="disabled")
            self.source_hint.configure(text="Movie එක ඇතුළේ ඇති text subtitle track එක FFmpeg මඟින් extract කරයි. English track එකක් තිබේ නම් එය ප්‍රමුඛව තෝරයි.")
        else:
            self.subtitle_button.configure(state="disabled")
            self.source_hint.configure(text="Video frames වල පහළ subtitle ප්‍රදේශය OCR මඟින් scan කර timestamp සහිත subtitle එකක් සාදයි. දැනට English OCR පමණි.")

    def select_subtitle(self):
        path = filedialog.askopenfilename(
            title="Subtitle file එක තෝරන්න",
            filetypes=[("Subtitle files", "*.srt *.ass *.ssa *.vtt"), ("All files", "*.*")]
        )
        if path:
            self.subtitle_path = Path(path)
            self.subtitle_label.configure(text=str(self.subtitle_path))
            self.success_frame.pack_forget()

    def select_video(self):
        path = filedialog.askopenfilename(
            title="Movie / Video file එක තෝරන්න",
            filetypes=[("Video files", "*.mp4 *.mkv *.avi *.mov *.wmv *.webm *.m4v"), ("All files", "*.*")]
        )
        if path:
            self.video_path = Path(path)
            self.video_label.configure(text=str(self.video_path))

    def start_translation(self):
        if self.busy:
            return
        selected_mode = self.source_mode_var.get()
        mode_map = {
            "External subtitle file": "file",
            "Subtitle track inside the movie": "embedded",
            "Subtitle text burned into the video (OCR)": "ocr",
        }
        mode = mode_map.get(selected_mode, "file")
        if mode == "file":
            if not self.subtitle_path or not self.subtitle_path.exists():
                messagebox.showinfo(APP_NAME, "මුලින් external subtitle file එක තෝරන්න.")
                return
        else:
            if not self.video_path or not self.video_path.exists():
                messagebox.showinfo(APP_NAME, "මෙම mode එකට Movie / Video file එකක් තෝරන්න.")
                return
        self.source_mode_snapshot = mode
        self.extracted_subtitle_path = None
        self.busy = True
        self.translate_button.configure(state="disabled")
        self.subtitle_button.configure(state="disabled")
        self.video_button.configure(state="disabled")
        self.source_mode_combo.configure(state="disabled")
        self.success_frame.pack_forget()
        self.include_original_snapshot = bool(self.include_original.get())
        self.collect_words_snapshot = bool(self.collect_words.get())
        self.progress.configure(value=0)
        if mode == "file":
            self.status_var.set("Subtitle file එක කියවමින්…")
        elif mode == "embedded":
            self.status_var.set("Movie එකේ ඇතුළත් subtitle track එක සොයමින්…")
        else:
            self.status_var.set("Video එකේ subtitle අකුරු OCR මඟින් scan කිරීමට සූදානම්…")
        worker = threading.Thread(target=self._translation_worker, daemon=True)
        worker.start()

    def _translation_worker(self):
        try:
            from deep_translator import GoogleTranslator
            source_description = ""
            if self.source_mode_snapshot == "file":
                source_path = self.subtitle_path
                if source_path is None:
                    raise ValueError("Subtitle file එක තෝරා නැහැ.")
                cues = parse_subtitle(source_path)
                output_base = source_path.with_suffix("")
                source_name = source_path.name
            elif self.source_mode_snapshot == "embedded":
                source_path = self.video_path
                if source_path is None:
                    raise ValueError("Movie file එක තෝරා නැහැ.")
                self.root.after(0, lambda: self.status_var.set("Movie එකේ subtitle tracks පරීක්ෂා කරමින්…"))
                cues, source_description = extract_embedded_subtitle_cues(source_path)
                output_base = source_path.with_suffix("")
                source_name = source_path.name
                self.extracted_subtitle_path = Path(str(output_base) + "_Extracted_Original.srt")
                write_plain_srt(self.extracted_subtitle_path, cues)
            else:
                source_path = self.video_path
                if source_path is None:
                    raise ValueError("Movie file එක තෝරා නැහැ.")
                def scan_progress(value, message):
                    self.root.after(0, lambda p=value, m=message: self._update_progress(p, m))
                cues = extract_burned_in_subtitle_cues(
                    source_path, progress_callback=scan_progress, sample_fps=2
                )
                output_base = source_path.with_suffix("")
                source_name = source_path.name
                self.extracted_subtitle_path = Path(str(output_base) + "_OCR_Extracted.srt")
                write_plain_srt(self.extracted_subtitle_path, cues)

            unique_texts = list(dict.fromkeys(c.text for c in cues if c.text.strip()))
            translator = GoogleTranslator(source="auto", target="si")
            cache: dict[str, str] = {}
            failures: list[str] = []
            total = len(unique_texts)
            mode_prefix = (
                "OCR subtitle" if self.source_mode_snapshot == "ocr"
                else "Embedded subtitle" if self.source_mode_snapshot == "embedded"
                else "Subtitle"
            )
            if source_description:
                mode_prefix += f" ({source_description})"
            self.root.after(0, lambda: self.status_var.set(
                f"{mode_prefix}: පේළි {len(cues)}ක් හමු වුණා. වෙනස් වාක්‍ය {total}ක් පරිවර්තනය කරනවා…"
            ))
            for index, text_value in enumerate(unique_texts, start=1):
                translated = ""
                for attempt in range(3):
                    try:
                        translated = translator.translate(text_value) or ""
                        if translated.strip():
                            break
                    except Exception:
                        time.sleep(0.8 * (attempt + 1))
                cache[text_value] = translated.strip()
                if not translated.strip():
                    failures.append(text_value)
                pct = int(index * (65 if self.collect_words_snapshot else 100) / max(1, total))
                self.root.after(0, lambda p=pct, i=index, n=total: self._update_progress(
                    p, f"Subtitle පරිවර්තනය… {i}/{n}"
                ))
                time.sleep(0.10)

            translations = [cache.get(c.text, "") for c in cues]
            ass_path = Path(str(output_base) + "_Sinhala_Bilingual.ass")
            srt_path = Path(str(output_base) + "_Sinhala_Bilingual.srt")
            write_bilingual_ass(ass_path, cues, translations, self.include_original_snapshot)
            write_bilingual_srt(srt_path, cues, translations, self.include_original_snapshot)
            if failures:
                fail_path = Path(str(output_base) + "_translation_check.txt")
                fail_path.write_text("\n".join(failures), encoding="utf-8-sig")
            self.output_ass = ass_path

            vocabulary_path = None
            vocabulary_found = vocabulary_added = vocabulary_failed = 0
            vocabulary_message = ""
            if self.collect_words_snapshot:
                if is_english_subtitle(cues):
                    words = extract_english_vocabulary(cues)
                    vocabulary_found = len(words)
                    vocabulary_path = vocabulary_file_path()
                    rows, known_words = load_vocabulary(vocabulary_path)
                    new_words = [(key, item) for key, item in words.items() if key not in known_words]
                    word_translator = GoogleTranslator(source="en", target="si")
                    # Batch requests keep the process practical for long subtitle files.
                    translated_words: list[str] = []
                    word_values = [item[0] for item in new_words]
                    for batch_start in range(0, len(word_values), 25):
                        batch = word_values[batch_start:batch_start + 25]
                        batch_result: list[str] = []
                        for attempt in range(3):
                            try:
                                result = word_translator.translate_batch(batch)
                                if isinstance(result, list) and len(result) == len(batch):
                                    batch_result = [(value or "").strip() for value in result]
                                    break
                            except Exception:
                                time.sleep(0.8 * (attempt + 1))
                        if len(batch_result) != len(batch):
                            batch_result = []
                            for word in batch:
                                meaning = ""
                                for attempt in range(2):
                                    try:
                                        meaning = (word_translator.translate(word) or "").strip()
                                        if meaning:
                                            break
                                    except Exception:
                                        time.sleep(0.5 * (attempt + 1))
                                batch_result.append(meaning)
                        translated_words.extend(batch_result)

                    for index, ((key, (word, example)), meaning) in enumerate(
                        zip(new_words, translated_words), start=1
                    ):
                        if meaning:
                            rows.append({
                                "English Word": word,
                                "Sinhala Meaning": meaning,
                                "Example Sentence": example,
                                "Subtitle File": source_name,
                                "Saved On": time.strftime("%Y-%m-%d %H:%M:%S"),
                            })
                            known_words.add(key)
                            vocabulary_added += 1
                        else:
                            vocabulary_failed += 1
                        pct = 65 + int(index * 35 / max(1, len(new_words)))
                        self.root.after(0, lambda p=pct, i=index, n=len(new_words): self._update_progress(
                            p, f"Vocabulary වචන පරිවර්තනය… {i}/{n}"
                        ))
                    save_vocabulary(vocabulary_path, rows)
                else:
                    vocabulary_message = "මෙම subtitle එක English නොවන බව හඳුනාගත් නිසා English Vocabulary Auto Save මඟ හැරියා."

            self.vocabulary_path = vocabulary_path
            self.root.after(0, lambda: self._finished(
                ass_path, srt_path, len(cues), len(failures),
                vocabulary_path, vocabulary_found, vocabulary_added, vocabulary_failed,
                vocabulary_message
            ))
        except Exception as exc:
            self.root.after(0, lambda message=str(exc): self._failed(message))

    def _update_progress(self, value: int, message: str):
        self.progress.configure(value=value)
        self.status_var.set(message)

    def _finished(self, ass_path: Path, srt_path: Path, total: int, failed: int,
                  vocabulary_path: Path | None, vocabulary_found: int,
                  vocabulary_added: int, vocabulary_failed: int, vocabulary_message: str):
        self.busy = False
        self._set_buttons(True)
        self.progress.configure(value=100)
        self.status_var.set("පරිවර්තනය සහ Vocabulary Auto Save අවසන්.")
        text = (
            f"Bilingual subtitle files:\n{ass_path.name}\n{srt_path.name}\n"
            f"Subtitle පේළි: {total}  |  Subtitle translation errors: {failed}"
        )
        if self.extracted_subtitle_path:
            text += f"\nExtracted original subtitle: {self.extracted_subtitle_path}"
        if vocabulary_path:
            text += (
                f"\nහඳුනාගත් වෙනස් English වචන: {vocabulary_found}"
                f"  |  අලුතින් Save කළ වචන: {vocabulary_added}"
                f"  |  Translation errors: {vocabulary_failed}"
                f"\nVocabulary List: {vocabulary_path}"
            )
        elif vocabulary_message:
            text += "\n" + vocabulary_message
        if failed:
            text += "\nSubtitle පරිවර්තනය අසාර්ථක වූ පේළි සඳහා _translation_check.txt ගොනුවක් ඇත."
        self.result_var.set(text)
        self.success_frame.pack(fill="x", pady=(12, 0))

    def open_vocabulary_list(self):
        if self.vocabulary_path and self.vocabulary_path.exists():
            try:
                os.startfile(str(self.vocabulary_path))
            except Exception as exc:
                messagebox.showerror(APP_NAME, f"Vocabulary List එක විවෘත කළ නොහැකි වුණා:\n{exc}")
        else:
            messagebox.showinfo(APP_NAME, "Vocabulary List එක තවම සාදා නැහැ. මුලින් Auto Save සමඟ පරිවර්තනය කරන්න.")

    def _failed(self, message: str):
        self.busy = False
        self._set_buttons(True)
        self.status_var.set("දෝෂයක් ඇති වුණා.")
        messagebox.showerror(APP_NAME, "Subtitle එක පරිවර්තනය කළ නොහැකි වුණා.\n\n" + message[:1200])

    def _set_buttons(self, enabled: bool):
        state = "normal" if enabled else "disabled"
        self.translate_button.configure(state=state)
        self.video_button.configure(state=state)
        if enabled:
            self.source_mode_combo.configure(state="readonly")
            self._source_mode_changed()
        else:
            self.source_mode_combo.configure(state="disabled")
            self.subtitle_button.configure(state="disabled")

    def open_output_folder(self):
        if self.output_ass and self.output_ass.exists():
            os.startfile(str(self.output_ass.parent))

    def _find_vlc(self) -> str | None:
        candidates = [
            shutil.which("vlc"),
            os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "VideoLAN", "VLC", "vlc.exe"),
            os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "VideoLAN", "VLC", "vlc.exe"),
        ]
        return next((str(p) for p in candidates if p and Path(p).exists()), None)

    def play_with_vlc(self):
        if not self.video_path or not self.video_path.exists():
            messagebox.showinfo(APP_NAME, "මුලින් Movie / Video file එක තෝරන්න.")
            return
        if not self.output_ass or not self.output_ass.exists():
            messagebox.showinfo(APP_NAME, "මුලින් subtitle එක පරිවර්තනය කරන්න.")
            return
        vlc = self._find_vlc()
        if not vlc:
            messagebox.showinfo(
                APP_NAME,
                "VLC Player එක හමු වුණේ නැහැ. VLC ස්ථාපනය කරලා නැවත උත්සාහ කරන්න.\n"
                "නැත්නම් Movie එක VLC වලින් විවෘත කර Subtitle → Add Subtitle File මඟින් "
                "_Sinhala_Bilingual.ass ගොනුව තෝරන්න."
            )
            return
        try:
            subprocess.Popen([vlc, str(self.video_path), f"--sub-file={self.output_ass}"])
        except Exception as exc:
            messagebox.showerror(APP_NAME, f"VLC විවෘත කළ නොහැකි වුණා:\n{exc}")


def main():
    root = tk.Tk()
    MovieWordMateApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
