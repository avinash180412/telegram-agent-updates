import requests
import argparse, getpass, hashlib, hmac, json, os, re, secrets, sqlite3, sys, time, warnings
from pathlib import Path
from contextlib import contextmanager
from datetime import datetime, timezone
from io import BytesIO
from flask import send_file, g, Flask, request, abort, Response
from twilio.request_validator import RequestValidator
from twilio.rest import Client
from twilio.http.http_client import TwilioHttpClient
from twilio.twiml.voice_response import VoiceResponse
from waitress import serve
from subprocess import run

from speech import clips, synthesize, voice_error
from diagnostics import provider_report, explain

sys.path.append(str(Path(__file__).resolve().parent.parent))
from private_config import read_config, write_config

HOME = Path.home() / ".config/ai-human-call"
CONFIG = HOME / "settings.json"
EVENTS = "completed approval review input blocked loop failed".split()
LANG = {
    "en-US": (
        "Your AI assistant",
        "Enter your six digit call PIN.",
        "Press 1 to approve or 2 to decline.",
        "Speak your answer after the prompt.",
        "Response received.",
        "Polly.Joanna",
    ),
    "en-IN": (
        "Your AI assistant",
        "Enter your six digit call PIN.",
        "Press 1 to approve or 2 to decline.",
        "Speak your answer now.",
        "Response received.",
        "Polly.Aditi",
    ),
    "hi-IN": (
        "आपकी ए आई सहायक",
        "छह अंकों का कॉल पिन डालें।",
        "स्वीकार करने के लिए एक, मना करने के लिए दो दबाएँ।",
        "अब अपना जवाब बोलें।",
        "जवाब मिल गया।",
        "Polly.Aditi",
    ),
}


def digest(pin, salt):
    return hashlib.scrypt(pin.encode(), salt=salt.encode(), n=16384, r=8, p=1).hex()


def setup():
    HOME.mkdir(parents=True, exist_ok=True, mode=0o700)
    warnings.simplefilter("error", getpass.GetPassWarning)
    c = {}
    for key, label, pattern in [
        ("sid", "Twilio Account SID", r"AC[0-9a-fA-F]{32}"),
        ("token", "Twilio auth token", r"[A-Za-z0-9]{32}"),
        ("source", "Twilio voice number", r"\+[1-9][0-9]{7,14}"),
        ("target", "Your phone", r"\+[1-9][0-9]{7,14}"),
        ("url", "Public HTTPS origin", r"https://[A-Za-z0-9.-]+"),
        ("name", "Spoken assistant name", r"[\w\u0900-\u097f .'-]{1,40}"),
        ("lang", "Language (en-US/en-IN/hi-IN)", r"en-US|en-IN|hi-IN"),
        ("retry", "Retry once if busy or unanswered (y/n)", r"[yn]"),
        ("fallback", "Telegram fallback (y/n)", r"[yn]"),
        ("pin", "New six digit call PIN", r"[0-9]{6}"),
    ]:
        prompt = (
            getpass.getpass
            if key in ("sid", "token", "source", "target", "pin")
            else input
        )
        value = prompt(label + ": ").strip()
        if not re.fullmatch(pattern, value):
            raise SystemExit("Invalid " + label)
        c[key] = value
    if c["pin"] != getpass.getpass("Repeat PIN: ") or c["source"] == c["target"]:
        raise SystemExit("Check PIN or phone numbers.")
    c["salt"] = secrets.token_hex(16)
    c["hash"] = digest(c.pop("pin"), c["salt"])
    c["eleven"] = getpass.getpass(
        "ElevenLabs API key (Enter for Twilio voice only): "
    ).strip()
    if c["eleven"]:
        c["voice"] = input("ElevenLabs voice ID: ").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", c["voice"]):
            raise SystemExit("Invalid voice ID")
    save(c)


def save(c):
    c["probe"] = secrets.token_hex(32)
    write_config(CONFIG, c)
    print("Saved. Start or restart the listener.")


