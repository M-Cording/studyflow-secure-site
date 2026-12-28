# Movie Word Mate v2.1

A Windows desktop app that creates Sinhala bilingual subtitles and automatically builds an English–Sinhala vocabulary list from English subtitle tracks.

## Main features

- Reads subtitle files: SRT, ASS, SSA and VTT.
- Automatically detects the subtitle's source language and translates complete subtitle lines into Sinhala.
- Creates a styled ASS file with the original line in larger white text and the Sinhala translation below it in smaller yellow text.
- Creates a bilingual SRT file as a compatibility alternative.
- Optional **Auto Collect English Words** setting (enabled by default):
  - Detects whether the subtitle track is English before collecting vocabulary.
  - Extracts distinct English words from the subtitle lines.
  - Skips common short/function words to keep the list useful for learning.
  - Translates new words into Sinhala automatically.
  - Saves the English word, Sinhala meaning, first subtitle context, source subtitle filename and saved date.
  - Prevents duplicate entries across different movies.
- Provides a button to open the saved vocabulary CSV.
- Can launch the selected video in VLC with the generated ASS subtitle, if VLC is installed.

## Vocabulary location

The cumulative list is saved to:

`Documents\MovieWordMate\Vocabulary.csv`

It is a UTF-8 CSV file and can be opened in Microsoft Excel. The same list is used on later runs, so already translated words are not added a second time. If the Documents folder is unavailable, the app uses the user's home folder.

## How to use

1. Run Movie Word Mate.
2. Select an SRT, ASS, SSA or VTT subtitle file.
3. Optionally select the matching movie/video file.
4. Keep **Show original subtitle above Sinhala** enabled to get two-line subtitles.
5. Keep **Auto Collect English Words** enabled to collect vocabulary.
6. Click **Translate to Sinhala and Create Subtitle**.
7. Use the generated `_Sinhala_Bilingual.ass` file in VLC, or use the app's VLC button.
8. Click **Open Vocabulary List** to view the word list in Excel.

## Important limitations

- This version works from subtitle files. It does not yet read subtitles burned into video frames or captions that only appear inside streaming players. Live on-screen OCR is a separate feature.
- Translation uses Google Translate through the `deep-translator` library and requires internet access. Subtitle text and vocabulary words are sent to that translation service.
- Automatic language detection is useful but not infallible, especially with short tracks, mixed-language dialogue, names and lyrics.
- Vocabulary extraction currently runs only for English subtitle tracks. A non-English subtitle is still translated to Sinhala, but its words are not added to the English word list.
- Common words such as articles, pronouns and frequent auxiliaries are omitted from vocabulary collection. The list is intended for learning less-common words, not a complete transcript dictionary.
- Single-word translations can be ambiguous. The first subtitle line where the word appeared is saved as context so the meaning can be reviewed.
- VLC is optional. Without it, open VLC manually and add the generated ASS subtitle file.
- MovieWordMate-Setup.exe is unsigned; Windows SmartScreen may show a warning for an unfamiliar publisher.

## Build a Windows installer

The GitHub Actions workflow builds:
- `MovieWordMate.exe` — standalone app, no separate Python installation needed.
- `MovieWordMate-Setup.exe` — Windows installer.

It uses Python 3.12 x64, PyInstaller and Inno Setup.

## Local development

- Windows 10/11, 64-bit
- Python 3.12, 64-bit
- `python -m pip install -r requirements.txt`
- `python movie_word_mate.py`
