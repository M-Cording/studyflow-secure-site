# Movie Word Mate v2.0

Windows desktop utility for making bilingual subtitles.

## What it does
- Accepts subtitle files in SRT, ASS, SSA and VTT formats.
- Uses automatic source-language detection and translates unique subtitle lines into Sinhala.
- Creates a styled ASS output with the original line above a smaller Sinhala line.
- Also creates an SRT output for broad player compatibility.
- Can open the selected video in VLC with the generated ASS subtitle (if VLC is installed).

## Build a Windows installer
The GitHub Actions workflow builds the Windows application. It creates:
- `MovieWordMate.exe` (standalone app)
- `MovieWordMate-Setup.exe` (Windows installer)

## Use
1. Choose a subtitle file.
2. Optionally choose its movie/video file.
3. Keep the bilingual checkbox selected to show original text above Sinhala.
4. Click the translate button.
5. Use the output ASS file in VLC, or click the VLC button inside the app.

## Important limitations
- This version translates subtitle files. It does not yet OCR subtitles burned into video frames or read captions shown only inside streaming players.
- Translation requires internet access. Subtitle lines are sent to Google Translate through the deep-translator library.
- Automatic language detection depends on the translator supporting the subtitle's source language.
- Machine translation may be inaccurate for idioms, names, slang and context-specific dialogue.
- VLC is optional; without it, load the generated ASS file manually from the player's subtitle menu.

## Requirements for local development
- Windows 10/11, 64-bit
- Python 3.12, 64-bit
- Install dependencies with `python -m pip install -r requirements.txt`
- Install PyInstaller and Inno Setup to build the EXE and installer manually.
