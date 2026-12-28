# Movie Word Mate v2.2

Windows app to create Sinhala bilingual subtitles and automatically collect English vocabulary from subtitle text.

## Subtitle input modes

1. **External subtitle file** — choose an SRT, ASS, SSA or VTT file.
2. **Subtitle track inside the movie** — select the video file; the app probes its streams with FFmpeg, prefers an English text subtitle track, extracts it, and saves the original text/timing as `_Extracted_Original.srt`.
3. **Subtitle text burned into the video (OCR)** — select the video file; Tesseract OCR samples frames in the lower part of the picture, joins repeated detections into timed subtitle cues, and saves them as `_OCR_Extracted.srt`.

All three modes continue through the same Sinhala translation and vocabulary workflow. The app also writes `_Sinhala_Bilingual.ass` and `_Sinhala_Bilingual.srt`.

## Automatic vocabulary

For English subtitle tracks, the app extracts distinct words, skips many common function words, translates new words to Sinhala in batches, records the first subtitle sentence as context, and saves a cumulative list to:

`Documents\MovieWordMate\Vocabulary.csv`

The CSV can be opened in Excel. Existing translated words are not saved again.

## Install and use

1. Download and run `MovieWordMate-Setup-v2.2.exe`.
2. Choose one of the three Subtitle Source modes.
3. In external-file mode select the subtitle file; in the embedded/OCR modes select the movie file.
4. Keep bilingual subtitles and vocabulary auto-save enabled as needed.
5. Click Translate.
6. Open the generated bilingual subtitle in VLC, or use the VLC button.
7. Open Vocabulary List to review saved words.

## Important limits

- **Embedded text tracks** such as SubRip/SRT, ASS/SSA and MOV_TEXT can be extracted. English tracks are preferred when track language metadata exists.
- **Image-based subtitle tracks** such as PGS/DVD bitmap subtitles are not extracted in this build. They are different from text tracks and need image-subtitle-specific handling.
- OCR is currently for **English captions visibly burned into the video picture**, not any arbitrary subtitle language. OCR samples the lower part of the frame at about one frame per second, so it may miss brief captions, text positioned elsewhere, stylized fonts or low-contrast/low-resolution text. Review the generated `_OCR_Extracted.srt` before relying on it.
- OCR timestamps are estimates based on sampled frames, not exact original subtitle timings.
- Translation requires internet access. Subtitle text and vocabulary words are sent to Google Translate via deep-translator.
- Names, idioms, slang and short ambiguous words may be translated imperfectly.
- VLC is optional. Without it, add the generated ASS file using the media player's subtitle menu.
- The Windows installer is unsigned; SmartScreen may warn that the publisher is unknown.

## Build

GitHub Actions builds a self-contained Windows x64 EXE and Inno Setup installer. It bundles FFmpeg and Tesseract with English OCR language data, so the user does not need to install Python, FFmpeg or Tesseract separately.
