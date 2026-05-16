import csv
import io
import os
import unicodedata


CSV_BUCKET = os.environ.get("CSV_BUCKET", "")
CSV_KEY = os.environ.get("CSV_KEY", "downtown_npc_dialogue.csv")
LOCAL_CSV_PATH = os.environ.get("LOCAL_CSV_PATH", "aws/downtown_npc_dialogue.csv")
DEFAULT_KEYWORD = os.environ.get("DEFAULT_KEYWORD", "default")
STOP_WORDS = {
    "about",
    "does",
    "what",
    "when",
    "where",
    "which",
    "with",
    "your",
}


def normalize(text):
    if not text:
        return ""

    text = str(text).lower().strip()
    text = unicodedata.normalize("NFD", text)
    text = "".join(char for char in text if unicodedata.category(char) != "Mn")
    return "".join(char if char.isalnum() or char.isspace() else " " for char in text)


def read_csv_text():
    if CSV_BUCKET:
        import boto3

        s3 = boto3.client("s3")
        response = s3.get_object(Bucket=CSV_BUCKET, Key=CSV_KEY)
        return response["Body"].read().decode("utf-8-sig")

    # Local fallback for testing before uploading the CSV to S3.
    with open(LOCAL_CSV_PATH, "r", encoding="utf-8-sig") as csv_file:
        return csv_file.read()


def load_rows():
    csv_text = read_csv_text()
    reader = csv.DictReader(io.StringIO(csv_text))
    return list(reader)


def extract_slot_values(event):
    intent = event.get("sessionState", {}).get("intent", {})
    slots = intent.get("slots") or {}
    values = []

    for slot in slots.values():
        if not slot:
            continue

        value = slot.get("value") or {}
        for key in ("interpretedValue", "originalValue", "resolvedValues"):
            item = value.get(key)
            if isinstance(item, list):
                values.extend(str(part) for part in item if part)
            elif item:
                values.append(str(item))

    return values


def get_search_text(event):
    parts = [event.get("inputTranscript", "")]
    parts.extend(extract_slot_values(event))
    return " ".join(part for part in parts if part)


def get_default_response(rows):
    for row in rows:
        if normalize(row.get("mot_cle", "")) == normalize(DEFAULT_KEYWORD):
            return row.get("reponse", "")

    return "I do not understand you. Ask the pigeon council."


def find_answer(user_text):
    rows = load_rows()
    user_text_normalized = normalize(user_text)
    default_response = get_default_response(rows)

    if not user_text_normalized:
        return default_response

    for row in rows:
        keyword = normalize(row.get("mot_cle", ""))
        if keyword and keyword != normalize(DEFAULT_KEYWORD) and keyword == user_text_normalized:
            return row.get("reponse", default_response)

    for row in rows:
        keyword = normalize(row.get("mot_cle", ""))
        if keyword and keyword != normalize(DEFAULT_KEYWORD) and keyword_matches(keyword, user_text_normalized):
            return row.get("reponse", default_response)

    for row in rows:
        question = normalize(row.get("question", ""))
        question_words = [
            word.strip(".,!?;:")
            for word in question.split()
            if len(word.strip(".,!?;:")) > 3
            and word.strip(".,!?;:") not in STOP_WORDS
        ]

        if any(word in user_text_normalized for word in question_words):
            return row.get("reponse", default_response)

    return default_response


def keyword_matches(keyword, user_text):
    if " " in keyword:
        return keyword in user_text

    return keyword in user_text.split()


def build_response(intent_name, message):
    return {
        "sessionState": {
            "dialogAction": {
                "type": "Close"
            },
            "intent": {
                "name": intent_name,
                "state": "Fulfilled"
            },
        },
        "messages": [
            {
                "contentType": "PlainText",
                "content": message,
            }
        ],
    }


def lambda_handler(event, context):
    intent_name = (
        event.get("sessionState", {})
        .get("intent", {})
        .get("name", "UnknownIntent")
    )
    user_text = get_search_text(event)
    answer = find_answer(user_text)

    return build_response(intent_name, answer)
