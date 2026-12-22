"""Evidence selection and extractive answers. Citations are bound in code."""

import re

UNKNOWN = "I don't know based on the available documents."
STOP = set(
    """a an the what who are is was were how to i me my do does did can will
              could should for of on at from which be in or about tell please and with
              where when why would many much long there it by that this we our you your
              show give according document pdf say""".split()
)


def terms(text):
    return re.findall(r"[^\W_]+(?:[-_.][^\W_]+)*", text.casefold())


def keywords(text):
    return {word for word in terms(text) if word not in STOP}


def evidence(question, hits):
    wanted = keywords(question)
    if not wanted:
        return None
    codes = {w for w in wanted if any(c.isdigit() for c in w)}
    choices = []
    for rank, hit in enumerate(hits):
        if hit["cosine"] < 0.24:
            continue
        for sentence in re.split(r"(?<=[.!?])\s+", hit["text"]):
            words = keywords(sentence)
            matched = len(wanted & words) / len(wanted)
            if not codes <= words or (matched < 0.45 and hit["cosine"] < 0.55):
                continue
            score = matched + hit["cosine"] * 0.4 + 0.2 / (rank + 1)
            choices.append((score, hit, sentence))
    return max(choices, key=lambda c: c[0], default=None)


def answer(question, hits):
    best = evidence(question, hits)
    if not best:
        return {"answer": UNKNOWN, "abstained": True, "citations": [], "hits": hits}
    _, hit, quote = best
    citation = {key: hit[key] for key in ("id", "document_id", "filename", "page")}
    return {
        "answer": quote,
        "abstained": False,
        "citations": [{**citation, "quote": quote}],
        "hits": hits,
    }
