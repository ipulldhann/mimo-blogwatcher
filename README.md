# MiMo BlogWatcher 🔍

RSS/Blog monitoring tool with AI-powered summaries using MiMo LLM.

## Features

- **RSS Feed Monitoring** — Continuously monitors RSS/Atom feeds for new entries
- **MiMo AI Summaries** — Generates concise summaries of blog posts using MiMo LLM
- **SQLite Deduplication** — Tracks seen articles to avoid duplicate notifications
- **Multi-channel Delivery** — Push notifications via Telegram and Discord webhooks
- **YAML Configuration** — Easy feed management via `feeds.yaml`
- **Async Architecture** — High-performance async I/O with aiohttp

## Installation

```bash
pip install -e .
# or
pip install -r requirements.txt
```

## Usage

```bash
# Run with default feeds.yaml
python -m blogwatcher --feeds feeds.yaml --interval 300

# Run with custom config
python -m blogwatcher --feeds my_feeds.yaml --interval 600 --db blogwatcher.db

# One-shot mode (fetch once and exit)
python -m blogwatcher --feeds feeds.yaml --once
```

## Configuration

Create a `feeds.yaml` file:

```yaml
feeds:
  - url: https://blog.example.com/rss
    name: Example Blog
    tags: [tech, ai]

  - url: https://another-blog.com/feed
    name: Another Blog
    tags: [web3, crypto]

delivery:
  telegram:
    enabled: true
    bot_token: ${TELEGRAM_BOT_TOKEN}
    chat_id: ${TELEGRAM_CHAT_ID}
  discord:
    enabled: true
    webhook_url: ${DISCORD_WEBHOOK_URL}

mimo:
  api_url: https://opengateway.gitlawb.com/v1/xiaomi-mimo
  model: xiaomi-mimo
  max_tokens: 512
```

## Environment Variables

| Variable | Description |
|----------|-------------|
| `TELEGRAM_BOT_TOKEN` | Telegram bot API token |
| `TELEGRAM_CHAT_ID` | Target Telegram chat ID |
| `DISCORD_WEBHOOK_URL` | Discord webhook URL |
| `MIMO_API_URL` | MiMo API endpoint (optional override) |

## Architecture

```
blogwatcher/
├── __main__.py      # CLI entrypoint
├── core.py          # Main watcher loop
├── feeds.py         # RSS feed fetching & parsing
├── summarizer.py    # MiMo AI summarization client
├── storage.py       # SQLite storage & dedup
├── delivery.py      # Telegram/Discord delivery hooks
└── config.py        # YAML configuration loader
```

## License

MIT
