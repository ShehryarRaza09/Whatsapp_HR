"""Voice note -> text.

local (default): Whisper running on this computer via faster-whisper. Free, no internet needed,
                 no ffmpeg install needed. The model downloads once (~460 MB for "small").
groq:            Whisper large-v3 on Groq's free tier. Much better Urdu accuracy, needs GROQ_API_KEY.

WHISPER_TASK=auto: if an AI key is set, keep the Urdu text (the AI understands it); otherwise
translate the speech to English so the built-in rules can read names and fields.
"""
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class Transcriber:
    def __init__(self, settings, groq_client=None):
        self.settings = settings
        self.groq = groq_client
        self._model = None
        task = settings.whisper_task
        if task not in ("transcribe", "translate"):
            task = "transcribe" if groq_client else "translate"
        self.task = task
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
            with open(path, "rb") as f:
                payload = (path.name, f.read())
            if self.task == "translate":
                result = self.groq.audio.translations.create(file=payload, model="whisper-large-v3")
            else:
                result = self.groq.audio.transcriptions.create(
                    file=payload, model="whisper-large-v3", language=self.settings.language)
            text = result.text
        else:
            segments, _info = self._local_model().transcribe(
                str(path), language=self.settings.language, task=self.task, beam_size=5, vad_filter=True)
            text = " ".join(s.text.strip() for s in segments)
        text = text.strip()
        logger.info("Transcribed (%s, %s): %s", self.engine, self.task, text)
        return text
