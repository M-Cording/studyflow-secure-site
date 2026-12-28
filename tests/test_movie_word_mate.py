import csv
import tempfile
import unittest
from pathlib import Path

import movie_word_mate as app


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

    def test_extract_unique_words_and_skip_common_words(self):
        cues = [
            app.Cue(0, 2, "The mysterious stranger is here."),
            app.Cue(2, 4, "That stranger seems mysterious."),
        ]
        words = app.extract_english_vocabulary(cues)
        self.assertIn("mysterious", words)
        self.assertIn("stranger", words)
        self.assertNotIn("the", words)
        self.assertEqual(len(words), 2)

    def test_bilingual_subtitle_outputs(self):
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
            "Subtitle File": "movie.srt",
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
