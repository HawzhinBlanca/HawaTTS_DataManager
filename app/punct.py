from typing import Optional
try:
    from deepmultilingualpunctuation import PunctuationModel
except Exception:
    PunctuationModel = None

class PunctRestorer:
    def __init__(self, enabled: bool):
        self.enabled = enabled and PunctuationModel is not None
        self.model = PunctuationModel() if self.enabled else None

    def restore(self, text: str) -> str:
        if not self.enabled or not text:
            return text
        try:
            return self.model.restore_punctuation(text)
        except Exception:
            return text
