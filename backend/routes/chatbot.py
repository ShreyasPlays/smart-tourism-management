"""
Hybrid ML + RAG Chatbot API:
  GET  /api/chat/status  - active ML model, RAG index count, and LLM mode
  POST /api/chat         - answer project or travel questions
"""
from flask import Blueprint, jsonify, request

from services import chatbot as bot
from utils.auth import optional_user
from utils.validators import Validator

bp = Blueprint("chatbot", __name__, url_prefix="/api/chat")


@bp.get("/status")
def chat_status():
    context = (request.args.get("context") or "user").strip().lower()
    if context not in ("admin", "user"):
        context = "user"
    return jsonify(bot.status(context=context))


@bp.post("")
def chat():
    body = request.get_json(silent=True) or {}
    v = Validator(body)
    message = v.string("message", min_len=1, max_len=1000)
    v.check()

    context = str(body.get("context") or "user").strip().lower()
    if context not in ("admin", "user"):
        context = "user"

    history = body.get("history")
    if not isinstance(history, list):
        history = []

    user = optional_user()
    return jsonify(bot.answer(message, user=user, history=history, context=context))
