# Movie Word Mate v2.1

A Windows desktop app that creates Sinhala bilingual subtitles and automatically builds an English–Sinhala vocabulary list from English subtitle tracks.

## Features
- Accepts SRT, ASS, SSA and VTT subtitles.
- Detects the subtitle language and translates complete subtitle lines into Sinhala.
- Creates a styled ASS with original text above a smaller Sinhala line, plus a bilingual SRT.
- Optional English vocabulary auto-collection (enabled by default): detects unique English words, skips common words, translates new terms to Sinhala, and stores first subtitle context.
- Prevents the same vocabulary word from being saved more than once across movies.
- Saves a cumulative CSV at `Documents\MovieWordMate\Vocabulary.csv`, which opens in Excel.
- Can launch a selected video in VLC with the generated ASS subtitles.

## Use
1. Choose an SRT, ASS, SSA or VTT subtitle file.
2. Optionally select its matching movie/video.
3. Leave the bilingual option enabled to show original text above Sinhala.
4. Leave Auto Collect English Words enabled to build the vocabulary list.
5. Click Translate.
6. Use the generated ASS file in VLC, or use the app's VLC launch button.
7. Click Open Vocabulary List to view the CSV in Excel.

## Limitations
- Works from subtitle files; it does not yet OCR burned-in subtitles or captions that only appear inside streaming players.
- Translation requires internet and uses Google Translate via deep-translator. Text and words are sent to this translation provider.
- English word extraction only runs for tracks detected as English. Other source languages are still translated as full subtitle lines.
- Common words are intentionally omitted; names, slang and context-dependent words may still need review.
- Single-word meanings can be ambiguous; the app records the first subtitle context for review.
- VLC is optional.
- The Windows installer is unsigned and Windows may show a SmartScreen warning for an unfamiliar publisher.

## Build
GitHub Actions builds a standalone `MovieWordMate.exe` and a Windows installer `MovieWordMate-Setup.exe` using Python 3.12 x64, PyInstaller and Inno Setup.
