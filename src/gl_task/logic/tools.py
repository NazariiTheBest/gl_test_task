import datetime
import re

import httpx
from ddgs import DDGS
from ddgs.exceptions import DDGSException

from gl_task.data import memory, todo

WEATHER_CODES = {
    0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "fog", 48: "fog",
    51: "drizzle", 53: "drizzle", 55: "drizzle", 61: "light rain", 63: "rain", 65: "heavy rain",
    66: "freezing rain", 67: "freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow",
    80: "showers", 81: "showers", 82: "heavy showers", 85: "snow showers", 86: "snow showers",
    95: "thunderstorm", 96: "thunderstorm", 99: "thunderstorm",
}



def search(query):
    # Firecrawl works without a key but has a daily limit, so ddgs is the backup (see experiments/07)
    try:
        r = httpx.post("https://api.firecrawl.dev/v2/search", json={"query": query, "limit": 4, "highlights": True}, timeout=30)
        r.raise_for_status()
        results = []
        for x in r.json()["data"].get("web", []):
            # links and pictures are removed, the model does not need them
            about = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", x.get("description") or "")
            results.append(x["title"] + ". " + " ".join(about.split())[:600])
        if results:
            return numbered(results)
    except (httpx.HTTPError, ValueError, KeyError):
        pass

    # ddgs sometimes fails, so 2 tries
    for i in range(2):
        try:
            found = DDGS(timeout=5).text(query, max_results=5, backend="yahoo,startpage,duckduckgo,brave,mojeek")
            return numbered([r["title"] + ". " + r["body"] for r in found])
        except DDGSException:
            pass
    return "The search does not work right now."


def numbered(lines):
    return "\n".join(f"{i}. {line}" for i, line in enumerate(lines, 1))


def weather(city):
    # the search finds old forecasts, so the weather comes from Open-Meteo (see experiments/07)
    try:
        places = httpx.get("https://geocoding-api.open-meteo.com/v1/search", params={"name": city, "count": 1}, timeout=10).json().get("results")
        if not places or not same_place(city, places[0]):
            return f"There is no city called {city}."
        place = places[0]
        w = httpx.get("https://api.open-meteo.com/v1/forecast", params={
            "latitude": place["latitude"],
            "longitude": place["longitude"],
            "current": "temperature_2m,weather_code",
            "daily": "weather_code,temperature_2m_min,temperature_2m_max",
            "timezone": "auto",
            "forecast_days": 7,
        }, timeout=10).json()

        lines = [
            f"Weather in {place['name']}, {place.get('country', '')}",
            f"Right now: {round(w['current']['temperature_2m'])} C, {WEATHER_CODES.get(w['current']['weather_code'])}",
        ]
        # today, tomorrow and the weekend are written in words, because the model mixes up dates
        for i, day in enumerate(w["daily"]["time"]):
            date = datetime.date.fromisoformat(day)
            name = date.strftime("%A")
            if i == 0:
                name = "Today, " + name
            if i == 1:
                name = "Tomorrow, " + name
            if date.weekday() >= 5:
                name += " (weekend)"
            low = round(w["daily"]["temperature_2m_min"][i])
            high = round(w["daily"]["temperature_2m_max"][i])
            lines.append(f"{name}: from {low} to {high} C, {WEATHER_CODES.get(w['daily']['weather_code'][i])}")
        return "\n".join(lines)
    except (httpx.HTTPError, ValueError, KeyError):
        # once the service answered without the weather (see experiments/11)
        return "The weather service does not answer."


def same_place(city, place):
    # the service also finds places whose name only starts with the asked one,
    # so "trip" was Tripoli (see experiments/11)
    asked = city.lower()
    found = place["name"].lower()
    return found == asked or not found.startswith(asked)


def add_task(text, can_search):
    # the same task is not added twice (see experiments/11)
    for task in todo.open_tasks():
        if task["text"].lower() == text.lower():
            return f"Task {task['id']} is already on the list."
    # if a search is enough, the bot can do the task itself
    number = todo.add_task(text, "bot" if can_search else "you")
    return f"Task {number} added."


def complete_task(number, log):
    todo.complete_task(number)
    # finished tasks go to the long-term memory, the user may not say it in the chat
    # when the bot does its own task
    for task in todo.load_tasks():
        if task["id"] == number:
            day = datetime.date.today().strftime("%d %B %Y")
            fact = f'The task "{task["text"]}" was done on {day}.'
            memory.save(fact)
            log.append({
                "type": "saved",
                "text": fact,
            })
    return f"Task {number} is done."


def list_tasks():
    tasks = todo.load_tasks()
    if not tasks:
        return "The list is empty."
    lines = []
    for task in tasks:
        if task["done"]:
            status = "done"
        elif task["who"] == "bot":
            status = "not done, the bot can do it"
        else:
            status = "not done, the user has to do it"
        lines.append(f"{task['id']}. {task['text']} ({status})")
    return "\n".join(lines)
