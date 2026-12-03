"""Voice note -> text.

local (default): Whisper running on this computer via faster-whisper. Free, no internet needed,
                 no ffmpeg install needed. The model downloads once (~460 MB for "small").
groq:            Whisper large-v3 on Groq's free tier. Much better Urdu accuracy, needs GROQ_API_KEY.

WHISPER_TASK=translate (default): Whisper writes Latin letters (names like "Bilal", Roman Urdu or English
sentences), which the AI and the built-in rules both read reliably. transcribe: Urdu script.
"""
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


def _load_audio(path: Path, rate: int = 16000):
    """Decode any audio file (WhatsApp .ogg/opus) to 16 kHz mono float32, as Whisper expects.

    Done here with PyAV directly because faster-whisper's own decoder breaks on newer PyAV releases.
    """
    import av
    import numpy as np

    chunks = []
    with av.open(str(path)) as container:
        resampler = av.AudioResampler(format="s16", layout="mono", rate=rate)
        for frame in container.decode(audio=0):
            for out in resampler.resample(frame):
                chunks.append(out.to_ndarray().reshape(-1))
        for out in resampler.resample(None):
            chunks.append(out.to_ndarray().reshape(-1))
    if not chunks:
        return np.zeros(0, dtype=np.float32)
    return np.concatenate(chunks).astype(np.float32) / 32768.0


class Transcriber:
    def __init__(self, settings, groq_client=None):
        self.settings = settings
        self.groq = groq_client
        self._model = None
        task = settings.whisper_task
        if task not in ("transcribe", "translate"):
            # Tested on real voice notes: translate gives names in Latin letters ("Bilal", not "بلال")
            # and Roman Urdu sentences, which both the AI and the rules read reliably.
            task = "translate"
        self.task = task
        # Vocabulary hint: Whisper spells field and common names correctly when it has seen them.
        # Questions are in it too, so "Usman ke under kitne students hain" isn't translated into nonsense.
        self.hint = ("Usman ke under kitne students hain? Sara ke under kitne students hain? Aaj kitne students "
                     "register hue? Bilal web development mein register hua. Hamza graphic design. Ali data "
                     "science. Daniel ki salary kitni hai?")
        self.engine = settings.transcriber
        if self.engine == "groq" and not groq_client:
            logger.warning("TRANSCRIBER=groq but GROQ_API_KEY is empty; using local Whisper.")
            self.engine = "local"

    def _local_model(self):
        if self._model is None:
            from faster_whisper import WhisperModel
            logger.info("Loading Whisper model '%s' (first time downloads it)...", self.settings.whisper_model)
            self._model = WhisperModel(self.settings.whisper_model, device="cpu", compute_type="int8")
            logger.info("Whisper model ready.")
        return self._model

    def warm_up(self):
        """Load the model at startup so the first voice note is fast. Never stops the bot."""
        if self.engine == "local":
            try:
                self._local_model()
            except ImportError:
                logger.warning("faster-whisper is not installed: voice notes won't work until you run "
                               "'pip install faster-whisper'. Text messages work.")
            except Exception as e:
                logger.warning("Could not load the Whisper model (%s). Voice notes will retry when one arrives.", e)

    def transcribe(self, path: str) -> str:
        path = Path(path)
        if self.engine == "groq":
            try:
                text = self._groq(path)
            except Exception as e:  # no internet, rate limit, Groq down: use the local model
                logger.warning("Groq speech-to-text failed (%s); using local Whisper.", e)
                text = self._local(path)
        else:
            text = self._local(path)
        text = text.strip()
        logger.info("Transcribed (%s, %s): %s", self.engine, self.task, text)
        return text

    def _groq(self, path: Path) -> str:
        with open(path, "rb") as f:
            payload = (path.name, f.read())
        if self.task == "translate":
            result = self.groq.audio.translations.create(
                file=payload, model="whisper-large-v3", prompt=self.hint)
        else:
            result = self.groq.audio.transcriptions.create(
                file=payload, model="whisper-large-v3", language=self.settings.language, prompt=self.hint)
        return result.text

    def _local(self, path: Path) -> str:
        segments, _info = self._local_model().transcribe(
            _load_audio(path), language=self.settings.language, task=self.task, beam_size=5, vad_filter=True,
            initial_prompt=self.hint)
        return " ".join(s.text.strip() for s in segments)
