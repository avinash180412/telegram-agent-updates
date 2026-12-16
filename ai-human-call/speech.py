"""Prepare voice clips before dialing so webhook latency stays bounded."""

import re
import requests


def synthesize(config, text):
    voice = config["voice"]
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", voice):
        raise ValueError("Invalid voice ID")
    response = requests.post(
        "https://api.elevenlabs.io/v1/text-to-speech/" + voice,
        headers={"xi-api-key": config["eleven"], "Accept": "audio/mpeg"},
        params={"output_format": "mp3_44100_128"},
        json={"text": text, "model_id": "eleven_multilingual_v2"},
        timeout=(4, 12),
        allow_redirects=False,
    )
    if (
        response.status_code != 200
        or not response.headers.get("Content-Type", "").lower().startswith("audio/mpeg")
        or not 128 <= len(response.content) <= 4_000_000
    ):
        raise ValueError("Voice unavailable")
    return response.content


def clips(config, intro, message):
    if not config.get("eleven"):
        return {}
    try:
        return {"intro": synthesize(config, intro), "task": synthesize(config, message)}
    except (requests.RequestException, ValueError):
        return {}