@contextmanager
def db():
    con = sqlite3.connect(HOME / "calls.db", timeout=5)
    con.row_factory = sqlite3.Row
    try:
        with con:
            con.execute(
                "CREATE TABLE IF NOT EXISTS calls(id TEXT PRIMARY KEY,started INTEGER,event TEXT,message TEXT,sid TEXT,state TEXT,answer TEXT)"
            )
            con.execute(
                "CREATE TABLE IF NOT EXISTS media (id TEXT, part TEXT, ticket TEXT PRIMARY KEY, audio BLOB, expires INTEGER)"
            )
            con.execute(
                "CREATE TABLE IF NOT EXISTS trial_links(id TEXT PRIMARY KEY, digest TEXT, expires INTEGER)"
            )
            con.execute("BEGIN IMMEDIATE")
            con.execute("DELETE FROM trial_links WHERE expires<=?", (time.time(),))
            con.execute("DELETE FROM media WHERE expires <= ?", (time.time(),))
            con.execute("DELETE FROM calls WHERE started < ?", (time.time() - 604800,))
            yield con
    finally:
        con.close()


def trial_url(con, c, key, step, started):
    ticket = secrets.token_urlsafe(32)
    con.execute(
        "INSERT OR REPLACE INTO trial_links VALUES(?,?,?)",
        (key, hashlib.sha256(ticket.encode()).hexdigest(), started + 180),
    )
    return c["url"] + "/voice/" + key + "/" + step + "/" + ticket


def listener(c):
    app = Flask(__name__, static_folder=None)
    app.config["MAX_CONTENT_LENGTH"] = 32768
    app.logger.disabled = True

    @app.get("/ready/<nonce>")
    def ready(nonce):
        return proof(c, nonce)

    @app.get("/audio/<ticket>.mp3")
    def audio(ticket):
        with db() as con:
            item = con.execute(
                """SELECT audio,part FROM media JOIN calls USING(id)
            WHERE ticket=? AND (part='intro' OR state IN ('reply','delivered','feedback','approved','declined'))""",
                (ticket,),
            ).fetchone()
            if not item:
                abort(404)
            g.part = item["part"]
            response = send_file(
                BytesIO(item["audio"]),
                mimetype="audio/mpeg",
                conditional=True,
                etag=False,
            )
            response.headers["Cache-Control"] = "private, no-store"
            return response

    @app.after_request
    def trace(response):
        if request.path.startswith("/audio/"):
            phase = (
                "preflight" if request.headers.get("X-Agent-Probe") == "1" else "fetch"
            )
            print(
                f"Audio {phase} {request.method} {getattr(g,'part','unknown')} HTTP {response.status_code}",
                flush=True,
            )
        if request.path.startswith("/voice/"):
            step = (request.view_args or {}).get("step")
            label = step if step in ("start", "pin", "reply", "probe") else "unknown"
            reason = getattr(
                g, "reason", "response" if response.status_code == 200 else "failed"
            )
            print(
                f"Callback {request.method} {label} HTTP {response.status_code} {reason}",
                flush=True,
            )
        return response

    @app.route("/voice/<key>/<step>", methods=["GET", "POST"])
    @app.post("/voice/<key>/<step>/<ticket>")
    def voice(key, step, ticket=None):
        def reject(reason, status=403):
            g.reason = reason
            abort(status)

        url = c["url"] + request.path
        signed_url = url
        if request.query_string:
            signed_url += "?" + request.query_string.decode("latin1")
        signature = request.headers.get("X-Twilio-Signature", "")
        if not signature and not ticket:
            reject("missing signature")
        if signature and not RequestValidator(c["token"]).validate(
            signed_url, request.form, signature
        ):
            reject("invalid signature")
        if step == "probe" and not ticket:
            return Response("<Response><Hangup/></Response>", mimetype="text/xml")
        if request.method != "POST" and (request.method != "GET" or step != "start"):
            reject("POST required", 405)
        form = request.args if request.method == "GET" else request.form
        with db() as con:
            row = con.execute("SELECT * FROM calls WHERE id=?", (key,)).fetchone()
            if not row or row["started"] + 180 <= time.time():
                reject("unknown or expired call")
            if not row["sid"]:
                reject("call registration pending")
            if ticket:
                link = con.execute(
                    "SELECT digest FROM trial_links WHERE id=?", (key,)
                ).fetchone()
                if (
                    row["event"] == "approval"
                    or not link
                    or not hmac.compare_digest(
                        link["digest"], hashlib.sha256(ticket.encode()).hexdigest()
                    )
                ):
                    reject("invalid or consumed trial link")
                if form.get("CallSid") and row["sid"] != form["CallSid"]:
                    reject("mismatched call ID")
                con.execute("DELETE FROM trial_links WHERE id=?", (key,))
                g.reason = "trial link accepted"
            elif not form.get("CallSid") or row["sid"] != form.get("CallSid"):
                reject("missing or mismatched call ID")
            if step != row["state"] or step not in ("start", "pin", "reply"):
                reject("duplicate or unexpected step", 409)
            v = VoiceResponse()
            lang = c["lang"]
            intro, pin, choice, speak, thanks, voice_name = LANG[lang]

            def say(node, text, part=None):
                if part:
                    clip = con.execute(
                        "SELECT ticket FROM media WHERE id=? AND part=?", (key, part)
                    ).fetchone()
                    if clip:
                        node.play(c["url"] + "/audio/" + clip["ticket"] + ".mp3")
                        return
                node.say(text, language=lang, voice=voice_name)

            def gather(stage, count):
                args = (
                    dict(input="dtmf", num_digits=count)
                    if count
                    else dict(input="speech", language=lang, speech_timeout="auto")
                )
                return v.gather(
                    action=(
                        trial_url(con, c, key, stage, row["started"])
                        if ticket
                        else url.rsplit("/", 1)[0] + "/" + stage
                    ),
                    method="POST",
                    timeout=8,
                    action_on_empty_result=True,
                    **args,
                )

            digits = form.get("Digits", "")
            state, answer = "unconfirmed", ""
            if step == "start":
                say(v, intro + ", " + c["name"] + ".", "intro")
                say(gather("pin", 6), pin)
                state = "pin"
            elif step == "pin":
                if hmac.compare_digest(digest(digits, c["salt"]), c["hash"]):
                    say(v, row["message"], "task")
                    if row["event"] == "completed":
                        state = "delivered"
                    else:
                        binary = row["event"] == "approval"
                        say(
                            gather("reply", 1 if binary else None),
                            choice if binary else speak,
                        )
                        state = "reply"
            else:
                if row["event"] == "approval":
                    state = {"1": "approved", "2": "declined"}.get(digits, state)
                else:
                    answer = form.get("SpeechResult", "").strip()[:1000]
                    if answer:
                        state = "feedback"
                if state != "unconfirmed":
                    say(v, thanks)
            v.hangup()
            con.execute(
                "UPDATE calls SET state=?,answer=? WHERE id=?", (state, answer, key)
            )
            return Response(str(v), mimetype="text/xml")

    return app


