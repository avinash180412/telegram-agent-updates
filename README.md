# AI agent calls and Telegram updates

Receive a phone call when your agent finishes, needs a review or gets stuck. Hear a personalized introduction, enter a PIN and give one spoken answer or a keypad decision. Keep routine progress in Telegram.

**[Windows setup](WINDOWS.md)** · **[Linux and macOS setup](ai-human-call/README.md)** · **[Download ZIP](https://github.com/avinash180412/telegram-agent-updates/archive/refs/heads/main.zip)**

Twilio places calls and recognizes speech. Optional ElevenLabs synthesis reads the greeting and task. If synthesis fails, Twilio reads them. PIN and keypad prompts always use Twilio. Telegram can send a generic alert for unresolved calls. Trial access depends on your account and country. Calls and synthesis can cost money.

## Telegram only

Requires Python 3.9+ on Linux or macOS and HTTPS access to api.telegram.org.

1. Start your bot in Telegram with /start. Replace any exposed token via @BotFather.
2. From the extracted folder run the following in a private terminal.

       python3 notify.py setup
       python3 notify.py test

   Both prompts hide input. Verify the test arrived in your intended chat before enabling updates. Setup saves plaintext credentials in ~/.config/telegram-agent-updates/config.json with mode 0600. Run setup again to rotate them. Never commit or share that file.

3. Copy this folder into your agent's skills directory as telegram-agent-updates. For Codex use ~/.agents/skills/telegram-agent-updates. Add this rule to your agent's persistent instructions and restart the session.

   > For every task, load telegram-agent-updates at the start and send all status events to my configured Telegram chat using its SKILL.md instructions.

Other runtimes can call the same CLI from lifecycle hooks. Run setup under the same OS account as the agent. Messages are one-way. Answer questions in the original session. Agents must invoke the script for each event. Frozen or terminated agents need an independent watchdog. Delivery depends on network access and Telegram availability.

Run offline checks with python3 -m unittest.

## Interactive phone calls

[Install AI Human Call](ai-human-call/README.md) for named voice calls, spoken feedback, PIN-protected keypad approvals and optional Telegram fallback.
