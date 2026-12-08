import io
import wave

from app.adapters.audio.microphone import wav_bytes


def test_pcm_is_written_as_correct_native_rate_wav():
    pcm = b"\0\0" * 4800 * 2
    data = wav_bytes(pcm, 48000, 2)
    with wave.open(io.BytesIO(data), "rb") as source:
        assert source.getframerate() == 48000
        assert source.getnchannels() == 2
        assert source.getsampwidth() == 2
        assert source.readframes(4800) == pcm
