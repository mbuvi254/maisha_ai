"""Chat UI and JSON endpoints; only identity and active chat IDs live in cookies."""
import os
import secrets
from flask import Blueprint, abort, jsonify, redirect, render_template, request, session, url_for
from app.models.translation_model import TranslationModel
from app.services.chat_service import ChatService
from app.services.openrouter_service import OpenRouterService
from app.middleware.auth import require_chat_owner

bp = Blueprint("chat", __name__)


def get_service():
    return ChatService()


def chat_summary(row):
    return {"id": row[0], "title": row[4], "pinned": bool(row[5])}


def current_messages(service):
    chat_id = session.get("current_chat_id")
    if not chat_id:
        return []
    require_chat_owner(chat_id)
    return service.load_chat_to_session(chat_id)["messages"]


@bp.before_request
def protect_writes():
    session.setdefault("csrf_token", secrets.token_urlsafe(32))
    if request.method in ("POST", "PATCH", "DELETE"):
        token = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
        if not secrets.compare_digest(token, session["csrf_token"]):
            return jsonify(error="Your session changed. Refresh the page and try again."), 403


@bp.route("/", methods=["GET", "POST"])
def chat():
    if request.method == "POST":
        return send_message()
    # Discard legacy cookie histories; database history is the source of truth.
    session.pop("messages", None)
    session.pop("api_messages", None)
    service = get_service()
    return render_template("index.html", initial_state={
        "messages": current_messages(service),
        "chats": [chat_summary(row) for row in service.get_user_chats(session["user_id"])],
        "chat_id": session.get("current_chat_id"),
        "model": os.getenv("OPENROUTER_MODEL", "~recursive/flint-latest:free"),
        "csrf_token": session["csrf_token"],
    })


@bp.post("/api/messages")
def send_message():
    data = request.get_json(silent=True) if request.is_json else request.form
    if not isinstance(data, dict) and request.is_json:
        return jsonify(error="Send a message object."), 400
    message = (data or {}).get("message", "")
    if not isinstance(message, str) or not message.strip():
        return jsonify(error="Enter a message first."), 400
    message = message.strip()
    if len(message) > 32000:
        return jsonify(error="Please keep messages under 32,000 characters."), 400
    chat_id = session.get("current_chat_id")
    if request.is_json and (data or {}).get("chat_id") != chat_id:
        return jsonify(error="The active chat changed in another tab. Refresh before sending."), 409
    service = get_service()
    if chat_id:
        require_chat_owner(chat_id)
        history = service.get_chat_messages_for_api(chat_id)
    else:
        history = []
    result = OpenRouterService().complete(history + [{"role": "user", "content": message}])
    answer = result["choices"][0]["message"]
    if not isinstance(answer.get("content"), str) or not answer["content"].strip():
        from app.services.openrouter_service import ProviderError
        raise ProviderError("The model returned an empty answer. Please try again.")
    chat_id = service.save_turn(chat_id, session["user_id"], message, answer, len(history))
    if chat_id is None:
        return jsonify(error="This chat changed while the answer was being generated. Refresh and try again."), 409
    session["current_chat_id"] = chat_id
    session.pop("messages", None)
    session.pop("api_messages", None)
    return jsonify(chat_id=chat_id, messages=service.load_chat_to_session(chat_id)["messages"],
                   chats=[chat_summary(row) for row in service.get_user_chats(session["user_id"])])


@bp.post("/new")
def new_chat():
    session.pop("current_chat_id", None)
    session.pop("messages", None)
    session.pop("api_messages", None)
    if request.is_json:
        return jsonify(success=True)
    return redirect(url_for("chat.chat"))


@bp.get("/load/<chat_id>")
def load_chat(chat_id):
    require_chat_owner(chat_id)
    session["current_chat_id"] = chat_id
    return redirect(url_for("chat.chat"))


@bp.post("/delete/<chat_id>")
def delete_chat(chat_id):
    require_chat_owner(chat_id)
    get_service().delete_chat(chat_id)
    if session.get("current_chat_id") == chat_id:
        session.pop("current_chat_id", None)
    if request.is_json:
        return jsonify(success=True)
    return redirect(url_for("chat.chat"))


@bp.post("/rename/<chat_id>")
def rename_chat(chat_id):
    require_chat_owner(chat_id)
    data = request.get_json(silent=True) or {}
    title = data.get("title") if isinstance(data, dict) else None
    if not isinstance(title, str) or not 1 <= len(title.strip()) <= 255:
        return jsonify(error="Use a title between 1 and 255 characters."), 400
    get_service().update_chat(chat_id, title=title.strip())
    return jsonify(success=True)


@bp.get("/chats")
def list_chats():
    return jsonify(chats=[chat_summary(row) for row in get_service().get_user_chats(session["user_id"])])


@bp.post('/api/speech')
def speech():
    from flask import Response
    from app.services.speech_service import VOICES, SpeechUnavailable, synthesize
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return jsonify(error='Send a speech request object.'), 400
    text, voice = data.get('text'), data.get('voice')
    rate, pitch = data.get('rate', 0), data.get('pitch', 0)
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 3000:
        return jsonify(error='Speech requires between 1 and 3,000 characters.'), 400
    if not isinstance(voice, str) or voice not in VOICES:
        return jsonify(error='Choose a supported Kenyan English or Kiswahili voice.'), 400
    if type(rate) is not int or not -50 <= rate <= 100 or type(pitch) is not int or not -50 <= pitch <= 50:
        return jsonify(error='Invalid speech speed or pitch.'), 400
    try:
        audio = synthesize(text.strip(), voice, rate, pitch)
    except SpeechUnavailable as error:
        return jsonify(error=str(error)), 503
    return Response(audio, mimetype='audio/mpeg', headers={'Cache-Control': 'no-store', 'X-Content-Type-Options': 'nosniff'})


@bp.post('/api/translate')
def translate():
    from app.services.translation_service import TranslationError, TranslationService
    data = request.get_json(silent=True)
    text = data.get('text') if isinstance(data, dict) else None
    if not isinstance(text, str) or not 1 <= len(text.strip()) <= 6000:
        return jsonify(error='Enter between 1 and 6,000 characters of English text.'), 400
    try:
        service = TranslationService()
        translated = service.translate(text.strip())
    except TranslationError as error:
        return jsonify(error=str(error)), error.status_code
    translation_id = TranslationModel().save(session['user_id'], text.strip(), translated, service.provider)
    return jsonify(id=translation_id, text=translated, source_text=text.strip(), source='en', target='sw', provider=service.provider, saved=True)


@bp.get('/api/translations')
def saved_translations():
    query = request.args.get('q', '').strip()
    offset = request.args.get('offset', '0')
    if len(query) > 200 or not offset.isdecimal() or len(offset) > 6 or int(offset) > 100000:
        return jsonify(error='Invalid translation search or page.'), 400
    rows, has_more = TranslationModel().list(session['user_id'], query, int(offset))
    response = jsonify(translations=rows, has_more=has_more, next_offset=int(offset) + len(rows))
    response.headers['Cache-Control'] = 'no-store'
    return response


@bp.get('/api/translations/<translation_id>')
def saved_translation(translation_id):
    row = TranslationModel().get(session['user_id'], translation_id)
    if row is None:
        return jsonify(error='Translation not found.'), 404
    response = jsonify(row)
    response.headers['Cache-Control'] = 'no-store'
    return response
