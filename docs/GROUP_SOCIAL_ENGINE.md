# 🧠 MeTi Group Social Engine – Architecture Document

## Overview

The Group Social Engine transforms MeTi from a "respond when mentioned" bot into a **social participant** that observes, understands, remembers, and naturally participates in Persian Telegram group conversations.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Every Group Message                       │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              1. MESSAGE OBSERVER                             │
│                                                              │
│  Scores every message across 12 relevance signals:           │
│                                                              │
│  Signal                  │ Weight │ Example                  │
│  ─────────────────────────┼────────┼────────────────────────  │
│  @MeTi mention           │  100   │ "@MeTi نظرت چیه؟"       │
│  Reply to MeTi           │  100   │ ↩ reply to MeTi msg     │
│  Name called             │   90   │ "داداش متی"              │
│  Direct question         │   75   │ "متی فکر میکنی...؟"     │
│  Inside joke match       │   45   │ matches stored joke      │
│  Memory match            │   40   │ relates to user memory   │
│  User habit match        │   35   │ "خوابم میاد" (known)     │
│  Task opportunity        │   25   │ "امتحان فردا"            │
│  Contains question       │   20   │ any "؟" in text          │
│  User interest match     │   20   │ matches user interests   │
│  Joke opportunity        │   15   │ funny context            │
│  Casual message          │    0   │ random chatter           │
│                                                              │
│  Also detects: serious mood 🚫 | arguments 🚫               │
│                                                              │
│  Output: RelevanceReport(total, signals, trigger_type, ...)  │
└──────────────────────────┬──────────────────────────────────┘
                           │
                           ▼
┌─────────────────────────────────────────────────────────────┐
│              2. PARTICIPATION GATE                           │
│                                                              │
│  Stateful decision engine. Applies safety rules:             │
│                                                              │
│  ┌─ HARD TRIGGERS (always respond) ─────────────────────┐   │
│  │  mention | reply | name | question  (score ≥ 90)     │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌─ SAFETY BLOCKS (never respond) ──────────────────────┐   │
│  │  • Serious mood detected                              │   │
│  │  • Argument detected                                  │   │
│  │  • MeTi was the last speaker (back-to-back)          │   │
│  │  • Cooldown active (< 45 seconds)                    │   │
│  │  • Too few messages since last response (< 4)        │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌─ SOCIAL TRIGGERS (probabilistic) ───────────────────┐    │
│  │  memory/habit/joke at score ≥ 55 → RESPOND           │    │
│  │  memory/habit/joke at 30-55 → ~20% chance            │    │
│  │  organic (no trigger) at ≥ 55 → ~15% chance          │    │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
│  Output: ParticipationDecision(should_respond, reason, hint) │
└──────────────────────────┬──────────────────────────────────┘
                           │
                    ┌──────┴──────┐
                    │  GO / NOGO  │
                    └──────┬──────┘
                           │
              ┌── NO ──────┤────── YES ──┐
              │            │              │
              ▼            │              ▼
         [silence]         │   ┌──────────────────────┐
                           │   │ 3. CONTEXT BUILDER   │
                           │   │                      │
                           │   │ Builds AI prompt:    │
                           │   │ • Recent messages    │
                           │   │ • Inside jokes       │
                           │   │ • User habits        │
                           │   │ • Recurring topics   │
                           │   │ • Response hint      │
                           │   │ • Style rules        │
                           │   └──────────┬───────────┘
                           │              │
                           │              ▼
                           │   ┌──────────────────────┐
                           │   │     BRAIN (AI)        │
                           │   │                      │
                           │   │ Group-specific prompt │
                           │   │ Max 150 tokens       │
                           │   │ 1-2 sentence limit   │
                           │   └──────────┬───────────┘
                           │              │
                           │              ▼
                           │   ┌──────────────────────┐
                           │   │ 4. MEMORY TRACKER    │
                           │   │                      │
                           │   │ Extracts from AI:    │
                           │   │ • New inside jokes   │
                           │   │ • Culture notes      │
                           │   │ • Habit tracking     │
                           │   │                      │
                           │   │ Cleans JSON blocks   │
                           │   │ Records response     │
                           │   │ Prunes buffer        │
                           │   └──────────┬───────────┘
                           │              │
                           │              ▼
                           │        [Send Message]
                           │
                           │   Direct trigger → reply
                           │   Organic trigger → plain msg
