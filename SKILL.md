---
name: telegram-agent-updates
description: Send timestamped Telegram notifications throughout every authorized task, including progress, questions, approvals, loops, errors and final outcomes.
---

On Windows use the repository root's .venv/Scripts/python.exe and the absolute script path. Keep the checkout intact. Pass arguments separately. Follow the owner's event preferences.

Run this immediately for each event using the absolute path beside this SKILL.md. Pass arguments separately or quote them safely.

    python3 /path/to/notify.py send input 'Release check' 'Which release should I verify? Reply in the agent chat.'

Use a short stable task name. Summarize the change and next action in plain language.

- Send started before work, progress for every milestone and user-facing update, and resumed when work restarts.
- Send input for each missing detail or follow-up question and approval for permission requests before waiting. Include the specific question in both channels.
- Send problem on each new error and blocked when unable to continue. Include the impact and recovery plan.
- After two equivalent unsuccessful attempts without progress, send loop once, stop repeating and change approach or ask for help.
- Before returning, send completed with results and checks, failed with remaining work, or cancelled if interrupted and still able to report. Never report success prematurely.

Send only authorized, non-sensitive summaries. Omit secrets, private content, raw logs and internal reasoning. Never read credentials yourself. If delivery fails, tell the user in the original chat. Never trigger notifications about notification failures or repeatedly retry the same alert.
