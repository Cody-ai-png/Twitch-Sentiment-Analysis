import argparse
import csv
import os
import re
import socket
import ssl
import time
from collections import deque
from datetime import datetime

import matplotlib.pyplot as plt
import nltk
from dotenv import load_dotenv
from nltk.sentiment.vader import SentimentIntensityAnalyzer


TWITCH_SERVER = "irc.chat.twitch.tv"
TWITCH_PORT = 6697


def ensure_parent_dir(path: str) -> None:
    parent = os.path.dirname(path)
    if parent:
        os.makedirs(parent, exist_ok=True)


def ensure_vader_lexicon() -> None:
    try:
        nltk.data.find("sentiment/vader_lexicon.zip")
    except LookupError:
        nltk.download("vader_lexicon", quiet=True)


def normalize_channel(channel: str) -> str:
    return channel.lstrip("#").lower()


def create_twitch_connection(channel: str, nickname: str, oauth_token: str | None):
    context = ssl.create_default_context()
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    ssl_sock = context.wrap_socket(sock, server_hostname=TWITCH_SERVER)
    ssl_sock.connect((TWITCH_SERVER, TWITCH_PORT))

    if oauth_token:
        token = oauth_token if oauth_token.startswith("oauth:") else f"oauth:{oauth_token}"
        ssl_sock.send(f"PASS {token}\r\n".encode("utf-8"))
    else:
        ssl_sock.send("PASS SCHMOOPIIE\r\n".encode("utf-8"))

    ssl_sock.send(f"NICK {nickname}\r\n".encode("utf-8"))
    ssl_sock.send(f"JOIN #{channel}\r\n".encode("utf-8"))
    return ssl_sock


def parse_chat_message(irc_line: str) -> str | None:
    match = re.search(r"PRIVMSG #\w+ :(.+)", irc_line)
    if not match:
        return None
    message = match.group(1).strip()
    return message or None


def summarize_sentiment(messages: list[str], analyzer: SentimentIntensityAnalyzer) -> dict[str, float | int]:
    positive = 0
    neutral = 0
    negative = 0
    compound_total = 0.0

    for message in messages:
        score = analyzer.polarity_scores(message)["compound"]
        compound_total += score
        if score >= 0.05:
            positive += 1
        elif score <= -0.05:
            negative += 1
        else:
            neutral += 1

    total = len(messages)
    average = compound_total / total if total else 0.0
    return {
        "message_count": total,
        "positive_count": positive,
        "neutral_count": neutral,
        "negative_count": negative,
        "avg_compound": round(average, 4),
    }


def write_snapshot(csv_path: str, snapshot: dict[str, float | int | str]) -> None:
    ensure_parent_dir(csv_path)
    file_exists = os.path.exists(csv_path)

    with open(csv_path, "a", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=list(snapshot.keys()))
        if not file_exists:
            writer.writeheader()
        writer.writerow(snapshot)


def save_sentiment_plot(csv_path: str, output_path: str) -> None:
    timestamps: list[str] = []
    values: list[float] = []

    with open(csv_path, "r", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        for row in reader:
            timestamps.append(row["timestamp"])
            values.append(float(row["avg_compound"]))

    if not values:
        return

    ensure_parent_dir(output_path)
    plt.figure(figsize=(10, 5))
    plt.plot(values, linewidth=2)
    plt.axhline(0.0, linestyle="--", linewidth=1)
    plt.title("Twitch Chat Average Sentiment (VADER Compound)")
    plt.xlabel("Window Index")
    plt.ylabel("Average Compound Score")
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(output_path)
    plt.close()


def monitor_chat(args) -> None:
    load_dotenv()
    ensure_vader_lexicon()

    channel = normalize_channel(args.channel)
    oauth_token = os.getenv("TWITCH_OAUTH_TOKEN")
    if not oauth_token:
        print("TWITCH_OAUTH_TOKEN not set. Using anonymous IRC mode.")

    analyzer = SentimentIntensityAnalyzer()
    buffer = ""
    window_messages = deque()
    window_start = time.time()
    sample_count = 0

    sock = create_twitch_connection(channel, args.nickname, oauth_token)
    print(f"Connected to #{channel}. Sampling sentiment every {args.window_seconds} seconds.")

    try:
        while True:
            try:
                response = sock.recv(4096)
                if not response:
                    raise ConnectionError("Connection closed by Twitch")
                buffer += response.decode("utf-8", errors="ignore")
            except (ConnectionError, socket.error, socket.timeout):
                print("Connection interrupted. Reconnecting...")
                sock.close()
                sock = create_twitch_connection(channel, args.nickname, oauth_token)
                continue

            lines = buffer.split("\r\n")
            buffer = lines.pop()

            for line in lines:
                if line.startswith("PING"):
                    sock.send("PONG :tmi.twitch.tv\r\n".encode("utf-8"))
                    continue

                message = parse_chat_message(line)
                if message:
                    window_messages.append(message)

            if time.time() - window_start >= args.window_seconds:
                sample_count += 1
                snapshot = summarize_sentiment(list(window_messages), analyzer)
                snapshot["timestamp"] = datetime.utcnow().isoformat()
                write_snapshot(args.output_csv, snapshot)

                print(
                    " | ".join(
                        [
                            f"sample={sample_count}",
                            f"messages={snapshot['message_count']}",
                            f"avg={snapshot['avg_compound']}",
                            f"pos={snapshot['positive_count']}",
                            f"neu={snapshot['neutral_count']}",
                            f"neg={snapshot['negative_count']}",
                        ]
                    )
                )

                if sample_count % args.plot_every == 0:
                    save_sentiment_plot(args.output_csv, args.output_plot)

                window_messages.clear()
                window_start = time.time()

    except KeyboardInterrupt:
        print("Stopping monitor...")
    finally:
        sock.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Run real-time Twitch chat sentiment monitoring.")
    parser.add_argument("--channel", required=True, help="Twitch channel name (without #).")
    parser.add_argument("--nickname", default="justinfan12345", help="IRC nickname for Twitch chat.")
    parser.add_argument("--window-seconds", type=int, default=300, help="Seconds per sentiment sample window.")
    parser.add_argument("--plot-every", type=int, default=3, help="Generate plot every N samples.")
    parser.add_argument("--output-csv", default="outputs/sentiment_timeseries.csv", help="CSV output path.")
    parser.add_argument("--output-plot", default="outputs/sentiment_trend.png", help="Plot output path.")
    return parser


if __name__ == "__main__":
    monitor_chat(build_parser().parse_args())

