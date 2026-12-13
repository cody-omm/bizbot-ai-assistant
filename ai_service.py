from email.mime import text

import requests

import config

API_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"

FALLBACK = ("Sorry, our assistant is unavailable right now. "
            "Please use the Contact Us form and our team will reply soon.")


def build_system_prompt(knowledge):
    """Turn knowledge.json into instructions that tell the model who it is."""
    lines = [
        f"You are the friendly assistant of {knowledge['company']}.",
        f"About us: {knowledge['about']}",
        f"Contact: {knowledge['contact']}",
        "Courses and services:",
    ]
    for c in knowledge["courses"]:
        lines.append(f"- {c['name']} | {c['duration']} | {c['fee']} | {c['description']}")
    lines += [
        "Rules: answer only using the information above. Keep answers short and clear.",
        "If you do not know something, say so and suggest the Contact Us form.",
        "Encourage interested users to submit the lead form.",
    ]
    return "\n".join(lines)


def get_reply(history, knowledge):
    """history = list of {"role": "user" or "assistant", "content": "..."}.
    Returns (ok, text). ok=False means text is an error message for the user."""
    if not config.GEMINI_API_KEY:
        return False, "The AI service is not configured yet (missing API key)."

    contents = [
        {"role": "user" if m["role"] == "user" else "model",
         "parts": [{"text": m["content"]}]}
        for m in history
    ]
    payload = {
        "system_instruction": {"parts": [{"text": build_system_prompt(knowledge)}]},
        "contents": contents,
    }
    url = API_URL.format(model=config.GEMINI_MODEL)
    headers = {"x-goog-api-key": config.GEMINI_API_KEY, "Content-Type": "application/json"}

    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=25)
        resp.raise_for_status()
        data = resp.json()
        parts = data["candidates"][0]["content"]["parts"]
        text = "".join(p.get("text", "") for p in parts if not p.get("thought"))
        return True, text.strip() or "Sorry, I could not generate a reply. Please try again."
    except requests.exceptions.Timeout:
        return False, "The assistant took too long to respond. Please try again."
    except requests.exceptions.HTTPError:
        if resp.status_code == 429:
            return False, "The assistant is busy (free usage limit reached). Try again in a minute."
        return False, FALLBACK
    except (requests.exceptions.RequestException, KeyError, IndexError, ValueError):
        return False, FALLBACK
