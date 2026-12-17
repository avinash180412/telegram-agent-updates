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
    if response.status_code != 200:
        raise requests.HTTPError(response=response)
    if (
        not response.headers.get("Content-Type", "").lower().startswith("audio/mpeg")
        or not 128 <= len(response.content) <= 4_000_000
    ):
        raise ValueError("Voice unavailable")
    return response.content


def voice_error(response):
    code = response.status_code
    try:
        detail = response.json().get("detail", {})
        reason = detail.get("status") if isinstance(detail, dict) else None
    except (ValueError, AttributeError):
        reason = None
    hints = {
        "invalid_api_key": "Replace the ElevenLabs API key.",
        "missing_permissions": "Enable text-to-speech on the key.",
        "quota_exceeded": "Check remaining credits and key limit.",
        "voice_not_found": "Check voice ID and access.",
        "detected_unusual_activity": "Check account restrictions with ElevenLabs support.",
        "paid_plan_required": "Check plan access for this voice.",
    }
    if isinstance(reason, str) and reason in hints:
        return f"HTTP {code} {reason}. {hints[reason]}"
    return f"HTTP {code}. Check key, TTS permission, voice access and usage limits."


def clips(config, intro, message, report=None):
    if report is None:
        report = {}
    if not config.get("eleven"):
        report["elevenlabs"] = "not configured"
        return {}
    try:
        return {"intro": synthesize(config, intro), "task": synthesize(config, message)}
    except requests.HTTPError as exc:
        report["elevenlabs"] = voice_error(exc.response)
    except requests.RequestException:
        report["elevenlabs"] = "Network error."
    except ValueError:
        report["elevenlabs"] = "Invalid voice ID or audio response."
    return {}
