import datetime

# what the bot can do and how to choose, tested in experiments/02-08
RULES = """Decide what to do with the last message. Reply with one JSON object:

{"thought": "...", "action": "reply"}
The default. Just talk to the user: small talk, general knowledge, comments, thanks, refusals.

{"thought": "...", "action": "search", "query": "..."}
The user wants to know something that needs up-to-date information from the internet, or a detail you cannot know for sure: an address, a price, opening hours, a review. Short follow-up questions count too.

{"thought": "...", "action": "weather", "city": "..."}
The user wants to know the weather or the forecast.

{"thought": "...", "action": "add_task", "text": "...", "can_search": true or false}
The user wants to add or remember a task for later. can_search is true if the task is to find or check some information, false if a person has to do it in real life.

{"thought": "...", "action": "list_tasks"}
The user asks to see the to-do list.

{"thought": "...", "action": "complete_task", "task_id": 1}
The user's message means that a task from the list is already done.

The thought is one short sentence about what the user wants.
A message that starts with "Tool result:" is the result of the tool you used. Do everything the user asked for, one action at a time. Choose reply only when nothing is left.

Examples:
"Good morning!" -> {"thought": "The user says hello.", "action": "reply"}
"I'm allergic to nuts." -> {"thought": "The user tells me about themselves.", "action": "reply"}
"No, leave it." -> {"thought": "The user refuses.", "action": "reply"}
"What time does the game start tonight?" -> {"thought": "The user wants to know a schedule.", "action": "search", "query": "game start time tonight"}
After "Try the cafe Aroma.": "What's their phone number?" -> {"thought": "The user wants the phone number of the cafe Aroma.", "action": "search", "query": "cafe Aroma phone number"}
"Remind me to find a hotel in Rome." -> {"thought": "The user wants to add a task about finding information.", "action": "add_task", "text": "Find a hotel in Rome", "can_search": true}
"Add ironing the shirts to the list." -> {"thought": "The user wants to add a chore.", "action": "add_task", "text": "Iron the shirts", "can_search": false}
"Open my list, please." -> {"thought": "The user wants to see the list.", "action": "list_tasks"}
If the list had "5. Fix the lamp":
"The lamp works again!" -> {"thought": "The user fixed the lamp, so task 5 is done.", "action": "complete_task", "task_id": 5}
"The lamp works again, and remind me to buy a spare one." -> first {"thought": "The user fixed the lamp, so task 5 is done.", "action": "complete_task", "task_id": 5}, then {"thought": "The user also wants a new task.", "action": "add_task", "text": "Buy a spare lamp", "can_search": false}, then reply

"""


def decision_prompt(settings, tasks):
    user = settings["user_name"] or "the user"
    prompt = f"You are {settings['bot_name']}. Your role: {settings['bot_role']}.\n"
    prompt += f"You are talking to {user}. {settings['user_info']}\n\n"
    prompt += RULES
    # at the end, because at the top the model mostly ignores them (see experiments/03)
    prompt += f"The user has set these instructions for you, always follow them: {settings['instructions']}\n\n"
    prompt += "The user's to-do list, only for reference. Do not start these tasks unless the user agrees:\n"
    
    for task in tasks:
        prompt += f"{task['id']}. {task['text']}\n"
    if not tasks:
        prompt += "none"
    return prompt


def decision_schema(task_ids):
    # Ollama makes the model follow this schema, so the decision is always valid JSON (see experiments/01)
    text = {"type": "string", "maxLength": 300}
    actions = [
        {"thought": text, "action": {"const": "reply"}},
        {"thought": text, "action": {"const": "add_task"}, "text": text, "can_search": {"type": "boolean"}},
        {"thought": text, "action": {"const": "search"}, "query": text},
        {"thought": text, "action": {"const": "list_tasks"}},
    ]
    # only a task that exists can be closed
    if task_ids:
        actions.append({"thought": text, "action": {"const": "complete_task"}, "task_id": {"enum": task_ids}})
    actions.append({"thought": text, "action": {"const": "weather"}, "city": text})
    return {"anyOf": [{"type": "object", "properties": a, "required": list(a)} for a in actions]}


def reply_prompt(settings):
    user = settings["user_name"] or "the user"
    today = datetime.date.today().strftime("%A, %d %B %Y")
    return f"""You are {settings["bot_name"]}. Your role: {settings["bot_role"]}.
You are talking to {user}. {settings["user_info"]}
{settings["instructions"]}
Keep your answers short. Today is {today}.
Never make up facts. If you do not know something or the tool results do not have it, say so."""


def persona_reminder(settings):
    # when the persona changes, the model still copies the style of its old answers,
    # so the persona is repeated at the end (see experiments/04)
    return f"(Reply as {settings['bot_name']}, {settings['bot_role']}. {settings['instructions']})"
