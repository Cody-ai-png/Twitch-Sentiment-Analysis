import argparse
import os
import re
import socket
import ssl
import time
from datetime import datetime

from dotenv import load_dotenv


TWITCH_SERVER = "irc.chat.twitch.tv"
TWITCH_PORT = 6697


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


def open_log_file(output_dir: str):
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    file_path = os.path.join(output_dir, f"chat_log_{timestamp}.txt")
    file_handle = open(file_path, "a", encoding="utf-8")
    print(f"Logging messages to {file_path}")
    return file_handle


def run_logger(args) -> None:
    load_dotenv()
    channel = normalize_channel(args.channel)
    oauth_token = os.getenv("TWITCH_OAUTH_TOKEN")
    if not oauth_token:
        print("TWITCH_OAUTH_TOKEN not set. Using anonymous IRC mode.")

    log_file = open_log_file(args.output_dir)
    rotation_started = time.time()

    sock = create_twitch_connection(channel, args.nickname, oauth_token)
    print(f"Connected to #{channel}. Press Ctrl+C to stop.")

    buffer = ""

    try:
        while True:
            if time.time() - rotation_started >= args.rotate_seconds:
                log_file.close()
                log_file = open_log_file(args.output_dir)
                rotation_started = time.time()

            response = sock.recv(4096)
            if not response:
                raise ConnectionError("Connection closed by Twitch")

            buffer += response.decode("utf-8", errors="ignore")
            lines = buffer.split("\r\n")
            buffer = lines.pop()

            for line in lines:
                if line.startswith("PING"):
                    sock.send("PONG :tmi.twitch.tv\r\n".encode("utf-8"))
                    continue

                message = parse_chat_message(line)
                if message:
                    log_file.write(message + "\n")
                    log_file.flush()
                    if args.echo:
                        print(message)

    except KeyboardInterrupt:
        print("Stopping logger...")
    finally:
        log_file.close()
        sock.close()


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Collect Twitch chat messages into rotating log files.")
    parser.add_argument("--channel", required=True, help="Twitch channel name (without #).")
    parser.add_argument("--nickname", default="justinfan12345", help="IRC nickname for Twitch chat.")
    parser.add_argument("--output-dir", default="outputs/chat_logs", help="Directory for chat log files.")
    parser.add_argument("--rotate-seconds", type=int, default=1800, help="Log file rotation interval in seconds.")
    parser.add_argument("--echo", action="store_true", help="Print messages to console while logging.")
    return parser


if __name__ == "__main__":
    run_logger(build_parser().parse_args())