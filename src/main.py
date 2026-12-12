"""Draw with a webcam or mouse in a local OpenCV window."""

import argparse
import os
import sys
from contextlib import ExitStack
from datetime import datetime
from pathlib import Path
from time import monotonic

import cv2
import numpy as np

TITLE = "Air Drawing Studio"
WIDTH, HEIGHT, SIDEBAR = 800, 540, 300
INKS = (
    ("Blue", (239, 106, 37)),
    ("Green", (113, 157, 0)),
    ("Red", (91, 46, 230)),
    ("Yellow", (0, 177, 241)),
    ("White", (255, 255, 255)),
    ("Ink", (52, 40, 31)),
)
PAPER = (248, 247, 243)
PANEL = (40, 29, 22)
CARD = (61, 44, 32)
WHITE = (252, 248, 241)
MUTED = (202, 180, 160)
ACCENT = (203, 231, 103)
GESTURE_DELAY = 0.12
CLEAR_TIME = 1.4
ERASER_SIZE = 46
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "output"
GESTURES = {
    (True, False, False, False): "Draw",
    (True, True, False, False): "Move",
    (False, False, False, False): "Erase",
    (True, True, True, True): "Clear",
}


def hand_input(hand, image_width, image_height):
    """Measure extension along the palm so tilting the hand preserves gestures."""
    landmarks = np.array([(p.x * image_width, p.y * image_height)
                          for p in hand.landmark])
    palm = landmarks[9] - landmarks[0]
    palm_length = np.linalg.norm(palm)
    if palm_length < 1:
        return "Pause", None
    raised = tuple(
        np.dot(landmarks[tip] - landmarks[pip], palm) > 0.08 * palm_length**2
        for tip, pip in ((8, 6), (12, 10), (16, 14), (20, 18))
    )
    gesture = GESTURES.get(raised, "Pause")
    x, y = landmarks[9 if gesture == "Erase" else 8]
    point = (int(np.clip(x, 0, image_width - 1)), int(np.clip(y, 0, image_height - 1)))
    return gesture, point


class Drawing:
    def __init__(self):
        self.ink = np.zeros((HEIGHT, WIDTH, 3), np.uint8)
        self.opacity = np.zeros((HEIGHT, WIDTH), np.uint8)
        self.paper = np.full_like(self.ink, PAPER)
        self.swatch = 0
        self.brush = 8
        self.gesture = "No hand"
        self.gesture_since = 0.0
        self.clear_progress = 0.0
        self.point = None
        self.notice = ""
        self.notice_until = 0.0

    def notify(self, message, now):
        self.notice = message
        self.notice_until = now + 3.0

    def clear(self, now):
        self.ink.fill(0)
        self.opacity.fill(0)
        self.point = None
        self.notify("Canvas cleared", now)

    def update(self, gesture, cursor, now, *, webcam):
        if gesture != self.gesture:
            self.gesture = gesture
            self.gesture_since = now
            self.clear_progress = 0.0
            self.point = None

        elapsed = now - self.gesture_since
        if gesture == "Clear":
            if self.clear_progress < 1.0:
                self.clear_progress = min(elapsed / CLEAR_TIME, 1.0)
                if self.clear_progress == 1.0:
                    self.clear(now)
            return
        if gesture not in ("Draw", "Erase") or cursor is None:
            self.point = None
            return
        if webcam and elapsed < GESTURE_DELAY:
            return

        start = self.point or cursor
        if webcam and max(abs(a - b) for a, b in zip(start, cursor)) > 100:
            start = cursor
        if gesture == "Draw":
            color, opacity, thickness = INKS[self.swatch][1], 255, self.brush
        else:
            color, opacity, thickness = (0, 0, 0), 0, ERASER_SIZE
        cv2.line(self.ink, start, cursor, color, thickness, cv2.LINE_AA)
        cv2.line(self.opacity, start, cursor, opacity, thickness, cv2.LINE_AA)
        self.point = cursor

    def render(self, background=None):
        if background is None:
            background = self.paper
        transparency = cv2.cvtColor(cv2.bitwise_not(self.opacity), cv2.COLOR_GRAY2BGR)
        return cv2.add(self.ink, cv2.multiply(background, transparency, scale=1 / 255))

    def save(self, now):
        filename = OUTPUT_DIR / datetime.now().strftime("drawing_%Y%m%d_%H%M%S_%f.png")
        try:
            OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
            if not cv2.imwrite(str(filename), self.render()):
                raise OSError("OpenCV could not write the PNG")
        except (OSError, cv2.error) as error:
            print(f"Save failed: {error}")
            self.notify("Save failed - see terminal", now)
        else:
            print(f"Saved {filename}")
            self.notify("PNG saved to output/", now)


