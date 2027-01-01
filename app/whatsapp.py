"""Talks to WhatsApp through Meta's Cloud API (SPEC.md, W1 to W3).

People are known by Meta's user ID. Phone numbers are never read or kept.
"""

import hashlib
import hmac
import logging
import re
from dataclasses import dataclass
from datetime import datetime, timezone

import httpx

API = "https://graph.facebook.com/v26.0"
MAX_AUDIO_BYTES = 512 * 1024

log = logging.getLogger(__name__)


@dataclass(frozen=True)
class Message:
    id: str
    user_id: str
    time: datetime
    text: str | None
    voice_id: str | None = None


def signature_is_right(body, header, app_secret):
    """W2: Meta signs each delivery with the app secret, which only Meta and we know."""
    if not app_secret or not header:
        return False
    expected = "sha256=" + hmac.new(app_secret.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected.encode(), header.encode())


def read_messages(delivery):
    """The messages in one delivery. Anything that does not look like a message is skipped."""
    messages = []
    for entry in part(delivery, "entry"):
        for change in part(entry, "changes"):
            for message in part(part(change, "value", {}), "messages"):
                try:
                    messages.append(read_one(message))
                except (KeyError, TypeError, ValueError, OverflowError) as error:
                    log.warning("A WhatsApp message could not be read: %s", type(error).__name__)
    return messages


def part(thing, name, otherwise=()):
    """One part of a delivery, or nothing when it is missing or strange."""
    found = thing.get(name) if isinstance(thing, dict) else None
    return found if isinstance(found, list | dict) else otherwise


def read_one(message):
    audio = message.get("audio") if message["type"] == "audio" else None
    voice = isinstance(audio, dict) and audio.get("voice") is True
    return Message(
        id=message["id"],
        user_id=message["from_user_id"],
        time=datetime.fromtimestamp(int(message["timestamp"]), timezone.utc),
        text=message["text"]["body"] if message["type"] == "text" else None,
        voice_id=audio["id"] if voice and isinstance(audio.get("id"), str) else None,
    )


class WhatsApp:
    def __init__(self, token, phone_number_id, client=None):
        self.token, self.phone_number_id = token, phone_number_id
        self.client = client or httpx.Client(timeout=10)

    def voice_note(self, media_id):
        """Download a small Ogg Opus note. Never forward Meta's token to other hosts."""
        if not self.token or not self.phone_number_id or not re.fullmatch(r"[0-9]{1,32}", media_id):
            return None
        headers = {"Authorization": f"Bearer {self.token}"}
        info = self.client.get(f"{API}/{media_id}", params={"phone_number_id": self.phone_number_id},
                               headers=headers, follow_redirects=False).raise_for_status().json()
        if not isinstance(info, dict) or int(info.get("file_size", 0)) > MAX_AUDIO_BYTES:
            return None
        if str(info.get("mime_type", "audio/ogg")).split(";")[0] != "audio/ogg":
            return None
        url = httpx.URL(info.get("url", ""))
        if url.scheme != "https" or url.host != "lookaside.fbsbx.com" or url.port or url.userinfo:
            return None
        audio = bytearray()
        with self.client.stream("GET", url, headers=headers, follow_redirects=False) as response:
            response.raise_for_status()
            for chunk in response.iter_bytes():
                if len(audio) + len(chunk) > MAX_AUDIO_BYTES:
                    return None
                audio.extend(chunk)
        if audio.startswith(b"OggS") and b"OpusHead" in audio[:128]:
            return bytes(audio)
        return None

    def send(self, user_id, lines):
        """Send a text. Returns False when it did not work (W7)."""
        body = {
            "messaging_product": "whatsapp",
            "recipient_type": "individual",
            "recipient": user_id,
            "type": "text",
            "text": {"body": "\n".join(lines)},
        }
        headers = {"Authorization": f"Bearer {self.token}"}
        try:
            response = self.client.post(f"{API}/{self.phone_number_id}/messages", json=body, headers=headers)
        except httpx.HTTPError as error:
            log.warning("WhatsApp can't be reached: %s", type(error).__name__)
            return False
        if response.is_error:
            log.warning("WhatsApp refused a message: %s", response.status_code)
        return not response.is_error
