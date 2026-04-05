import argparse

import nltk
from nltk.sentiment.vader import SentimentIntensityAnalyzer


def ensure_vader_lexicon() -> None:
    try:
        nltk.data.find("sentiment/vader_lexicon.zip")
    except LookupError:
        nltk.download("vader_lexicon", quiet=True)


def summarize_lines(lines: list[str], analyzer: SentimentIntensityAnalyzer) -> dict[str, float | int]:
    positive = 0
    neutral = 0
    negative = 0
    compound_total = 0.0

    for line in lines:
        score = analyzer.polarity_scores(line)["compound"]
        compound_total += score
        if score >= 0.05:
            positive += 1
        elif score <= -0.05:
            negative += 1
        else:
            neutral += 1

    total = len(lines)
    average = compound_total / total if total else 0.0
    return {
        "message_count": total,
        "positive_count": positive,
        "neutral_count": neutral,
        "negative_count": negative,
        "avg_compound": round(average, 4),
    }


def analyze_chat_log(chat_log_file: str) -> dict[str, float | int]:
    ensure_vader_lexicon()
    analyzer = SentimentIntensityAnalyzer()

    with open(chat_log_file, "r", encoding="utf-8") as file:
        lines = [line.strip() for line in file if line.strip()]

    return summarize_lines(lines, analyzer)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run sentiment analysis for a saved Twitch chat log file.")
    parser.add_argument("--chat-log", required=True, help="Path to a UTF-8 text file with one chat message per line.")
    args = parser.parse_args()

    result = analyze_chat_log(args.chat_log)
    print(
        " | ".join(
            [
                f"messages={result['message_count']}",
                f"avg={result['avg_compound']}",
                f"pos={result['positive_count']}",
                f"neu={result['neutral_count']}",
                f"neg={result['negative_count']}",
            ]
        )
    )


if __name__ == "__main__":
    main()
