# 🤖 MeTi v2 – رفیق هوشمند تلگرامی

<div align="center">

**MeTi is NOT an AI assistant. MeTi is your Persian AI Friend.**

`v2.0` – Social Personality Release

</div>

---

## What's New in v2

| Feature | Description |
|---------|-------------|
| 🧠 **Social Learning** | Learns Persian cultural patterns without storing personal data |
| 👋 **Presence Engine** | Detects returning users, follows up on unfinished topics |
| 🎭 **Micro Reactions** | Short human reactions: "عه 👀", "نه بابا", "ایول" |
| ⚙️ **Feature Toggles** | Enable/disable any feature from admin panel |
| 🎪 **Meme Culture** | Persian internet culture awareness |
| 😏 **Humor Policy** | Mature humor support with safety boundaries |
| 🧙 **Setup Wizard** | First-run interactive configuration |
| 🚀 **Deployment Scripts** | run.sh, install.sh, run.bat, install.bat |
| 📊 **Enhanced Admin** | Memory stats, feature toggles, social learning stats |
| 🔄 **Hot Reload** | Reload all 10 personality files without restart |

---

## Architecture

```
MeTi/
├── main.py                        # Entry point + setup wizard
├── setup_wizard.py                # First-run CLI wizard
├── setup.py                       # Package setup
├── config/
│   └── main.py                    # Pydantic settings + feature toggles
├── core/
│   ├── brain.py                   # Central AI engine
│   ├── memory.py                  # Long-term memory
│   ├── personality.py             # 10-file personality loader
│   ├── friendship.py              # Friendship progression
│   ├── task_detector.py           # Task extraction
│   ├── scheduler.py               # Reminder delivery
│   ├── group_engine.py            # Group Social Engine (5 components)
│   ├── presence.py                # Presence & follow-up engine
│   └── social_learning.py         # Cultural pattern learning
├── bot/
│   ├── handlers/                  # Start, Chat, Group, Callbacks, Admin
│   ├── middlewares/               # User, RateLimit, ForceJoin
│   ├── filters/                   # Admin, Group, Private
│   └── keyboards/                 # All inline keyboards
├── database/
│   ├── models.py                  # SQLAlchemy models
│   ├── session.py                 # Async session management
│   └── repositories/             # 6 data access classes
├── personality/                   # 10 YAML personality files
│   ├── core.yaml                  # Base personality
│   ├── slang.yaml                 # Persian slang
│   ├── roast.yaml                 # Friendly roasts
│   ├── gaming.yaml                # Gaming culture
│   ├── student.yaml               # Student culture
│   ├── programmer.yaml            # Programming culture
│   ├── reactions.yaml             # Micro reactions + presence + humor
│   ├── memes.yaml                 # Internet/meme culture
│   ├── group.yaml                 # Group social config (12 weights)
│   └── forbidden_words.yaml       # Content moderation
├── prompts/                       # AI system prompts
├── data/
│   └── social_patterns.json       # Learned cultural patterns
├── Dockerfile + docker-compose.yml
├── run.sh / run.bat
├── install.sh / install.bat
└── requirements.txt
```

## Quick Start

### Option 1: Auto Setup
```bash
cd MeTi
./install.sh    # creates venv + installs deps
./run.sh        # setup wizard runs if no .env exists
```

### Option 2: Docker
```bash
cp .env.example .env
# Edit .env with your tokens
docker-compose up -d
```

### Option 3: Manual
```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python main.py  # wizard runs automatically
```

## Core Systems

### 🧠 Memory System
Extracts and stores: name, city, goals, habits, interests, projects, relationships. Retrieves only relevant memories per request.

### ❤️ Friendship System
Score 0–100 across 5 levels. Adapts personality: humor, sarcasm, slang, initiative.

### 👥 Group Social Engine
5 components: MessageObserver (12 signals), ParticipationGate (6 safety checks), ContextBuilder, MemoryTracker, Orchestrator. Never spams, never dominates.

### 👋 Presence Engine
Detects returning users after absence. Generates natural greetings. Proactively follows up on unfinished topics.

### 📚 Social Learning
Extracts cultural language patterns (e.g. "دمت گرم" → approval). Never stores personal data. Only phrase→tag pairs.

### 🎭 Humanization
Micro reactions: sometimes just "عه 👀" or "😐" instead of a full answer.

## Admin Panel

Access via `/admin` in Telegram. Features:
- 📊 Statistics (users, active, model)
- 🧠 Memory & learning stats
- ⚙️ Feature toggles (on/off any feature)
- 📨 Broadcast messages
- 📢 Ad management
- 🔗 Forced channels
- 🤖 Model switching
- 🔄 Hot reload personality

## Tech Stack

| Component | Technology |
|-----------|-----------|
| Language | Python 3.12+ |
| Telegram | Aiogram 3.x |
| Database | PostgreSQL + SQLAlchemy |
| AI | OpenRouter (Qwen, DeepSeek, Mistral) |
| Scheduling | APScheduler |
| Config | Pydantic Settings |
| Deployment | Docker Compose |

---

<div align="center">

**Built with ❤️ for the Persian Telegram community**

</div>
