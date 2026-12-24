import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from PIL import Image

from pelagia.video import CodePanel, render_video


class VideoTests(unittest.TestCase):
    def test_source_panel_determinism_and_scroll(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "scene.py"
            p.write_text("def update(t):\n    # swim\n    return t + 1\n" + "".join(f"line_{i} = {i}\n" for i in range(50)))
            panel = CodePanel(640, 240, "emerald", (p,), "test")
            frame0 = panel.frame(0)
            self.assertEqual(frame0.size, (640,240))
            self.assertEqual(frame0.tobytes(), panel.frame(0).tobytes())
            self.assertNotEqual(frame0.tobytes(), panel.frame(3).tobytes())
            self.assertNotEqual(frame0.tobytes(), CodePanel(640,240,"violet",(p,),"test").frame(0).tobytes())
            self.assertEqual(panel.sources[0][0], "scene.py")
            self.assertTrue(any(kind=="kw" for _,_,kind in panel.sources[0][2][0]))

    @unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
    def test_render_silent_h264(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "test.mp4"
            source = Path(temp) / "source.py"
            source.write_text("print('hello')\n")
            calls = []
            def frame_fn(t,w,h):
                calls.append((t,w,h))
                return Image.new("RGB",(w,h),(20,50,100))
            self.assertEqual(render_video(frame_fn, output, width=320, height=240, fps=5,
                                            seconds=.8, start=2,code_panel=True,
                                            source_paths=(source,),code_theme="graphite"), output)
            self.assertEqual(len(calls),4)
            self.assertEqual(calls[0],(2,320,158))
            info = json.loads(subprocess.check_output(["ffprobe","-v","error","-show_streams","-of","json", str(output)]))
            self.assertEqual(len(info["streams"]),1)
            video=info["streams"][0]
            self.assertEqual((video["codec_name"],video["width"],video["height"],video["nb_frames"]),("h264",320,240,"4"))

    def test_invalid_dimensions(self):
        with self.assertRaises(ValueError):
            render_video(lambda *args:None, "unused.mp4", width=101)


if __name__ == "__main__":
    unittest.main()
