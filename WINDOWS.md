# Windows 10 and 11 setup

Use a personal Windows account on the computer running your agent. No WSL, Docker or administrator session is needed. A cloud agent cannot automatically run programs on your PC.

## 1. Prepare your accounts

- [Twilio Console](https://console.twilio.com/) — get a voice-capable Twilio number, Account SID and primary Auth Token. Verify your own destination if required. Check Voice geographic permissions, [destination restrictions](https://www.twilio.com/en-us/guidelines/in/voice) and [pricing](https://www.twilio.com/en-us/voice/pricing). Set spending alerts. A trial may restrict destinations or add a spoken announcement.
- [ElevenLabs](https://elevenlabs.io/) — optional. Select an accessible multilingual voice and copy its voice ID. Create a restricted key with text-to-speech access and a credit limit. Check [pricing](https://elevenlabs.io/pricing), plan rights and remaining credits. Leave the key blank to use Twilio alone.
- [ngrok](https://dashboard.ngrok.com/get-started/setup/windows) — follow its Windows instructions to install and connect your account privately. Confirm that typing ngrok version in a new Command Prompt works. A stable HTTPS reverse proxy forwarding to 127.0.0.1 port 8765 also works.
- Optional Telegram backup — use @BotFather to revoke exposed tokens, start your bot with /start and keep a fresh token and destination chat ID private.

## 2. Install

1. Install [64-bit Python 3.12](https://www.python.org/downloads/windows/) with the Python launcher. If several versions are installed, check which one py -3 selects.
2. [Download the ZIP](https://github.com/avinash180412/telegram-agent-updates/archive/refs/heads/main.zip). Extract the whole folder to a permanent private location such as C:\AgentCalls. Keep the scripts together. Never run from inside the ZIP.
3. Double-click **Install.bat**. It creates .venv, installs dependencies and runs both offline suites. Look for OK twice. The installer needs internet but does not contact your phone or use API credentials.
4. When upgrading, stop the old listener first. Update the code in the same directory and repeat Install and Setup. Rerunning setup encrypts legacy settings on Windows.

## 3. Connect and configure

1. Open **Tunnel.bat**. Leave it running. Copy the forwarding address starting with https, without any path or trailing slash. Skip this if using your own HTTPS proxy.
2. Open **Setup.bat**. Enter the Twilio SID, Auth Token, sending number and your own destination. Both numbers use a plus sign followed by country code and digits. Hidden prompts show no characters while typing.
3. Paste the HTTPS origin. Enter a spoken assistant name such as Mira. Choose en-IN, en-US or hi-IN. For Hinglish try en-IN and test speech accuracy. The calling agent should write prompts in the selected language.
4. Enter y or n for a single retry when busy or unanswered and for Telegram fallback. Create a unique six-digit call PIN. Never reuse a real banking code or device PIN.
5. Enter your ElevenLabs key and voice ID or press Enter at the key prompt to skip. If you enabled Telegram, choose Y to configure it unless already set up. Verify with the following command in Command Prompt inside the installation folder.

~~~bat
.venv\Scripts\python.exe notify.py test
~~~

6. Open **Start.bat** and leave it running. Open **Check.bat**. Expect “Public listener matches local configuration.” This confirms the HTTPS route and matching setup without dialing. It does not validate vendor credentials.
7. If you change the tunnel URL, repeat setup and restart Start.bat. Use **Rename.bat** and restart to change only the spoken name. Save the Twilio number in your contacts for a local display name. Carriers control the delivered caller ID.

## 4. Try a call

Open **Test.bat** and confirm only if ready to spend trial or paid credits. Answer the expected call, wait for the PIN prompt, enter the six digits and speak after the question. Never enter the PIN on an unexpected call. The terminal prints JSON. Check voice for elevenlabs or twilio and answer for the transcript.

For more tests run one line at a time in Command Prompt. Each line can incur charges.

~~~bat
.venv\Scripts\python.exe ai-human-call\phone.py call completed "Test finished successfully."
.venv\Scripts\python.exe ai-human-call\phone.py call approval "Test only. May I mark this example reviewed?"
.venv\Scripts\python.exe ai-human-call\phone.py call input "Which test color should I use?"
~~~

Press 1 to approve or 2 to decline. Speech provides feedback only. A missed call, wrong PIN or silence never grants permission. **History.bat** shows recent states and transcripts. Delivered means the audio instructions were issued. It cannot prove the person listened.

## 5. Connect your local agent

For Codex, open Settings → Personalization → Custom instructions → Codex where available. For other shell-enabled agents use their persistent instructions. Adapt the path below, enable only the channels you want and restart the agent. Keep the full repository available.

> For every task read C:\AgentCalls\ai-human-call\SKILL.md and follow it. I authorize phone charges for one call per distinct completion, approval, review, missing input, human action, blocker, repeated loop or failure, plus my configured retry. Use C:\AgentCalls\.venv\Scripts\python.exe to run C:\AgentCalls\ai-human-call\phone.py. Wait for the JSON response. Preserve platform approval requirements. For configured Telegram progress follow C:\AgentCalls\SKILL.md with the same Python interpreter.

Try a harmless task. The host must allow local commands, outbound network access and long waits. A stalled or terminated agent needs a separate watchdog. These rules do not install a system-wide hook.

## 6. Daily operation

- Start Tunnel and Start once per session. **Enable-Autostart.bat** installs current-user Startup shortcuts for the listener and optionally ngrok. Choose a stable domain first. The shortcuts start minimized at sign-in. Keep the PC awake and online.
- **Disable-Autostart.bat** removes those shortcuts. Stop active processes by pressing Ctrl+C in each window. Disable startup before moving or removing the installation.
- To uninstall, also remove the persistent rules and installation directory. Settings and history remain in %USERPROFILE%\.config\ai-human-call and %USERPROFILE%\.config\telegram-agent-updates until you remove those folders. Revoke unused keys at each provider.

## Troubleshooting

| Symptom | Check |
|---|---|
| Window reports missing Python | Install Python with the launcher, reopen Command Prompt and run Install again |
| Check fails | Confirm Start and Tunnel are running, URL matches exactly and port 8765 is free. Allow GET /ready/*, GET /audio/* and POST /voice/* without redirects, caching or interstitials |
| No ring | Review Twilio call logs, balance, trial verification, destination permissions and configured numbers |
| Twilio voice instead of ElevenLabs | Check voice ID, TTS permission, model availability and credits. Rerun Setup and restart |
| Playback or webhook error | Check proxy access to MP3 files and preservation of Twilio signature headers. Disable proxy request logging |
| Agent cannot call | Verify absolute paths, local account, command permissions and a timeout of at least 450 seconds |

Read [privacy and limitations](ai-human-call/README.md#privacy) before enabling real work.

### Check passes but Test reports error

Run **Diagnose.bat** from the same Windows account as Setup. This checks the listener, recent local call ID presence and Twilio account and number records without dialing or synthesizing speech. A missing source can also be an external verified caller ID. If a trial destination is unlisted, check Verified Caller IDs in Twilio Console. This check cannot confirm all destination restrictions or ElevenLabs access. Test.bat reports separate ElevenLabs and Twilio errors when available. Check Twilio call logs before retrying to avoid a duplicate charge.

### Isolate provider failures

- TestVoice.bat synthesizes one short phrase and discards the audio. It can consume ElevenLabs credits. It never dials.
- TestTrial.bat places one real call using Twilio's sample voice template. It skips ElevenLabs, your tunnel and the agent's PIN flow. It can consume minutes. Do not enter a PIN during this test.
- A successful sample does not establish that custom outbound webhooks are enabled. Check the [Voice trial restrictions](https://www.twilio.com/docs/usage/trials/try-out-voice#using-the-voice-api) and compare the Console's Try out Voice request. Trial numbers and automatically verified recipients may be absent from the legacy number lists.

After rotating your primary Twilio Auth Token in the Twilio Console, run UpdateToken.bat to replace just the local token and restart Start.bat. TestTrial.bat uses the Twilio speech recognition sample. Its responses stay with the sample and cannot approve agent actions. Never enter a PIN or share sensitive information during this test.

### Sample rings but custom calls return HTTP 400

Run TestCallback.bat once with the listener and tunnel active. It uses Twilio voice, skips Telegram and retries, and sends only To, From and your webhook URL. This consumes call minutes. Enter your dedicated PIN only on the expected call and answer the color question. If creation is rejected, check Twilio Voice logs and trial URL restrictions. A status lookup error means a call was already created.

If feedback succeeds, try the full voice path in Command Prompt with the same minimal request. This uses provider timeout defaults in place of the app's ringing and duration limits and may use synthesis credits and your configured retry.

    .venv\Scripts\python.exe ai-human-call\phone.py call --minimal review "What is your favorite color?"

### Phone rings but announces a server error

Restart Start.bat after updates. Check.bat now sends a simulated signed POST to your listener through the public origin. No call is placed. A pass confirms local signing and routing only. Keep Start.bat visible during one TestCallback.bat attempt. Share only the lines beginning with Callback. The probe line represents Check.bat. Look for start, pin and reply during a real call.

- No start line — inspect Voice logs in Twilio Console for a fetch error, timeout or a trial restriction.
- HTTP 403 — read the reason. Verify the current primary token, exact HTTPS origin and proxy header forwarding. Keep signature validation enabled.
- HTTP 409 — a repeated or out-of-order step arrived.
- HTTP 200 — the listener returned instructions. Check the next callback and Twilio's logs if audio still fails.

Never share request URLs, form bodies, credentials or PINs. Unconfirmed calls grant no permission.

### Missing signature on a real start request

Check.bat sends its own signature, so a pass cannot confirm that Twilio's trial proxy forwards one. Normal calls still reject unsigned callbacks. To try an alternative for low-risk feedback only, restart Start.bat and run TestTrialLink.bat. This makes one real call with Twilio speech, no ElevenLabs and no retry. Use a unique call PIN only on the expected call. Answer with a color. If feedback succeeds, you can opt in for an individual non-sensitive task with ElevenLabs.

    .venv\Scripts\python.exe ai-human-call\phone.py call --trial-links review "What color should the page be?"

Each step accepts a fresh single-use bearer URL within three minutes of call creation. This authorizes whoever holds that URL, without proving Twilio sent the request. Disable proxy logging and inspection. Never share links, request captures or logs containing URLs. Treat transcripts as unverified suggestions. Never use them for permissions or sensitive operations. Approval calls cannot use this mode. If the trial proxy drops fields or rewrites URLs the test can still fail. Only share lines starting with Callback from Start.bat.

### Trial link works with Twilio but fails with ElevenLabs

Keep your saved voice. For non-sensitive feedback, choose Twilio speech per call and skip synthesis credits.

    .venv\Scripts\python.exe ai-human-call\phone.py call --trial-links --twilio-only review "आपका पसंदीदा रंग क्या है?"

Without --twilio-only the app checks the greeting MP3 through the public tunnel before dialing. A failed check switches both clips to Twilio speech for that attempt. The task stays behind the PIN. The listener supports range requests. Audio preflight lines show the app's own request. Audio fetch lines show a separate request. HTTP 200 or 206 indicates bytes were served, not proof of playback. An error after dialing does not trigger a second call for audio fallback. Check Voice logs for media errors and share only Audio and Callback status lines, never request URLs.
