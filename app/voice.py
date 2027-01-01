"""Optional speech recognition for WhatsApp reports (M10). Keep audio in memory only."""

import httpx


class VoiceReader:
    def __init__(self, key, whatsapp, client=None):
        self.key = key
        self.whatsapp = whatsapp
        self.client = client or (httpx.Client(timeout=12) if key else None)

    def read(self, media_id, language):
        if not self.key:
            return None
        try:
            audio = self.whatsapp.voice_note(media_id)
            if not audio:
                return None
            response = self.client.post(
                "https://api.sarvam.ai/speech-to-text",
                headers={"api-subscription-key": self.key},
                data={"model": "saaras:v4", "mode": "transcribe", "language_code": f"{language}-IN"},
                files={"file": ("note.ogg", audio, "audio/ogg")},
                follow_redirects=False,
            )
            result = response.raise_for_status().json()
        except (httpx.HTTPError, httpx.InvalidURL, ValueError, TypeError, OverflowError):
            # Exception messages may contain a signed media URL.
            return None
        text = result.get("transcript") if isinstance(result, dict) else None
        if isinstance(text, str) and 0 < len(text.strip()) <= 200:
            return text.strip()
        return None
