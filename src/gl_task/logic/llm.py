import json

import httpx
import ollama

MODEL = "qwen3:8b"
CONTEXT = 8192  # tokens
MAX_HISTORY = 15000  # characters, about 5000 tokens

client = ollama.Client(timeout=120)


def check_ollama():
    try:
        client.show(MODEL)
    except ollama.ResponseError:
        return f"Model {MODEL} is not downloaded. Run `ollama pull {MODEL}` and click Try again."
    except (ConnectionError, httpx.HTTPError):
        return "Ollama is not running. Start it and click Try again."


def cut_history(history):
    # Ollama cuts a long chat silently, so the oldest messages are deleted here (experiments/05)
    history = list(history)
    while len(history) > 1 and sum(len(m["content"]) for m in history) > MAX_HISTORY:
        history.pop(0)
    return history


def decide(prompt, messages, schema, log, name):
    messages = [{"role": "system", "content": prompt}] + cut_history(messages)
    try:
        r = client.chat(MODEL, messages, format=schema, think=False, options={"temperature": 0, "num_ctx": CONTEXT, "num_predict": 400})
    except (httpx.HTTPError, ollama.ResponseError):
        raise ConnectionError("Ollama does not answer")

    # exactly what the model got, for the Under the Hood page
    log.append({
        "type": "call",
        "name": name,
        "messages": messages,
        "tokens": r.prompt_eval_count,
        "reply": r.message.content,
    })
    try:
        return json.loads(r.message.content)
    except json.JSONDecodeError:
        # with the schema it should not happen, but if it does, the bot just answers
        return {"thought": "", "action": "reply"}


def write(prompt, log, name):
    # plain text without the stream, the code checks it before it is shown
    messages = [{"role": "system", "content": prompt}]
    try:
        r = client.chat(MODEL, messages, think=False, options={"num_ctx": CONTEXT})
    except (httpx.HTTPError, ollama.ResponseError):
        raise ConnectionError("Ollama does not answer")

    log.append({
        "type": "call",
        "name": name,
        "messages": messages,
        "tokens": r.prompt_eval_count,
        "reply": r.message.content,
    })
    return r.message.content.strip()


def stream_answer(prompt, history, extra, log):
    history = cut_history(history)
    last = history.pop()
    messages = [
        {
            "role": "system",
            "content": prompt
        }
    ]
    messages += history
    messages.append({
        "role": "user",
        "content": last["content"] + "\n\n" + extra
    })

    reply = ""
    tokens = 0
    try:
        for part in client.chat(MODEL, messages, stream=True, think=False, options={"num_ctx": CONTEXT}):
            reply += part.message.content
            # the last part has the size of the prompt
            if part.done:
                tokens = part.prompt_eval_count
            yield part.message.content
    except (httpx.HTTPError, ollama.ResponseError):
        raise ConnectionError("Ollama does not answer")

    log.append({
        "type": "call",
        "name": "answer",
        "messages": messages,
        "tokens": tokens,
        "reply": reply,
    })