```

---

## Data Model

### GroupContext (expanded)

| Column | Type | Purpose |
|--------|------|---------|
| `chat_id` | BigInt | Group chat ID |
| `chat_title` | String | Group name |
| `recurring_topics` | JSON | `[{text, count}, ...]` |
| `inside_jokes` | JSON | `[{text, origin_user, count, created}, ...]` |
| `active_users` | JSON | `{uid: {username, first_name, msg_count, last_seen}}` |
| `user_habits` | JSON | `{uid: [{habit, count}, ...]}` |
| `user_nicknames` | JSON | `{uid: nickname}` |
| `group_culture` | JSON | `["note1", "note2", ...]` |
| `message_count` | Int | Total messages in group |
| `meti_response_count` | Int | How many times MeTi responded |
| `last_meti_response` | DateTime | When MeTi last spoke |

### GroupMessageBuffer (new)

| Column | Type | Purpose |
|--------|------|---------|
| `chat_id` | BigInt | Group chat ID |
| `user_id` | BigInt | Who sent it |
| `username` | String | Their @username |
| `first_name` | String | Their display name |
| `content` | Text | Message text (max 500 chars) |
| `is_reply_to_meti` | Bool | Was this a reply to MeTi? |
| `created_at` | DateTime | When sent |

---

## Configuration

All group behavior is controlled via `personality/group.yaml`:

- **12 relevance weights** (tunable without code changes)
- **8 name triggers** (Persian variations)
- **16 question indicators** (Persian question patterns)
- **6 habit categories** with keyword lists
- **6 reaction types** with templates
- **10 serious mood keywords** (auto-block)
- **5 argument keywords** (auto-block)
- **5 interruption safety rules**
- **Response style constraints** (max sentences, emoji limits)

---

## Response Flow by Trigger Type

| Trigger | Score | Response Style | Reply Type |
|---------|-------|---------------|------------|
| `@mention` | 100 | Normal, address user | Reply |
| `reply` | 100 | Context-aware | Reply |
| `name` | 90 | Acknowledge call | Reply |
| `question` | 165 | Answer concisely | Reply |
| `memory` | 40 | Natural callback | Plain message |
| `habit` | 35-55 | Playful tease | Plain message |
| `joke` | 45 | Inside joke callback | Plain message |
| `organic` | 55+ | One-liner reaction | Plain message |

---

## Safety Mechanisms

1. **Serious mood detection** → 10 keywords → complete silence
2. **Argument detection** → 5 keywords → complete silence
3. **Back-to-back prevention** → never two MeTi messages in a row
4. **Cooldown** → 45 seconds minimum between spontaneous responses
5. **Message spacing** → at least 4 user messages between spontaneous
6. **Token limit** → group responses capped at 150 tokens
7. **Style enforcement** → max 2 sentences, no markdown, no lists
8. **Direct override** → mentions/replies bypass all safety except mood/argument

---

## Example Scenarios

### 1. Direct Mention
```
User: @MeTi نظرت چیه درباره پایتون؟
Score: 100 (mentioned_at) + 20 (contains_question) = 120
Gate: ✅ direct_mention
MeTi: خب پایتون عشقه دیگه 😎
```

### 2. Memory-Based Tease
```
User: باز خوابم میاد
Memory: user always sleeps late
Score: 35 (user_habit_match)
Gate: ✅ probabilistic_habit (20% chance)
MeTi: خب معلومه داش ساعت ۳ هنوز آنلاین بودی 😑
```

### 3. Inside Joke Callback
```
Stored joke: "Ali promised gym 3 months ago"
User (Ali): میرم باشگاه
Score: 45 (inside_joke_match)
Gate: ✅ social_joke
MeTi: این قسمت سریال رو قبلا دیدیم 😏
```

### 4. Serious Mood Block
```
User: دوستم تصادف کرده
Score: 200 (everything)
Gate: ❌ serious_mood
MeTi: [silence]
```

### 5. Back-to-Back Prevention
```
MeTi: [just responded]
User: lol
Score: 45 (joke)
Gate: ❌ back_to_back_prevention
MeTi: [silence]
```

### 6. Organic Participation
```
User: این باگ ۴ ساعته دارم دیباگ میکنم
Score: 20 (contains_question implicit) + 25 (task_opportunity) = 45
+ matches programmer interest = 65
Gate: ✅ organic_participation (15% chance)
MeTi: console.log زدی؟ 😂
```
