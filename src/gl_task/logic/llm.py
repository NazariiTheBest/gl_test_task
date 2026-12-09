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


def stream_answer(prompt, history, reminder):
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
        "content": last["content"] + "\n\n" + reminder
    })

    try:
        for part in client.chat(MODEL, messages, stream=True, think=False, options={"num_ctx": CONTEXT}):
            yield part.message.content
    except (httpx.HTTPError, ollama.ResponseError):
        raise ConnectionError("Ollama does not answer")