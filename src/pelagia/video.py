"""Original, silent MP4 export with an optional animated source viewer."""
from __future__ import annotations

import io
import keyword
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tokenize

from PIL import Image, ImageDraw, ImageFont

CODE_THEMES = {
    "emerald": dict(bg="#061411", fg="#c5e9dc", muted="#467767", accent="#62f5b1", selection="#153d30", string="#e6d78e", kw="#71dfda", number="#f2ab87", comment="#729a8e"),
    "graphite": dict(bg="#101419", fg="#dce6ef", muted="#627580", accent="#85d8ff", selection="#233847", string="#e9c98c", kw="#b2a9ff", number="#eda7a7", comment="#7d929e"),
    "violet": dict(bg="#131021", fg="#e3d8fb", muted="#756488", accent="#d6a1ff", selection="#36234d", string="#a4e2b0", kw="#9cb6ff", number="#f5b29a", comment="#9a85ac"),
}
_FONT_PATHS = (
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Supplemental/Courier New.ttf",
    "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
)


def _font(size):
    for path in ("DejaVuSansMono.ttf", *_FONT_PATHS):
        try:
            return ImageFont.truetype(path, size=size)
        except OSError:
            continue
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _syntax(source):
    """Map Python token spans to colors, preserving comments and exact text."""
    lines = source.splitlines() or [""]
    spans = [[] for _ in lines]
    try:
        for token in tokenize.generate_tokens(io.StringIO(source).readline):
            typ, value, (first, start), (last, stop), _ = token
            color = {
                tokenize.COMMENT: "comment",
                tokenize.STRING: "string",
                tokenize.NUMBER: "number",
            }.get(typ)
            if typ == tokenize.NAME and keyword.iskeyword(value):
                color = "kw"
            if not color:
                continue
            for row in range(first - 1, min(last, len(lines))):
                lo = start if row == first - 1 else 0
                hi = stop if row == last - 1 else len(lines[row])
                spans[row].append((lo, hi, color))
    except (tokenize.TokenError, IndentationError, SyntaxError):
        pass
    return lines, spans


