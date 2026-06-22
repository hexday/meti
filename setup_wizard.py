"""
MeTi First-Run Setup Wizard — Collects 4 API keys
"""

import os, re, sys
from pathlib import Path

if sys.version_info < (3, 11):
    print(f"MeTi requires Python 3.11+. You have {sys.version}")
    sys.exit(1)

ENV_PATH = Path(__file__).parent / ".env"
_TOKEN_RE = re.compile(r"^\d+:[A-Za-z0-9_-]+$")


def _colored(text, color):
    if not sys.stdout.isatty(): return text
    c = {"green":"\033[92m","yellow":"\033[93m","red":"\033[91m","cyan":"\033[96m","bold":"\033[1m","end":"\033[0m"}
    return f"{c.get(color,'')}{text}{c['end']}"

def _ask(prompt, required=True, default="", validator=None):
    while True:
        d = f"{_colored('?','yellow')} {prompt}" + (f" [{default}]: " if default else ": ")
        try: value = input(d).strip()
        except (KeyboardInterrupt, EOFError): print(); raise KeyboardInterrupt
        if not value and default: value = default
        if not value and required: print(_colored("  Required.", "red")); continue
        if validator and value:
            ok, msg = validator(value)
            if not ok: print(_colored(f"  {msg}", "red")); continue
        return value

def _vtoken(v):
    return (True,"") if _TOKEN_RE.match(v) else (False, "Invalid format. Expected: 123456789:ABCDefgh")
def _vkey(v):
    return (True,"") if len(v)>=5 else (False, "Too short")
def _vid(v):
    try:
        ids=[int(x.strip()) for x in v.split(",") if x.strip()]
        return (True,"") if ids else (False, "Need at least one ID")
    except ValueError: return (False, "Numbers only, comma-separated")

def needs_setup(): return not ENV_PATH.exists()

def run_wizard():
    print()
    print(_colored("══════════════════════════════════════════", "cyan"))
    print(_colored("   MeTi v2.3 – First Run Setup", "bold"))
    print(_colored("══════════════════════════════════════════", "cyan"))
    print()

    try:
        bot_token = _ask("Telegram Bot Token", validator=_vtoken)
        admin_ids = _ask("Admin Telegram ID(s)", validator=_vid)

        print()
        print(_colored("  API Keys (at least 1, up to 4):", "cyan"))
        key1 = _ask("OpenRouter API Key 1", validator=_vkey)
        key2 = _ask("OpenRouter API Key 2 (Enter to skip)", required=False, default="")
        key3 = _ask("OpenRouter API Key 3 (Enter to skip)", required=False, default="")
        key4 = _ask("OpenRouter API Key 4 (Enter to skip)", required=False, default="")

        print()
        print(_colored("  Optional:", "cyan"))
        bot_username = _ask("Bot username", required=False, default="MeTi_bot")
        thinker = _ask("Thinker model (lightweight)", required=False, default="meta-llama/llama-3.3-70b-instruct:free")
        responder = _ask("Responder model (powerful)", required=False, default="qwen/qwen3-235b-a22b")

        ids_str = "[" + ",".join(str(int(x.strip())) for x in admin_ids.split(",") if x.strip()) + "]"

        lines = [
            "# MeTi Configuration", "",
            f"BOT_TOKEN={bot_token}",
            f"BOT_USERNAME={bot_username}",
            f"ADMIN_IDS={ids_str}", "",
            f"OPENROUTER_API_KEY={key1}",
        ]
        if key2: lines.append(f"OPENROUTER_API_KEY_2={key2}")
        if key3: lines.append(f"OPENROUTER_API_KEY_3={key3}")
        if key4: lines.append(f"OPENROUTER_API_KEY_4={key4}")
        lines += [
            "", f"THINKER_MODEL={thinker}",
            f'RESPONDER_MODELS=["{responder}"]',
            "AI_TEMPERATURE=0.85", "AI_MAX_TOKENS=512", "",
            "SCHEDULER_TIMEZONE=Asia/Tehran", "LOG_LEVEL=INFO",
        ]

        with open(ENV_PATH, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

        key_count = sum(1 for k in [key1,key2,key3,key4] if k)
        print()
        print(_colored(f"  ✅ .env created with {key_count} API key(s)!", "green"))
        return True
    except KeyboardInterrupt:
        print(_colored("\n  Cancelled.", "red"))
        return False

if __name__ == "__main__":
    if not run_wizard(): sys.exit(1)
