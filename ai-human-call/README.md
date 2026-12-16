# AI Human Call

**[Windows users start here](../WINDOWS.md)**. The commands below are for Linux and macOS.

An agent can call your own phone, identify itself by name, ask one question and return your answer as JSON. Twilio handles voice and transcription. No separate AI voice subscription is needed. Each call has one response turn. The agent handles follow-up work.

## 1. Prepare Twilio

Create a [Twilio account](https://www.twilio.com/console), obtain a voice-capable number and check outgoing voice geographic permissions for your destination. Trial accounts may require a verified recipient and play a trial announcement. Check regional restrictions, speech support and [pricing](https://www.twilio.com/en-us/voice/pricing) before enabling calls. Only use your own consenting number. Set spending alerts.

Keep the Account SID and primary Auth Token in your private terminal. Never share them in chat or Git. Use international numbers with a leading plus and country code.

## 2. Install on Linux or macOS

Use Python 3.10–3.13, Git and a writable home directory. Run these commands once on the machine running the agent.

~~~bash
mkdir -p ~/.agents/skills ~/.local/share
git clone https://github.com/avinash180412/telegram-agent-updates.git ~/.agents/skills/telegram-agent-updates
cd ~/.agents/skills/telegram-agent-updates
ln -s "$PWD/ai-human-call" ~/.agents/skills/ai-human-call
python3 -m venv ~/.local/share/ai-call-env
source ~/.local/share/ai-call-env/bin/activate
cd ai-human-call
python -m pip install -r requirements.txt
python -m unittest
~~~

If already installed, update the existing clone with git pull --ff-only and skip cloning. Keep the parent folder for shared settings support and Telegram fallback. Tests use simulated calls.

## 3. Expose the listener

Use a stable HTTPS reverse proxy forwarding to http://127.0.0.1:8765. For a temporary test, install [ngrok](https://ngrok.com/docs/getting-started/), configure its account locally and run in a separate terminal

~~~bash
ngrok http 8765 --inspect=false
~~~

Keep it running. Copy the HTTPS origin without a trailing slash or path. Allow GET /audio/*, GET /ready/* and POST /voice/* without redirects or browser challenges. Preserve the POST body and X-Twilio-Signature header. Disable request logging because callback data can contain PIN digits and transcripts. The CLI supplies callback URLs for each outbound call automatically.

## 4. Configure privately

In the activated terminal from step 2 run

~~~bash
python phone.py setup
~~~

Enter SID, token, Twilio number, your phone, HTTPS origin, spoken name, language, retry and fallback choices, then a unique six-digit PIN twice. Next enter an optional [ElevenLabs](https://elevenlabs.io/) TTS key and voice ID. Leave the key blank for Twilio alone. Choose an accessible multilingual voice and check usage limits before dialing. Hidden prompts do not echo. Never reuse a banking or device PIN. Select en-US, en-IN or hi-IN. For Hinglish try en-IN or hi-IN and test recognition. Mixed language accuracy varies. Provide the task message in the selected language.

Every call uses the saved spoken name. Run **python phone.py rename** to change it and restart the listener. For a matching on-screen name save the Twilio number as a contact. Carrier caller ID display varies.

If you chose Telegram fallback, start your bot with /start and run both commands before continuing. Use a fresh token if one was ever exposed.

~~~bash
python ../notify.py setup
python ../notify.py test
~~~

## 5. Start and verify

~~~bash
python phone.py serve
~~~

Leave that terminal running. In another terminal run

~~~bash
cd ~/.agents/skills/ai-human-call
source ~/.local/share/ai-call-env/bin/activate
python phone.py check
~~~

The check validates the public listener against local settings without dialing. If it fails, check the tunnel, port and origin. Rerun setup if the URL changes. Restart the listener after any settings change. For continuous availability use your OS service manager to keep both processes running under the same account.

## 6. Make a paid test call

Run one example at a time. Answer and enter your call PIN on the keypad after the introduction. Only enter it for an expected call.

~~~bash
python phone.py call review 'Test review. Which color should the header use?'
python phone.py call approval 'Test only. Should I mark this sample as reviewed?'
python phone.py call completed 'Test complete. All checks passed.'
python phone.py history
~~~

Review accepts speech. Approval requires 1 for yes or 2 for no. Completion reads the message after PIN entry. Delivered means the server issued the audio instructions, not proof of listening. Wrong PIN, silence and unexpected keys never grant approval. An optional retry occurs once after 20 seconds for busy or unanswered calls. Unresolved calls exit 2 and optionally send a generic Telegram alert. Check Twilio call logs for geographic restrictions, unsupported voices, webhook errors or account issues. Never post raw logs.

## 7. Enable automatic calls

Add this to your agent's persistent instructions and restart it. For Codex use Settings → Personalization → Custom instructions → Codex where available.

> Always load ai-human-call for every task. I authorize paid calls to my configured phone for completion, review, approval, missing input, human action, blockers, loops and failures. Follow SKILL.md and wait for the response. Use telegram-agent-updates for routine progress if configured.

Agents need shell access, outbound HTTPS and enough runtime to wait up to 450 seconds. Other runtimes can invoke the same command from event hooks. A frozen agent needs a separate watchdog. Remove the rule and stop the listener to disable calls.

## Privacy

ElevenLabs receives the greeting and task before dialing when configured. It uses eleven_multilingual_v2. Two requests may consume credits even if unanswered. A retry reuses the clips. Synthesis failures use Twilio speech. A downstream MP3 playback failure can still interrupt delivery. Twilio always handles PIN, control prompts and speech recognition. Mixed-language accuracy varies.

Temporary MP3 URLs are random bearer links valid for up to three minutes. Task playback requires the PIN step to succeed first. Expired media is purged on subsequent database access. Restrict local database access. Do not publish proxy logs or callback URLs.

Windows encrypts newly saved provider settings with user-scoped DPAPI. The database is unencrypted on all platforms. On Linux and macOS settings contain plaintext provider credentials and a salted PIN hash in ~/.config/ai-human-call/settings.json. The local calls.db holds timestamps, prompts and responses. History shows the last 30 attempts with Unix timestamps. Records older than seven days are removed on the next database access. Restrict access to the OS account. Command arguments can appear in process lists and shell history. Twilio and the HTTPS proxy process sensitive data and may retain logs. The app does not request audio recordings. Use short non-sensitive messages and keep platform approval controls enabled.