class CodePanel:
    """Render a source-reading sequence; never implies live execution."""

    def __init__(self, width, height, theme, source_paths, scene_name):
        if theme not in CODE_THEMES:
            raise ValueError(f"Unknown theme {theme!r}; choose {', '.join(CODE_THEMES)}")
        self.width, self.height = width, height
        self.theme = CODE_THEMES[theme]
        self.scene = str(scene_name)
        self.sources = []
        self._row_cache = {}
        for path in source_paths or (Path(__file__),):
            path = Path(path)
            source = path.read_text(encoding="utf-8", errors="replace").expandtabs(4)
            lines, spans = _syntax(source)
            self.sources.append((path.name, lines, spans))
        # At 1080p, approximately 22 px monospace text and 24 px rows.
        self.font_size = max(8, min(28, round(width * .018)))
        self.line_h = self.font_size + max(3, self.font_size // 4)
        self.header = max(12, min(height // 5, int(self.line_h * 1.5)))
        self.footer = max(7, min(height // 6, int(self.line_h * .7)))
        self.pad = max(4, int(width * .025))
        self.font = _font(self.font_size)
        self.small = _font(max(6, int(self.font_size * .72)))
        self.char_w = max(1, float(self.font.getlength("M")))
        self.gutter = round(self.char_w * 5.6)
        self.body_h = max(1, height - self.header - self.footer)
        self.window_rows = max(1, self.body_h // self.line_h)

    def _row(self, file_index, row):
        """Cached per-line transparent syntax overlays; clip long source lines."""
        key = file_index, row
        if key in self._row_cache:
            return self._row_cache[key]
        _, lines, spans = self.sources[file_index]
        width = max(1, self.width - self.pad)
        canvas = Image.new("RGBA", (width, self.line_h))
        d = ImageDraw.Draw(canvas)
        d.text((0, 1), f"{row+1:04}", font=self.small, fill=self.theme["muted"], anchor="lt")
        line = lines[row]
        max_chars = max(0, int((width - self.gutter) / self.char_w))
        line = line[:max_chars]
        cursor = 0
        for lo, hi, kind in sorted(spans[row]):
            lo, hi = min(lo, len(line)), min(hi, len(line))
            if lo > cursor:
                d.text((self.gutter + cursor * self.char_w, 1), line[cursor:lo], font=self.font, fill=self.theme["fg"], anchor="lt")
            if hi > lo:
                d.text((self.gutter + lo * self.char_w, 1), line[lo:hi], font=self.font, fill=self.theme[kind], anchor="lt")
            cursor = max(cursor, hi)
        if cursor < len(line):
            d.text((self.gutter + cursor * self.char_w, 1), line[cursor:], font=self.font, fill=self.theme["fg"], anchor="lt")
        self._row_cache[key] = canvas
        return canvas

    def _file_frame(self, index, phase, segment=0):
        c = self.theme
        name, lines, _ = self.sources[index]
        n = len(lines)
        # Smooth steady camera movement through source snippets, easing into
        # the first and final lines. Each source receives its own eight seconds.
        phase = max(0.0, min(1.0, phase))
        # Keep a large source readable instead of sweeping hundreds of lines
        # in a few seconds. Each visit advances to the next small excerpt.
        stride = max(8, self.window_rows * 2)
        beginning = (segment * stride) % n
        ending = min(n - 1, beginning + stride - 1)
        active = beginning + (ending - beginning) * (phase * phase * (3 - 2 * phase))
        center = (self.window_rows - 1) / 2
        offset = max(0.0, min(max(0, n - self.window_rows), active - center))
        body = Image.new("RGB", (self.width, self.body_h), c["bg"])
        bd = ImageDraw.Draw(body)
        active_y = round((active - offset) * self.line_h)
        bd.rounded_rectangle((max(1, self.pad // 2), active_y - 1, max(1, self.width - max(1, self.pad // 2) - 1), active_y + self.line_h), radius=max(1,self.line_h // 6), fill=c["selection"])
        bd.rectangle((max(0,self.pad//3), active_y + 2, max(0,self.pad//3 + self.line_h//8), active_y + self.line_h - 3), fill=c["accent"])
        first = math.floor(offset)
        for row in range(first, min(n, first + self.window_rows + 2)):
            y = round((row - offset) * self.line_h)
            overlay = self._row(index, row)
            body.paste(overlay, (self.pad, y), overlay)
        panel = Image.new("RGB", (self.width, self.height), c["bg"])
        panel.paste(body, (0, self.header))
        d = ImageDraw.Draw(panel)
        d.line((0, 0, self.width, 0), fill=c["accent"], width=1)
        label = f"PELAGIA // {self.scene.upper()}  •  SOURCE"
        d.text((self.pad, max(2,self.header//4)), label, fill=c["accent"], font=self.small, anchor="lt")
        # Right-aligned basename, not an absolute path.
        detail = f"{name}  {int(active)+1:04}/{n:04}"
        if self.small.getlength(label) + self.small.getlength(detail) + self.pad*3 < self.width:
            d.text((self.width-self.pad, max(2,self.header//4)), detail, fill=c["fg"], font=self.small, anchor="rt")
        y = self.height - max(2,self.footer//2)
        d.line((self.pad, y, max(self.pad, self.width-self.pad), y), fill=c["selection"], width=max(1,self.footer//4))
        d.line((self.pad, y, self.pad + round(max(0,self.width-2*self.pad)*phase), y), fill=c["accent"], width=max(1,self.footer//4))
        return panel

    def frame(self, t):
        period = 8.0
        slot = int(max(0,t)//period)
        index = slot % len(self.sources)
        segment = slot // len(self.sources)
        local = max(0,t) % period
        phase = local / period
        frame = self._file_frame(index, phase, segment)
        # End/start crossfade is brief and continuity-preserving, even with
        # a single file looping back to its opening lines.
        fade = .55
        if local > period - fade:
            p = (local - (period - fade)) / fade
            p = p*p*(3-2*p)
            frame = Image.blend(frame, self._file_frame((slot+1)%len(self.sources),0.0,(slot+1)//len(self.sources)), p)
        return frame


def render_video(frame_fn, output, *, width=1280, height=720, fps=30,
                 seconds=20, start=0, code_panel=False, code_theme="emerald",
                 source_paths=(), scene_name="aquarium"):
    """Stream RGB frames to FFmpeg and atomically publish a silent H.264 MP4."""
    if not isinstance(width, int) or not isinstance(height, int) or width < 2 or height < 2 or width % 2 or height % 2:
        raise ValueError("H.264 output dimensions must be positive even integers")
    if not all(math.isfinite(x) for x in (fps,seconds,start)) or fps <= 0 or seconds <= 0 or start < 0:
        raise ValueError("fps and seconds must be positive; start must be nonnegative")
    count = max(1, round(seconds * fps))
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise RuntimeError("FFmpeg was not found in PATH")
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    panel = None
    art_height = height
    if code_panel:
        if height < 60 or width < 80:
            raise ValueError("Code-panel export requires at least 80x60")
        art_height = max(2, int(height * .66))
        panel = CodePanel(width, height - art_height, code_theme, tuple(source_paths), scene_name)
    file_descriptor, temporary = tempfile.mkstemp(prefix=f".{output.stem}.", suffix=".mp4", dir=output.parent)
    os.close(file_descriptor)
    cmd = [ffmpeg, "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
           "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{width}x{height}",
           "-framerate", str(fps), "-i", "-", "-an", "-c:v", "libx264",
           "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p", "-movflags", "+faststart", temporary]
    process = None
    try:
        with tempfile.TemporaryFile() as error_log:
            process = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=error_log)
            try:
                for index in range(count):
                    t = start + index/fps
                    frame = frame_fn(t, width, art_height)
                    if frame.size != (width, art_height):
                        raise ValueError(f"Frame has size {frame.size}, expected {(width, art_height)}")
                    frame = frame.convert("RGB")
                    if panel is not None:
                        canvas = Image.new("RGB", (width,height))
                        canvas.paste(frame, (0,0))
                        canvas.paste(panel.frame(t), (0,art_height))
                        frame = canvas
                    process.stdin.write(frame.tobytes())
                process.stdin.close()
                result = process.wait()
            except BrokenPipeError:
                result = process.wait()
                if not result:
                    raise RuntimeError("FFmpeg closed its input before all frames were written")
            if result:
                error_log.seek(0)
                detail = error_log.read().decode("utf-8", errors="replace").strip()
                raise RuntimeError(f"FFmpeg failed (exit {result}): {detail}")
        os.replace(temporary, output)
        return output
    finally:
        if process is not None:
            if process.poll() is None:
                process.kill()
                process.wait()
            if process.stdin is not None and not process.stdin.closed:
                process.stdin.close()
        if os.path.exists(temporary):
            os.unlink(temporary)
