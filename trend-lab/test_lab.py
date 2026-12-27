import unittest
import lab


class LabTests(unittest.TestCase):
    def test_load(self):
        self.assertEqual(lab.score([5, 4, 3, 2], [0, 1, 2, 2]), 5)
        for bad in ([0], [0, 3]):
            with self.assertRaises(ValueError):
                lab.score([1, 2], bad)

    def test_counts(self):
        self.assertEqual(lab.confusion([1, 1, 0, 0], [1, 0, 1, 0]),
                         dict(TP=1, FN=1, FP=1, TN=1))
        with self.assertRaises(ValueError):
            lab.confusion([True], [])

    def test_pixels(self):
        f = lab.original(0)
        broken = bytes([f[0] ^ 1]) + f[1:]
        self.assertEqual(lab.frame_diff([f, f], [f, broken]), [1])
        with self.assertRaises(ValueError):
            lab.frame_diff([f], [])
        with self.assertRaises(ValueError):
            lab.frame_diff([f], [f[:-1]])

    def test_edges(self):
        for t in range(96):
            self.assertEqual(lab.original(t), lab.compact(t))
