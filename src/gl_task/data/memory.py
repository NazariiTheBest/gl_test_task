import datetime

import chromadb
import httpx
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2

FOLDER = "storage/memory"

# turns a text into numbers, so similar texts get close numbers.
# it is the default model of Chroma, but the default function loads it again for every text
embed = ONNXMiniLM_L6_V2()

client = chromadb.PersistentClient(path=FOLDER)
facts = client.get_or_create_collection("facts", embedding_function=embed, configuration={"hnsw": {"space": "cosine"}})


def check_model():
    # the first time the model is downloaded, about 80 MB
    try:
        embed(["hello"])
    except (httpx.HTTPError, ValueError):
        return "Could not download the model for the memory. Check the internet and click Try again."


def find(text, count):
    # the closest facts that are still true, distance 0 means the same meaning
    r = facts.query(query_texts=[text], n_results=count, where={"replaced": False})
    found = []
    for i in range(len(r["ids"][0])):
        found.append({
            "id": r["ids"][0][i],
            "text": r["documents"][0][i],
            "distance": r["distances"][0][i],
        })
    return found


def all_facts():
    # the replaced facts too, for the Under the Hood page
    r = facts.get()
    found = []
    for i in range(len(r["ids"])):
        found.append({
            "id": r["ids"][i],
            "text": r["documents"][i],
            "date": r["metadatas"][i]["date"],
            "replaced": r["metadatas"][i]["replaced"],
            "replaced_by": r["metadatas"][i].get("replaced_by", ""),
        })
    found.sort(key=lambda fact: int(fact["id"]))
    return found


def save(text):
    # nothing is deleted, so the number is always new
    number = str(facts.count() + 1)
    facts.add(ids=[number], documents=[text], metadatas=[{"date": str(datetime.date.today()), "replaced": False}])


def replace(number, new_text):
    # the old fact stays in the database, it is just not used anymore
    facts.update(ids=[number], metadatas=[{"replaced": True, "replaced_by": new_text}])
