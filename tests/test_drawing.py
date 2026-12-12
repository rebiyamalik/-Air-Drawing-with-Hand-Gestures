import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

import cv2
import numpy as np

from src import main as studio


def hand_with_fingers(raised, upside_down=False):
    points = [SimpleNamespace(x=0.5, y=0.5) for _ in range(21)]
    points[0].y = 0.7
    for is_up, tip, pip in zip(raised, (8, 12, 16, 20), (6, 10, 14, 18)):
        points[tip].y = 0.4 if is_up else 0.55
    if upside_down:
        for point in points:
            point.y = 1.0 - point.y
    return SimpleNamespace(landmark=points)


class DrawingTests(unittest.TestCase):
    def setUp(self):
        self.drawing = studio.Drawing()

    def test_gestures_follow_the_palm_when_rotated(self):
        for fingers, expected in studio.GESTURES.items():
            for upside_down in (False, True):
                with self.subTest(fingers=fingers, upside_down=upside_down):
                    hand = hand_with_fingers(fingers, upside_down)
                    self.assertEqual(studio.hand_input(hand, 800, 540)[0], expected)
        pose = hand_with_fingers((False, True, False, False))
        self.assertEqual(studio.hand_input(pose, 800, 540)[0], "Pause")

    def test_reposition_does_not_connect_strokes_or_erase_between_tools(self):
        self.drawing.update("Draw", (10, 20), 1.0, webcam=False)
        self.drawing.update("Move", (70, 20), 1.1, webcam=False)
        self.drawing.update("Draw", (130, 20), 1.2, webcam=False)
        self.assertEqual(self.drawing.opacity[20, 10], 255)
        self.assertEqual(self.drawing.opacity[20, 70], 0)
        self.assertEqual(self.drawing.opacity[20, 130], 255)

        self.drawing.update("Draw", (190, 20), 1.3, webcam=False)
        self.drawing.update("Erase", (70, 20), 1.4, webcam=False)
        self.assertEqual(self.drawing.opacity[20, 130], 255)

    def test_erase_reveals_the_underlying_image(self):
        camera = np.full_like(self.drawing.ink, (125, 105, 80))
        self.drawing.update("Draw", (50, 50), 1.0, webcam=False)
        self.assertTupleEqual(tuple(self.drawing.render(camera)[50, 50]), studio.INKS[0][1])
        self.drawing.update("Erase", (50, 50), 1.1, webcam=False)
        np.testing.assert_array_equal(self.drawing.render(camera), camera)

    def test_clear_requires_one_continuous_hold(self):
        self.drawing.update("Draw", (50, 50), 1.0, webcam=False)
        self.drawing.update("Clear", (50, 50), 2.0, webcam=True)
        self.drawing.update("Clear", (50, 50), 3.3, webcam=True)
        self.drawing.update("No hand", None, 3.4, webcam=True)
        self.drawing.update("Clear", (50, 50), 3.5, webcam=True)
        self.drawing.update("Clear", (50, 50), 4.8, webcam=True)
        self.assertTrue(self.drawing.opacity.any())
        self.drawing.update("Clear", (50, 50), 5.0, webcam=True)
        self.assertFalse(self.drawing.opacity.any())
        self.drawing.update("Clear", (50, 50), 5.4, webcam=True)
        self.assertAlmostEqual(self.drawing.notice_until, 8.0)

    def test_webcam_action_ignores_a_brief_false_detection(self):
        self.drawing.update("Draw", (50, 50), 1.0, webcam=True)
        self.drawing.update("No hand", None, 1.05, webcam=True)
        self.assertFalse(self.drawing.opacity.any())

    def test_png_saves_only_the_artwork(self):
        self.drawing.update("Draw", (50, 50), 1.0, webcam=False)
        with TemporaryDirectory() as directory, patch.object(studio, "OUTPUT_DIR", Path(directory)):
            self.drawing.save(1.1)
            self.drawing.save(1.2)
            files = list(Path(directory).glob("*.png"))
            self.assertEqual(len(files), 2)
            for file in files:
                np.testing.assert_array_equal(cv2.imread(str(file)), self.drawing.render())


if __name__ == "__main__":
    unittest.main()
