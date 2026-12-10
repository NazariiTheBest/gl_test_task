# OpenClaw local agent

My solution of the internship task "OpenClaw Protocol (Local Agent Edition)". It is a chat agent on Streamlit that runs on a local model in Ollama (qwen3:8b) and keeps its long-term memory in ChromaDB. It has a persona from the sidebar, internet search, weather, a to-do list and a Thought -> Tool -> Observation -> Answer loop. It writes first when it has unfinished tasks, and the "Under the Hood" page shows what it sends to the model, what it remembers and what it thinks.

## How to run

You need Python 3.10, [uv](https://docs.astral.sh/uv/getting-started/installation/) and [Ollama](https://ollama.com/download).
I tested it on a Mac with 16 GB of memory, Python 3.10.22, uv 0.13.13 and Ollama 0.40.21.

1. Install the dependencies. uv also gets Python 3.10 if you do not have it:

   ```
   uv sync
   ```

2. Start Ollama and pull the model. It is 5.2 GB and takes about 6 GB of memory when it runs.
   Why this model: `experiments/01_model_check.ipynb`.

   ```
   ollama pull qwen3:8b
   ```

3. Run the app from the project folder:

   ```
   uv run streamlit run src/gl_task/app.py
   ```

   It opens at http://localhost:8501. If Streamlit asks for your email the first time, just press Enter.

The first start downloads a small model for the memory (about 80 MB).
The search and the weather need the internet, but no API keys.
Settings, the to-do list and the memory are kept in the `storage` folder, delete it to start from zero.

## How it works

The code is in `src/gl_task` and is split like the task asks: UI, logic and data. Only `app.py` and `ui/` use Streamlit, the logic and the data do not know about it.

```
app.py          checks Ollama and the memory model, then shows the two pages
ui/
  sidebar.py    the settings, they are saved at once
  chat.py       the chat and the to-do board
  hood.py       the Under the Hood page
logic/
  agent.py      the loop, the answer, finding and saving facts
  llm.py        every call to Ollama goes through here and is written to the log
  prompts.py    all prompts and JSON schemas
  tools.py      search, weather and the to-do tools
  proactive.py  the to-do check on startup and after a task update
data/
  memory.py     the facts in ChromaDB (storage/memory)
  todo.py       the to-do list (storage/todo.json)
  settings.py   the settings (storage/settings.json)
```

### One message

The numbers in brackets are the notebooks from the Experiments part below.

1. The chat adds the message to the history, and the bot finds the 5 closest facts in the memory.
2. The loop. The model gets the persona, the chat, the facts and the to-do list and answers with JSON: a thought and an action. Ollama forces the JSON with a schema that is made again at every step, so the model can close only a task that exists (01). If the action is a tool, the code runs it and the result goes back to the model as the observation. This repeats until the action is `reply`, with 5 tools at most.
3. The answer is streamed as plain text. The tool results and a reminder about the persona go after the last message (04).
4. The to-do check. If the bot offered a task and used the search or the weather, the code asks the model "is the task done?" and closes it. After a task update the bot offers its next task in the same message (11).
5. "remembering...". The model picks facts from the message, the code drops the ones without words from the message (10) and compares each new fact with the very close old ones (09).
6. Only now the answer goes to the history. If the page is interrupted before that, the bot continues from the saved steps and nothing is done twice (08).

Before every call the oldest messages are dropped if the chat is too long, because Ollama would cut it without telling (05). When the chat is opened, the bot checks the to-do list and writes first if something is not done.

### Under the Hood

The logic writes everything it does for the last question to a log, and the page shows it:

- Working Memory: every call to Ollama with the exact messages it got (system, user, assistant), how many tokens Ollama counted and what the model replied. The log is written right where the call is made, so this is what the model really got.
- Long-Term Storage: all facts in ChromaDB, also the replaced ones and what replaced them. The search box uses the same function as the bot, shows the distances on a chart and marks the 5 facts the bot would take.
- Internal Monologue: the facts found for the question, each thought with its action and observation, the answer, the to-do checks and what was saved.

## Experiments

The main decisions were checked in notebooks in `experiments/` before they went into the app. The notebooks are saved with their outputs, so the results can be read without running anything. Below is what each one checked and what went into the app.

To run them again (Jupyter is not a dependency of the app, uv adds it only for this command):

```
uv run --with jupyter jupyter lab
```

They need Ollama with qwen3:8b. `01` also needs `ollama pull mistral` and `ollama pull gemma:2b`. `07` and `11` need the internet, `11` takes about 40 minutes.

### 01 model check

Which local model can run the agent: qwen3:8b, mistral or gemma:2b. Each got 24 messages and had to answer with JSON that says what to do next.

- With a JSON schema in the `format` of Ollama all three always gave valid JSON. Without it: gemma:2b 42%, mistral 83%, qwen3:8b 88%.
- Right actions with the schema: qwen3:8b 92%, mistral 71%, gemma:2b 38%.
- Time per message (median): gemma:2b 2.3 s, mistral 7.5 s, qwen3:8b 8.0 s.
- No model reached all my goals (valid JSON, 90% right, 5 s), qwen3:8b was the closest.

In the app: qwen3:8b, and every decision is JSON forced by a schema.

### 02 prompt fix

A new decision prompt with examples, on 53 messages: the 24 from 01, 13 hard ones and 16 control ones.

- Right actions: 98% with the new prompt, 77% with the old one.
- 2.5 s per message (median). In 01 it was slow because low power mode was on.

In the app: the new prompt.

### 03 persona

Do the sidebar settings change how the bot speaks and behaves.

- The Personal Assistant and the Grumpy Coder answer the same questions in a very different way.
- Instructions that change actions (like "Never search the internet") were followed 11 of 16 times at the end of the prompt, 2 of 16 at the top and 1 of 16 without them.
- With the instructions at the end the actions are still right: 51 of 53 for the assistant, 52 of 53 for the coder.
- "Never add anything to the to-do list" does not stop a task the user asks for directly. I left it, a direct request is more important.

In the app: all settings go to both prompts, the one for decisions and the one for answers. The instructions are at the end of the decision prompt.

### 04 persona change

What happens when the persona changes in the middle of a chat. The old answers stay in the history and the model copies their style.

- Only a new system prompt: 3 of 6 answers in the new style.
- New system prompt and an empty chat: 6 of 6, but the bot forgets the chat and even made up what the user's exam is about.
- New system prompt and a reminder about the persona after the last message: 6 of 6, and it remembers the chat.

In the app: the reminder. It is not shown in the chat, but it is on the Under the Hood page.

### 05 memory

Short-term and long-term memory.

- When the chat does not fit into the context, Ollama cuts its start without any error. With a small context the bot lost a locker code from the first message. 8192 tokens fit about 91 questions with answers.
- What the model saves: 23 of 23 facts, 8 of 8 facts inside questions, and nothing for 23 of 24 messages without facts.
- Search in ChromaDB: the right fact was in the 3 closest ones for 12 of 12 direct questions and 10 of 10 indirect ones, like "What should I cook tonight?" -> "The user is a vegetarian.".
- The answers use the facts: the locker code, the vegetarian, the allergy.
- Useful facts are sometimes as far as the facts found for unrelated questions, so a distance limit would cut them.

In the app: the oldest messages are deleted when the chat gets too long, and the 5 closest facts go to every answer, without a distance limit.

### 06 history

What to keep in the chat history.

- One search with all its steps takes 410 tokens, the question and the answer alone 37.
- With only questions and answers the bot still understands short questions like "And tomorrow?": 22 of 25, and 24 of 25 with a new prompt.
- When the bot does not search, it makes things up, like the address of a pizza place I invented. A rule "say that you do not know" helps only sometimes.

In the app: only questions and answers in the history, the tool steps are on the Under the Hood page. The new prompt and the rule are used too.

### 07 search

Internet search and weather without API keys.

- ddgs and Firecrawl both found results for 8 of 8 questions. The slowest answer: Firecrawl 0.9 s, ddgs 2.3 s.
- Both searches found old forecasts, so the weather comes from Open-Meteo.
- With dates in the forecast the bot mixed up days: 1 of 9 answers right. With "today", "tomorrow" and "weekend" written in words: 8 of 9.
- The new weather action did not break the old tests: 50 of 53 and 25 of 25.

In the app: Firecrawl, and ddgs when Firecrawl reaches its daily limit. Open-Meteo for the weather.

### 08 loop

The Thought -> Tool -> Observation -> Answer loop.

- One thing per message: 7 of 7. Two things in one message: 3 of 10 with the old prompt, 7 of 10 with a new one.
- Streamlit runs the script again when the user changes a setting. If the loop starts again from the beginning, it adds the same task twice or closes the wrong one: 1 of 6 right. If it continues from the saved steps: 6 of 6.
- The old tests: 51 of 53 and 25 of 25.

In the app: the new prompt, and the page keeps the finished steps of the answer.

### 09 memory changes

Facts in the decisions, and facts that change.

- With the facts in the decision prompt, "What's the weather like tomorrow?" is for the city from the memory: 7 of 10 right, 3 of 10 without the facts.
- When a fact changes ("I moved to Lviv"), one list of all similar old facts: 13 of 18 right and 7 true facts thrown away. Each old fact separately: 15 of 18 and 3. Each old fact separately, only the very close ones (distance up to 0.55): 17 of 18 and 1.
- Saving takes about 2 seconds after each answer.

In the app: the facts go to the decision prompt too. Each new fact is compared with each very close old fact, and an old fact that is the same or not true anymore is marked as replaced. It stays on the Under the Hood page. The input is blocked while the bot saves and the page shows "remembering...".

### 10 memory questions

After "What do you know about me?" the memory step saved facts from the examples of its own prompt, like "The user loves jazz.".

- Changes to the prompt did not help: made up facts for 6, 6, 4 and 10 of 12 questions.
- A check in code that the fact has a word from the message, but not a common one like "the" or "you": 2 of 12, and all 39 true facts are kept. Those 2 are empty facts like "The user likes music.".
- A check for long words did the same, but threw away true facts like "The user likes tea.".

In the app: the check for a word that is not common. It works only for English.

### 11 proactivity

The bot writes first on startup and after a task update, like "I see we still need to check the weather. Shall I do it now?".

- Who writes the message. The model alone forgot the user's tasks, made up results and greeted again: 25 and 14 of 54 messages had problems. The model rewriting a template from code: 8 of 54. The same with a check in code and the template when the check fails: 0 of 54.
- After "Yes" the bot did the task 16 of 16 times, but never marked it as done. Changes to the prompt made it worse.
- A separate question "is the task done?" after the tools was right 35 of 35 times and never closed a task that was not done. A check by words closed 2 tasks that were not done.
- The same task was added twice 3 of 3 times. With the tool answer "Task N is already on the list.": 0 of 3.
- Open-Meteo turned "trip" into Tripoli, so the weather tool does not take a place whose name only starts with the asked one.

In the app: the code writes the template, the model rewrites it and the code checks it. The code asks "is the task done?" in every turn with a search or the weather until the offered task is closed or another one is offered, not only right after the offer, because for "Find weather for trip" the bot first asks for the city. A task that is already on the list is not added again, and the weather tool checks the city name.

## Limitations

What I saw in the notebooks and when I tried the app.

The model:
- Some decisions are still wrong. "We have milk now, I went to the store." is never understood as a finished task (02-09), and two requests in one message work 7 of 10 times (08).
- A short question like "What's it about?" is sometimes answered without a search, and then the bot can make things up (06).
- The answer can say what did not happen: "I've added it" when the task was already on the list and was not added again.
- When "Your name" was empty, the bot once called the user by its own name ("nice to meet you, Stepan").
- The answers sometimes have emojis.
- A very grumpy persona often does not ask the question in the message it writes first, so the plain template is shown: 13 of 18 times for the Grumpy Coder (11).
- If the bot's task has the same text as the example in the prompt ("Find a hotel in Rome"), after "Yes" it tries to add the task again instead of doing it, and the user has to say "do it now" (11).

The memory:
- The check for words from the message works only for English (10).
- Things that do not last can be saved: "Not now." was saved as "The user is not available now.". Empty facts like "The user likes music." are saved too (10).
- When a fact changes, a true old fact can be marked as replaced: "The user is a vegetarian." after "The user does not eat fish.", 1 of 18 times (09).
- A request for the to-do list can be saved as a fact. In the app "Remind me to find a vegetarian restaurant in Lviv and to buy cat food." was saved as "The user needs to find a vegetarian restaurant in Lviv.", and the comparison said it is the same as "The user is a vegetarian.", so that true fact was marked as replaced. Both steps run with temperature 0, so this message gives the same result every time.

The tools:
- The weather takes the first place the service finds for the name. Old or local names can give another place: "Kiev" is a village in Russia, "Kharkov" a village in Azerbaijan, "Wien" a town in the USA.
- A task without a place, like "Find the opening hours of the city library", is not closed, because the search finds libraries in other cities and the bot does not know which one is meant.
- Firecrawl without a key has a daily limit. Then ddgs is used, and it sometimes fails.

The app:
- If you open Under the Hood while the bot answers, the answer stops. It starts again when you come back to the chat, and the tools that already ran are not run again.
- The chat is not kept after the page is reloaded, only the memory, the to-do list and the settings.
- Long facts are cut on the distance chart.