def label(image, message, x, y, size=0.53, color=WHITE, weight=1):
    cv2.putText(image, message, (x, y), cv2.FONT_HERSHEY_SIMPLEX,
                size, color, weight, cv2.LINE_AA)


def render_window(drawing, frame, cursor, webcam, show_camera, now):
    screen = np.full((HEIGHT, WIDTH + SIDEBAR, 3), PANEL, np.uint8)
    stage = drawing.render(frame if show_camera else None)
    if cursor is not None:
        mode = drawing.gesture
        radius = ERASER_SIZE // 2 if mode == "Erase" else max(5, drawing.brush // 2)
        cv2.circle(stage, cursor, radius + 2, PANEL, 3, cv2.LINE_AA)
        color = INKS[drawing.swatch][1] if mode == "Draw" else (255, 255, 255)
        cv2.circle(stage, cursor, radius, color, 2, cv2.LINE_AA)
    if webcam and drawing.gesture == "No hand" and show_camera:
        cv2.rectangle(stage, (18, HEIGHT - 51), (369, HEIGHT - 17), PANEL, -1)
        label(stage, "Show one hand inside the camera view", 29, HEIGHT - 29)
    if drawing.notice and now < drawing.notice_until:
        cv2.rectangle(stage, (18, 18), (302, 55), PANEL, -1)
        label(stage, drawing.notice, 30, 43, color=ACCENT)
    screen[:, :WIDTH] = stage
    panel = screen[:, WIDTH:]

    label(panel, TITLE, 20, 39, 0.82, weight=2)
    label(panel, "WEBCAM MODE" if webcam else "MOUSE MODE", 22, 64, 0.43, ACCENT)
    cv2.rectangle(panel, (20, 84), (279, 165), CARD, -1)
    label(panel, "CURRENT ACTION", 33, 108, 0.43, MUTED)
    action = "Hold palm to clear" if drawing.gesture == "Clear" else drawing.gesture
    if drawing.clear_progress == 1:
        action = "Canvas cleared"
    label(panel, action, 33, 139, 0.68, weight=1)
    if drawing.clear_progress:
        progress = int(230 * drawing.clear_progress)
        cv2.rectangle(panel, (33, 150), (33 + progress, 155), ACCENT, -1)

    label(panel, "GESTURES" if webcam else "MOUSE CONTROLS", 22, 196, 0.47, ACCENT)
    controls = (
        ("Index up", "Draw"),
        ("Index + middle up", "Move"),
        ("Closed fist", "Erase"),
        ("Open palm (hold)", "Clear"),
    ) if webcam else (
        ("Left drag", "Draw"),
        ("Move mouse", "Move"),
        ("Right drag", "Erase"),
        ("C", "Clear"),
    )
    for row, (control, action) in enumerate(controls):
        y = 222 + row * 27
        label(panel, control, 22, y, color=WHITE)
        label(panel, action, 210, y, color=MUTED)

    cv2.line(panel, (20, 323), (280, 323), CARD, 1)
    label(panel, "BRUSH", 22, 350, 0.47, ACCENT)
    name = INKS[drawing.swatch][0]
    label(panel, f"{name} / {drawing.brush} px", 158, 350, 0.48)
    for index, (_, color) in enumerate(INKS):
        x = 39 + index * 44
        if drawing.swatch == index:
            cv2.circle(panel, (x, 378), 18, WHITE, 2, cv2.LINE_AA)
        cv2.circle(panel, (x, 378), 13, color, -1, cv2.LINE_AA)
        cv2.circle(panel, (x, 378), 13, MUTED, 1, cv2.LINE_AA)
        label(panel, str(index + 1), x - 5, 412, 0.42, MUTED)

    cv2.line(panel, (20, 433), (280, 433), CARD, 1)
    label(panel, "+ / -  Brush size    S  Save PNG", 22, 459, 0.44)
    bottom = "C  Clear   V  View   Q  Quit" if webcam else "C  Clear     Q  Quit"
    label(panel, bottom, 22, 486, 0.46, WHITE)
    label(panel, "V switches camera / paper" if webcam else "Esc also closes the window",
          22, 514, 0.43, MUTED)
    return screen


