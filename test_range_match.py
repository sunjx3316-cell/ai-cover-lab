import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf

from range_match import profile, choose_shift, key_shift, shift_stereo, adjust_formants, training_profile


class RangeMatch(unittest.TestCase):
    def test_voiced_only(self):
        self.assertIsNone(profile([0, np.nan, 10, 1600] * 300))
        self.assertIsNone(profile([180] * 20))
        self.assertEqual(profile([0, 220, np.nan] * 150), [220] * 4)

    def test_range_direction_and_peak_protection(self):
        high = [215, 402, 655, 767]
        low = [110, 200, 330, 380]
        self.assertEqual(choose_shift(low, high), 12)
        self.assertEqual(choose_shift(high, low), -12)
        self.assertEqual(choose_shift([246, 335, 460, 520], high), 0)
        self.assertTrue(0 < choose_shift([120, 200, 470, 520], high) < 10)
        self.assertEqual(choose_shift([100, 175, 650, 1010], high), 0)
        self.assertEqual(choose_shift(None, high), 0)
        self.assertEqual(choose_shift(low, None), 0)

    def test_training_features(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            self.assertIsNone(training_profile(folder))
            np.save(folder / 'a.npy', np.full(300, 185.0))
            self.assertEqual(training_profile(folder), [185] * 4)
            np.save(folder / 'b.npy', np.full(300, 330.0))
            self.assertGreater(training_profile(folder)[1], 200)

    def test_key_and_octaves(self):
        for n in range(-12, 13):
            self.assertEqual((n-key_shift(n)) % 12, 0)
            self.assertLessEqual(abs(key_shift(n)), 6)
        self.assertEqual(key_shift(12), 0)
        self.assertEqual(key_shift(5), 5)
        self.assertEqual(key_shift(-7), 5)

    def test_stereo_pitch_and_timing(self):
        sr = 44100
        t = np.arange(2*sr)/sr
        x = np.column_stack([np.sin(2*np.pi*f*t) for f in (180, 350)]).astype('float32')
        for n in [-5, 5]:
            y = shift_stereo(x, sr, n)
            self.assertEqual(x.shape, y.shape)
            for channel, freq in enumerate((180, 350)):
                actual = np.abs(np.fft.rfft(y[sr//2:sr+sr//2, channel])).argmax()
                self.assertAlmostEqual(actual, freq*2**(n/12), delta=2)
            impulses = np.zeros_like(x)
            impulses[[10000, 72000]] = 1
            out = shift_stereo(impulses, sr, n)
            for i in [10000, 72000]:
                self.assertLess(abs(np.argmax(abs(out[i-1000:i+1000, 0]))-1000), 220)
        self.assertIs(shift_stereo(x, sr, 0), x)

    def test_formants_keep_fundamental(self):
        sr = 16000
        t = np.arange(sr*2)/sr
        x = np.sin(2*np.pi*190*t).astype('float32')
        for n in [-1, 1]:
            y = adjust_formants(x, sr, n)
            self.assertEqual(y.shape, x.shape)
            self.assertTrue(np.isfinite(y).all())
            self.assertEqual(np.argmax(abs(np.fft.rfft(y))), 380)
        self.assertFalse(adjust_formants(x*0, sr, 1).any())

    def test_mix_retains_lead_and_transposes_both_stems(self):
        from audio_workflow import mix
        sr = 44100
        t = np.arange(sr*2)/sr
        with TemporaryDirectory() as tmp:
            files = [Path(tmp)/name for name in ('v.wav', 'i.wav', 'b.wav', 'mix.wav')]
            for path, freq in zip(files, [290, 160, 410]):
                sf.write(path, 0.1*np.sin(2*np.pi*freq*t), sr)
            for semitones in (5, -5, 0):
                mix(*files, 0, 0, semitones)
                result, rate = sf.read(files[3])
                self.assertEqual((rate, result.shape), (sr, (sr*2, 2)))
                spectrum = abs(np.fft.rfft(result[sr//2:sr+sr//2, 0]))
                for expected in (290, 160*2**(semitones/12), 410*2**(semitones/12)):
                    k = round(expected)
                    self.assertGreater(spectrum[k-2:k+3].max(), 500)
            mix(*files, 0, -48, 5)
            self.assertLess(np.abs(np.fft.rfft(sf.read(files[3])[0][:, 0]))[1090:1100].max(), 40)
