# Twitch Chat Sentiment Monitor

Python project for collecting Twitch chat messages and analyzing sentiment over time using NLTK VADER.

## Overview

This repository demonstrates a lightweight end-to-end sentiment workflow:
- ingest live Twitch IRC chat messages
- compute rolling sentiment summaries
- persist time-series metrics to CSV
- generate trend plots for quick inspection

The project is designed as a monitoring and analysis tool for portfolio/demo purposes.

## Key Features

- Real-time Twitch chat ingestion over secure IRC (`SSL`, port `6697`)
- Optional anonymous mode when no OAuth token is provided
- Rotating chat log capture for offline analysis
- Sentiment scoring with VADER (`positive`, `neutral`, `negative`, `avg compound`)
- CSV output and PNG trend plot generation

## Tech Stack

- Python 3.10+
- `nltk` (VADER sentiment analyzer)
- `matplotlib` (plotting)
- `python-dotenv` (environment variable loading)

## Project Structure

- `main.py` — real-time sentiment monitor (live Twitch -> windowed sentiment -> CSV/plot)
- `twitch_scrape.py` — chat logger with rotating output files
- `analyze_sentiment.py` — standalone analysis for a saved chat log
- `.env.example` — configuration template

## Setup

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Create `.env` from `.env.example` (optional):

```bash
TWITCH_OAUTH_TOKEN=
```

If `TWITCH_OAUTH_TOKEN` is empty, scripts use anonymous IRC mode.

## How to Run

### 1) Real-time sentiment monitoring

```bash
python main.py --channel <channel_name>
```

Optional flags:
- `--window-seconds` (default: `300`)
- `--plot-every` (default: `3`)
- `--output-csv` (default: `outputs/sentiment_timeseries.csv`)
- `--output-plot` (default: `outputs/sentiment_trend.png`)

### 2) Chat logging only

```bash
python twitch_scrape.py --channel <channel_name> --echo
```

Optional flags include `--rotate-seconds` and `--output-dir`.

### 3) Analyze an existing chat log

```bash
python analyze_sentiment.py --chat-log outputs/chat_logs/<log_file>.txt
```

## Notes and Limitations

- VADER is a lexical sentiment model and can miss Twitch-specific sarcasm/slang nuance.
- Message volume varies significantly by channel and stream context.
- Anonymous IRC access behavior can change based on Twitch platform policies.
