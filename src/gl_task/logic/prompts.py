def reply_prompt(settings):
    user = settings["user_name"] or "the user"
    return f"""You are {settings["bot_name"]}. Your role: {settings["bot_role"]}.
You are talking to {user}. {settings["user_info"]}
{settings["instructions"]}
Keep your answers short. If you do not know something, say so."""


def persona_reminder(settings):
    # when the persona changes, the model still copies the style of its old answers,
    # so the persona is repeated at the end (see experiments/04)
    return f"(Reply as {settings['bot_name']}, {settings['bot_role']}. {settings['instructions']})"
