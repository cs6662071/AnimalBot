"""Single user LINE status relay. Run behind a public HTTPS endpoint."""
import os
import threading
import time

from flask import Flask, abort, jsonify, request
from linebot.v3 import WebhookHandler
from linebot.v3.exceptions import InvalidSignatureError
from linebot.v3.messaging import ApiClient, Configuration, MessagingApi, ReplyMessageRequest, TextMessage
from linebot.v3.webhooks import MessageEvent, TextMessageContent

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 1024 * 1024
channel_secret = os.environ["LINE_CHANNEL_SECRET"]
channel_token = os.environ["LINE_CHANNEL_ACCESS_TOKEN"]
owner_id = os.environ["LINE_USER_ID"]
relay_key = os.environ["PET_RELAY_KEY"]
handler = WebhookHandler(channel_secret)
lock = threading.Lock()
snapshot = None
updated = 0


@app.post("/status")
def update_status():
    if request.headers.get("Authorization") != "Bearer " + relay_key:
        abort(401)
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not isinstance(data.get("text"), str):
        abort(400)
    global snapshot, updated
    with lock:
        snapshot, updated = data["text"][:4500], time.time()
    return jsonify(ok=True)


@handler.add(MessageEvent, message=TextMessageContent)
def on_message(event):
    if (event.source.type != "user" or getattr(event.source, "user_id", None) != owner_id
            or event.message.text.strip() != "สถานะ"):
        return
    with lock:
        text, age = snapshot, time.time() - updated
    if text is None or age > 20:
        text = "Pet Helper ออฟไลน์ หรือไม่ได้ส่งสถานะล่าสุด"
    with ApiClient(Configuration(access_token=channel_token)) as client:
        MessagingApi(client).reply_message(ReplyMessageRequest(
            reply_token=event.reply_token, messages=[TextMessage(text=text)]))


@app.post("/callback")
def callback():
    signature = request.headers.get("X-Line-Signature", "")
    try:
        handler.handle(request.get_data(as_text=True), signature)
    except InvalidSignatureError:
        abort(400)
    return "OK"
