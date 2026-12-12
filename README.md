# Air Drawing with Hand Gestures

Draw on a shared screen with one hand and a webcam. Air Drawing Studio uses MediaPipe to track hand landmarks and OpenCV to render the canvas in real time. Switch between the live camera view and a clean paper view, then save your artwork as a PNG. The app runs locally and needs no account or API key.

## Run it

Use a desktop computer with Python 3.11 and a webcam. Python 3.11 is recommended for the MediaPipe dependencies. The setup below assumes a fresh clone and an internet connection to install packages. After installation, the demo runs offline.

### Windows PowerShell

```powershell
git clone https://github.com/rebiyamalik/-Air-Drawing-with-Hand-Gestures.git
cd -Air-Drawing-with-Hand-Gestures
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe src/main.py
```

### macOS or Linux

```bash
git clone https://github.com/rebiyamalik/-Air-Drawing-with-Hand-Gestures.git
cd -Air-Drawing-with-Hand-Gestures
python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python src/main.py
```

## Gesture and keyboard controls

Face your palm toward the camera and keep your whole hand in frame. The app reads your four fingers and ignores the thumb.

| Gesture | Action |
| --- | --- |
| Index finger up | Draw with the index fingertip |
| Index and middle fingers up | Reposition the cursor with the brush lifted |
| Closed fist | Erase where the cursor appears over your knuckles |
| Open palm for about 1.4 seconds | Clear the canvas after the progress bar fills |

Click the app window so it receives keyboard input.

| Key | Action |
| --- | --- |
| `1`–`6` | Blue, green, red, yellow, white, and dark ink |
| `+` / `-` | Change brush size |
| `V` | Switch between webcam overlay and paper view while the camera tracks your hand |
| `S` | Save the artwork as a PNG in the project's `output/` folder |
| `C` | Clear immediately |
| `Q` / `Esc` | Quit |

Saved PNGs contain the drawing on paper, without the camera image or any controls. White ink is easiest to see in camera view.

## One-minute live demo

1. **Introduce the project.** “My webcam tracks hand landmarks, and the app turns those landmarks into drawing commands.”
2. **Draw a shape.** Raise only your index finger and draw a wave. Raise your middle finger too to move without drawing.
3. **Change the drawing.** Press `3` for red, add a second stroke, then use a closed fist to erase part of it.
4. **Show the result.** Press `V` for paper view and `S` to save the drawing. Show the PNG from the `output/` folder.
5. **Reset the canvas.** Hold an open palm and let the audience watch the progress bar fill.

## Camera and display help

- **Webcam unavailable** — Allow camera access for desktop apps and close video-call software. For an external webcam, append `--camera 1` to the launch command.
- **Presenting without a camera** — Append `--mouse` to start in mouse mode. Drag with the left button to draw or the right button to erase. The app also switches to mouse mode if it cannot open or read the camera.
- **Tracking drops** — Use front lighting, keep your fingers visible and slow down while switching gestures. Try the wave once on the presentation laptop.
- **No window appears on Linux** — Run from a desktop session with X11 or XWayland and the OpenGL runtime installed. The OpenCV window needs a desktop session.
- **OpenCV import or display conflicts** — Use a fresh virtual environment and install from `requirements.txt`. Use the GUI-enabled `opencv-contrib-python` package included there.

## Run the regression checks

From the project root, use the virtual environment's Python to run `python -m unittest discover -s tests`. The checks work without a camera or desktop session.

## License

MIT
