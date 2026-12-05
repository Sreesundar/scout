import time
from pathlib import Path
import mss
import mss.tools
import cv2
import numpy as np

CAPTURES_DIR = Path(__file__).parent / "captures"
CAPTURES_DIR.mkdir(exist_ok=True)


def capture_screen(monitor_index: int = 1, max_width: int = 1280) -> str:
    """Captures the primary screen, resizes it for fast AI inference, and saves it."""
    timestamp = int(time.time())
    output_path = CAPTURES_DIR / f"base_{timestamp}.png"

    with mss.mss() as sct:
        monitor = sct.monitors[monitor_index]
        raw = sct.grab(monitor)
        img = np.array(raw)
        # Convert BGRA to BGR for OpenCV
        bgr = cv2.cvtColor(img, cv2.COLOR_BGRA2BGR)

        # Downscale cleanly if wider than max_width to keep hybrid cloud API calls fast
        h, w = bgr.shape[:2]
        if w > max_width:
            scale = max_width / float(w)
            bgr = cv2.resize(bgr, (max_width, int(h * scale)), interpolation=cv2.INTER_AREA)

        cv2.imwrite(str(output_path), bgr)

    return str(output_path)


if __name__ == "__main__":
    saved_file = capture_screen()
    print(f"Captured frame saved to: {saved_file}")