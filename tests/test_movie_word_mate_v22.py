import tempfile
import unittest
from pathlib import Path

import movie_word_mate_v22_setup as app


class SubtitleParsingTests(unittest.TestCase):
    def test_parse_srt(self):
        raw = """1
00:00:01,000 --> 00:00:03,500
I will never give up.

2
00:00:04,000 --> 00:00:06,000
This is extraordinary.
"""
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "sample.srt"
            path.write_text(raw, encoding="utf-8")
            cues = app.parse_subtitle(path)
        self.assertEqual(len(cues), 2)
        self.assertEqual(cues[0].text, "I will never give up.")
        self.assertAlmostEqual(cues[1].start, 4.0)

    def test_parse_embedded_streams_and_prefer_english(self):
        output = """
  Stream #0:0: Video: h264 (High)
  Stream #0:1(fra): Subtitle: subrip (default)
  Stream #0:2(eng): Subtitle: subrip
  Stream #0:3: Audio: aac
"""
        tracks = app.parse_embedded_subtitle_tracks(output)
        self.assertEqual(len(tracks), 2)
        selected = app.choose_text_subtitle_track(tracks)
        self.assertEqual(selected["stream_index"], 2)
        self.assertEqual(selected["language"], "eng")

    def test_embedded_image_subtitle_is_reported_not_misread_as_text(self):
        tracks = [
            {"stream_index": 2, "language": "eng", "codec": "hdmv_pgs_subtitle"}
        ]
        with self.assertRaises(ValueError):
            app.choose_text_subtitle_track(tracks)

    def test_extract_unique_vocabulary(self):
        cues = [
            app.Cue(0, 2, "The mysterious stranger is here."),
            app.Cue(2, 4, "That stranger seems mysterious."),
        ]
        words = app.extract_english_vocabulary(cues)
        self.assertIn("mysterious", words)
        self.assertIn("stranger", words)
        self.assertNotIn("the", words)
        self.assertNotIn("seems", words)
        self.assertEqual(len(words), 2)

    def test_english_and_non_english_track_detection(self):
        english = [
            app.Cue(0, 5, "I cannot believe you came back. We have been waiting for you all this time."),
            app.Cue(5, 10, "Please tell me what happened, because everyone deserves to know the truth."),
        ]
        spanish = [
            app.Cue(0, 5, "No puedo creer que hayas vuelto. Hemos estado esperándote todo este tiempo."),
            app.Cue(5, 10, "Por favor dime qué pasó, porque todos merecen conocer la verdad."),
        ]
        self.assertTrue(app.is_english_subtitle(english))
        self.assertFalse(app.is_english_subtitle(spanish))

    def test_normalize_ocr_text(self):
        self.assertEqual(app.normalize_ocr_text("  THAT   WAS   extraordinary!  "), "THAT WAS extraordinary!")
        self.assertEqual(app.normalize_ocr_text("..."), "")

    def test_write_extracted_subtitle_srt(self):
        cues = [
            app.Cue(0.5, 2.0, "A mysterious stranger arrived."),
            app.Cue(2.5, 4.0, "Who are you?"),
        ]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "extracted.srt"
            app.write_plain_srt(path, cues)
            text = path.read_text(encoding="utf-8-sig")
        self.assertIn("00:00:00,500 --> 00:00:02,000", text)
        self.assertIn("A mysterious stranger arrived.", text)

    def test_bilingual_subtitle_output(self):
        cues = [app.Cue(0, 2, "Good morning.")]
        translations = ["සුභ උදෑසනක්."]
        with tempfile.TemporaryDirectory() as folder:
            ass_path = Path(folder) / "sample.ass"
            srt_path = Path(folder) / "sample.srt"
            app.write_bilingual_ass(ass_path, cues, translations, True)
            app.write_bilingual_srt(srt_path, cues, translations, True)
            ass_text = ass_path.read_text(encoding="utf-8-sig")
            srt_text = srt_path.read_text(encoding="utf-8-sig")
        self.assertIn("Good morning.", ass_text)
        self.assertIn("සුභ උදෑසනක්.", ass_text)
        self.assertIn("Good morning.", srt_text)
        self.assertIn("සුභ උදෑසනක්.", srt_text)

    def test_vocabulary_csv_round_trip(self):
        row = {
            "English Word": "mysterious",
            "Sinhala Meaning": "අද්භූත",
            "Example Sentence": "A mysterious stranger arrived.",
            "Subtitle File": "movie.mkv",
            "Saved On": "2026-12-28 12:00:00",
        }
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Vocabulary.csv"
            app.save_vocabulary(path, [row])
            rows, known = app.load_vocabulary(path)
        self.assertEqual(len(rows), 1)
        self.assertIn("mysterious", known)
        self.assertEqual(rows[0]["Sinhala Meaning"], "අද්භූත")


if __name__ == "__main__":
    unittest.main()
