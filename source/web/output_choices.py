"""One output mapping shared by the request validator and the tab editor."""


def _settings(*, audio=False, mp3=False, fmt="", raw=False):
    return dict(audio_only=audio, audio_mp3=mp3, preferred_format=fmt, donotconvert=raw)


# The editor applies the first variant on an explicit change. Accept equivalent
# preset spellings too, including MP3 selected by format alone in MediaAssembler.
OUTPUT_CHOICES = {
    "video": ("Video (MP4)", [_settings(), _settings(fmt="mp4")]),
    "m4a": ("M4A", [_settings(audio=True), _settings(audio=True, fmt="m4a")]),
    "mp3": ("MP3", [
        _settings(audio=True, mp3=True),
        _settings(audio=True, mp3=True, fmt="mp3"),
        _settings(audio=True, fmt="mp3"),
    ]),
    "webm": ("Video (WebM)", [_settings(fmt="webm")]),
    "raw-video": ("Raw video and original audio streams", [_settings(raw=True)]),
    "raw-audio": ("Raw audio stream", [_settings(audio=True, raw=True)]),
}