def audio_ready(c, key, expected):
    with db() as con:
        ticket = con.execute(
            "SELECT ticket FROM media WHERE id=? AND part='intro'", (key,)
        ).fetchone()["ticket"]
    try:
        r = requests.get(
            c["url"] + "/audio/" + ticket + ".mp3",
            headers={"X-Agent-Probe": "1"},
            timeout=5,
            allow_redirects=False,
        )
        return (
            r.status_code == 200
            and r.headers.get("Content-Type", "").startswith("audio/mpeg")
            and r.content == expected
        )
    except requests.RequestException:
        return False


def attempt(c, client, event, message, audio=None):
    key = secrets.token_hex(16)
    start = int(time.time())
    with db() as con:
        con.execute(
            "INSERT INTO calls VALUES(?,?,?,?,NULL,'start','')",
            (key, start, event, message),
        )
        start_url = c["url"] + "/voice/" + key + "/start"
        if c.get("trial_links") and event != "approval":
            start_url = trial_url(con, c, key, "start", start)
        for part, data in (audio or {}).items():
            con.execute(
                "INSERT INTO media VALUES(?,?,?,?,?)",
                (key, part, secrets.token_urlsafe(32), data, start + 180),
            )
    try:
        if audio and "intro" in audio:
            c["dial_stage"] = "Audio preflight"
            if not audio_ready(c, key, audio["intro"]):
                with db() as con:
                    con.execute("DELETE FROM media WHERE id=?", (key,))
                audio.clear()
                c["audio_check"] = "Public MP3 check failed. Using Twilio speech."
            else:
                c["audio_check"] = "Public MP3 check passed."
        c["dial_stage"] = "Twilio call creation"
        call = client.calls.create(
            to=c["target"],
            from_=c["source"],
            url=start_url,
            **({} if c.get("minimal") else {"timeout": 25, "time_limit": 150}),
        )
        with db() as con:
            con.execute("UPDATE calls SET sid=? WHERE id=?", (call.sid, key))
        c["dial_stage"] = "Twilio status check after call creation"
        check = 0
        while time.time() < start + 180:
            with db() as con:
                row = con.execute("SELECT * FROM calls WHERE id=?", (key,)).fetchone()
            if row["state"] not in ("start", "pin", "reply"):
                return row["state"], row["answer"]
            if time.time() >= check:
                status = client.calls(call.sid).fetch().status
                if status in ("busy", "no-answer", "failed", "canceled", "completed"):
                    with db() as con:
                        con.execute(
                            "UPDATE calls SET state=? WHERE id=? AND state IN ('start','pin','reply')",
                            (status if status != "completed" else "unconfirmed", key),
                        )
                        row = con.execute(
                            "SELECT * FROM calls WHERE id=?", (key,)
                        ).fetchone()
                    return row["state"], row["answer"]
                check = time.time() + 6
            time.sleep(1)
        return "expired", ""
    finally:
        with db() as con:
            con.execute(
                "UPDATE calls SET state='expired' WHERE id=? AND state IN ('start','pin','reply')",
                (key,),
            )