def fit_camera(frame):
    """Mirror and crop around the center to fill the drawing area."""
    height, width = frame.shape[:2]
    crop_width = min(width, round(height * WIDTH / HEIGHT))
    crop_height = min(height, round(width * HEIGHT / WIDTH))
    left, top = (width - crop_width) // 2, (height - crop_height) // 2
    cropped = frame[top:top + crop_height, left:left + crop_width]
    return cv2.resize(cv2.flip(cropped, 1), (WIDTH, HEIGHT))


class MouseInput:
    gesture = "Move"
    point = None

    def __call__(self, event, x, y, flags, _):
        if not (0 <= x < WIDTH and 0 <= y < HEIGHT):
            self.point = None
            self.gesture = "Move"
            return
        self.point = (x, y)
        if flags & cv2.EVENT_FLAG_RBUTTON:
            self.gesture = "Erase"
        elif flags & cv2.EVENT_FLAG_LBUTTON:
            self.gesture = "Draw"
        else:
            self.gesture = "Move"


def run(camera_index, mouse_only):
    drawing = Drawing()
    mouse = MouseInput()
    with ExitStack() as cleanup:
        camera = None
        hands = None
        if not mouse_only:
            camera = cv2.VideoCapture(camera_index)
            cleanup.callback(camera.release)
            if camera.isOpened():
                import mediapipe as mp

                hands = cleanup.enter_context(mp.solutions.hands.Hands(
                    max_num_hands=1,
                    min_detection_confidence=0.6,
                    min_tracking_confidence=0.6,
                ))
            else:
                print(f"Camera {camera_index} unavailable. Starting in mouse mode.")

        cv2.namedWindow(TITLE, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
        cleanup.callback(cv2.destroyAllWindows)
        cv2.resizeWindow(TITLE, WIDTH + SIDEBAR, HEIGHT)
        frame = None
        cv2.imshow(TITLE, render_window(drawing, None, None, hands is not None, False, monotonic()))
        cv2.setMouseCallback(TITLE, mouse)
        show_camera = True

        while True:
            if hands is not None:
                success, capture = camera.read()
                if success and capture is not None and capture.size:
                    frame = fit_camera(capture)
                else:
                    print("Camera stopped responding. Switching to mouse mode.")
                    camera.release()
                    hands = None
                    frame = None
                    drawing.point = None

            if hands is not None:
                results = hands.process(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                if results.multi_hand_landmarks:
                    gesture, cursor = hand_input(results.multi_hand_landmarks[0], WIDTH, HEIGHT)
                else:
                    gesture, cursor = "No hand", None
            else:
                gesture, cursor = mouse.gesture, mouse.point

            now = monotonic()
            drawing.update(gesture, cursor, now, webcam=hands is not None)
            cv2.imshow(TITLE, render_window(
                drawing, frame, cursor, hands is not None, show_camera, now,
            ))

            key = cv2.waitKey(12) & 0xFF
            if key in (ord("q"), ord("Q"), 27):
                break
            try:
                if cv2.getWindowProperty(TITLE, cv2.WND_PROP_VISIBLE) < 1:
                    break
            except cv2.error:
                # Some backends destroy the window before returning from waitKey.
                break
            if ord("1") <= key < ord("1") + len(INKS):
                drawing.swatch = key - ord("1")
                drawing.point = None
            elif key in (ord("+"), ord("=")):
                drawing.brush = min(drawing.brush + 2, 40)
            elif key in (ord("-"), ord("_")):
                drawing.brush = max(drawing.brush - 2, 2)
            elif key in (ord("c"), ord("C")):
                drawing.clear(now)
            elif key in (ord("s"), ord("S")):
                drawing.save(now)
            elif key in (ord("v"), ord("V")):
                show_camera = not show_camera


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--camera", type=int, default=0, help="webcam index (default: 0)")
    parser.add_argument("--mouse", action="store_true", help="start without opening a webcam")
    args = parser.parse_args()
    if sys.platform.startswith("linux") and not os.environ.get("DISPLAY"):
        parser.exit(1, "Air Drawing needs a Linux desktop session with X11 or XWayland.\n")
    try:
        run(args.camera, args.mouse)
    except (cv2.error, ImportError) as error:
        parser.exit(1, f"Could not start or display Air Drawing: {error}\n")


if __name__ == "__main__":
    main()