def proof(c, nonce):
    return hmac.new(c["probe"].encode(), nonce.encode(), "sha256").hexdigest()


def check(c):
    nonce = secrets.token_hex(16)
    response = requests.get(
        c["url"] + "/ready/" + nonce, timeout=8, allow_redirects=False
    )
    if response.status_code != 200 or not hmac.compare_digest(
        response.content, proof(c, nonce).encode()
    ):
        raise ValueError("Listener mismatch")


def probe(c):
    url = c["url"] + "/voice/" + secrets.token_hex(16) + "/probe"
    fields = {"CallSid": "probe"}
    signature = RequestValidator(c["token"]).compute_signature(url, fields)
    try:
        result = requests.post(
            url,
            data=fields,
            headers={"X-Twilio-Signature": signature},
            timeout=5,
            allow_redirects=False,
        )
    except requests.RequestException:
        sys.exit("Callback POST failed. Check tunnel connectivity.")
    if result.status_code != 200 or result.content != b"<Response><Hangup/></Response>":
        sys.exit(
            f"Callback probe failed (HTTP {result.status_code}). Check Start.bat and restart the updated listener."
        )


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    for cmd in (
        "setup",
        "serve",
        "history",
        "check",
        "rename",
        "update-token",
        "diagnose",
        "test-voice",
        "test-trial",
        "test-callback",
    ):
        parser = sub.add_parser(cmd)
        if cmd == "test-callback":
            parser.add_argument("--trial-links", action="store_true")
    call = sub.add_parser("call")
    call.add_argument("--twilio-only", action="store_true")
    call.add_argument("--minimal", action="store_true")
    call.add_argument("--trial-links", action="store_true")
    call.add_argument("event", choices=EVENTS)
    call.add_argument("message")
    os.umask(0o077)
    a = p.parse_args()
    if a.cmd == "setup":
        return setup()
    if a.cmd == "history":
        with db() as con:
            for r in con.execute(
                "SELECT started,event,state,answer FROM calls ORDER BY started DESC LIMIT 30"
            ):
                print(json.dumps(dict(r)))
        return
    c = read_config(CONFIG)
    if a.cmd == "test-voice":
        if not c.get("eleven"):
            sys.exit("No ElevenLabs key configured.")
        try:
            synthesize(c, "Hello.")
        except requests.HTTPError as exc:
            sys.exit(voice_error(exc.response))
        except (requests.RequestException, ValueError):
            sys.exit("Check ElevenLabs network access and audio settings.")
        return print("ElevenLabs returned MP3 audio. No call placed.")
    if a.cmd == "test-trial":
        try:
            client = Client(
                c["sid"], c["token"], http_client=TwilioHttpClient(timeout=10)
            )
            client.calls.create(
                to=c["target"],
                from_=c["source"],
                url="https://webhooks.twilio.com/v1/Voice/Template/voice_speech_recognition",
            )
        except Exception as exc:
            sys.exit(explain(exc))
        return print(
            "Twilio accepted the sample request. Check your phone and Voice logs for delivery."
        )
    if a.cmd == "diagnose":
        report = {
            "elevenlabs": (
                "configured (synthesis untested)"
                if c.get("eleven")
                else "not configured"
            )
        }
        try:
            check(c)
            report["listener"] = "OK"
        except Exception:
            report["listener"] = "Check tunnel and restart listener."
        try:
            with db() as con:
                last = con.execute(
                    "SELECT sid,state FROM calls ORDER BY started DESC LIMIT 1"
                ).fetchone()
                if last:
                    report["last_attempt"] = (
                        "Twilio call ID saved"
                        if last["sid"]
                        else "No call ID saved. Check call creation."
                    )
            client = Client(
                c["sid"], c["token"], http_client=TwilioHttpClient(timeout=10)
            )
            report.update(provider_report(client, c))
        except Exception as exc:
            report["error"] = explain(exc)
        print(json.dumps(report, indent=2))
        return
    if a.cmd == "update-token":
        warnings.simplefilter("error", getpass.GetPassWarning)
        token = getpass.getpass("New primary Twilio Auth Token: ").strip()
        if not re.fullmatch(r"[A-Za-z0-9]{32}", token):
            sys.exit("Invalid token format. Settings unchanged.")
        c["token"] = token
        return save(c)
    if a.cmd == "rename":
        name = input("New spoken name: ").strip()
        if not re.fullmatch(r"[\w\u0900-\u097f .'-]{1,40}", name):
            p.error("Invalid name")
        c["name"] = name
        return save(c)
    if a.cmd == "check":
        check(c)
        probe(c)
        return print("Listener and simulated signed callback POST passed.")
    if a.cmd == "serve":
        return serve(listener(c), host="127.0.0.1", port=8765)
    if a.cmd == "test-callback":
        a.minimal = True
        a.event = "review"
        a.message = (
            "आपका पसंदीदा रंग क्या है?"
            if c["lang"] == "hi-IN"
            else "What is your favorite color?"
        )
        c.update(eleven="", retry="n", fallback="n")
    if getattr(a, "twilio_only", False):
        c["eleven"] = ""
    c["trial_links"] = getattr(a, "trial_links", False)
    if c["trial_links"] and a.event == "approval":
        p.error("Approvals require signed Twilio callbacks.")
    c["minimal"] = a.minimal or c["trial_links"]
    if not 1 <= len(a.message.strip()) <= 400 or re.search(r"[\x00-\x1f]", a.message):
        p.error("Use 1 to 400 printable characters")
    audio = {}
    info = {"callback_auth": "trial_link"} if c["trial_links"] else {}
    stage = "listener"
    try:
        check(c)
        stage = "voice preparation"
        audio = clips(c, LANG[c["lang"]][0] + ", " + c["name"] + ".", a.message, info)
        stage = "Twilio call or status check"
        client = Client(c["sid"], c["token"], http_client=TwilioHttpClient(timeout=10))
        state, answer = attempt(c, client, a.event, a.message, audio)
        if state in ("busy", "no-answer") and c["retry"] == "y":
            time.sleep(20)
            state, answer = attempt(c, client, a.event, a.message, audio)
    except Exception as exc:
        info.update(stage=c.get("dial_stage", stage), error=explain(exc))
        state, answer = "error", ""
    if a.cmd == "test-callback":
        info["elevenlabs"] = "skipped for callback test"
    if getattr(a, "twilio_only", False):
        info["elevenlabs"] = "skipped by request"
    if "audio_check" in c:
        info["audio_check"] = c["audio_check"]
    result = dict(
        **info,
        voice="elevenlabs" if audio else "twilio",
        event=a.event,
        state=state,
        answer=answer,
        time=datetime.now(timezone.utc).isoformat(),
    )
    if (
        state not in ("approved", "declined", "feedback", "delivered")
        and c["fallback"] == "y"
    ):
        script = Path(__file__).resolve().parent.parent / "notify.py"
        result["telegram"] = (
            run(
                [
                    sys.executable,
                    str(script),
                    "send",
                    "blocked",
                    "Agent call",
                    a.event + " call unresolved. Check the agent chat.",
                ],
                capture_output=True,
            ).returncode
            == 0
        )
    print(json.dumps(result, ensure_ascii=not sys.stdout.isatty()))
    if state not in ("approved", "declined", "feedback", "delivered"):
        raise SystemExit(2)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        sys.exit("Unable to run. Check setup, file permissions and listener port.")
