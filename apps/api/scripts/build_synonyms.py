"""Build the dictionary of cheaper synonyms and phrases from WordNet.

Run from apps/api:

    uv run python -m scripts.build_synonyms

Writes app/modules/optimization/data/synonyms.json. Needs the dev dependencies (nltk,
lemminflect) and downloads the WordNet corpus on first use. The output is committed;
the app never needs nltk or WordNet at runtime.

Every entry is a word form or phrase with up to three synonyms that cost fewer tokens
in an OpenAI tokenizer (o200k_base or cl100k_base). Entries come in two confidence
levels. A "high" entry passes every test below; a "medium" entry is cheaper in some
sense of the word but may not fit every sentence (the app offers medium entries only at
Aggressive). Multi-word phrases ("take into account" -> "consider") are high when the
phrase has one sense. The app suggests every entry for review, never applies it by
itself.

The tests for a "high" single-word entry:

1. The word's most frequent sense (WordNet orders senses by frequency in the SemCor
   corpus) carries at least 60% of its tagged uses, or the word has only one sense.
   A dictionary swap cannot tell which sense a sentence uses, so ambiguous words are
   left out entirely.
2. The synonym is in that same synset, and that synset is also the synonym's own
   dominant sense (by the same test), so both words mainly mean the same thing, and
   the SemCor corpus uses the synonym in that sense at least once.
3. The word form belongs to one part of speech only ("saw" is a verb and a noun: out).
4. The synonym is a common word (a single token in an OpenAI tokenizer) and costs fewer
   tokens than the word in o200k_base or cl100k_base. The app still measures every
   suggestion with the selected model's tokenizer before showing it.
5. Words that carry critical meaning (negations, conditions, constraints, quantities)
   are never entries or synonyms.
"""

from __future__ import annotations

import json
import os
from collections import defaultdict
from pathlib import Path
from typing import Any

import nltk
import tiktoken
from lemminflect import getInflection
from nltk.corpus import wordnet as wn

#: nltk ships no type information.
Synset = Any

OUT = Path(__file__).resolve().parents[1] / "app/modules/optimization/data/synonyms.json"
NLTK_DIR = Path(os.environ.get("NLTK_DATA", Path.home() / ".cache" / "compresso" / "nltk"))

#: Penn tags per WordNet part of speech, for lemminflect.
TAGS = {
    "n": ("NN", "NNS"),
    "v": ("VB", "VBD", "VBG", "VBN", "VBZ"),
    "a": ("JJ", "JJR", "JJS"),
    "r": ("RB",),
}
POS_NAME = {"n": "noun", "v": "verb", "a": "adjective", "r": "adverb"}

MIN_DOMINANCE = 0.6
MAX_CANDIDATES = 3
MAX_PHRASE_WORDS = 5
#: A non-verb phrase ending in one of these is skipped: it is usually the start of a
#: longer construction ("kind of database", "a lot of work").
DANGLING = {"of", "to", "the", "a", "an", "for", "with", "as", "than", "that", "and", "or"}

#: Words never swapped or offered: they carry the meaning the verifier protects, or are
#: offensive or too informal for a professional tool.
NEVER = {
    # negation, condition, constraint, quantity
    "not",
    "no",
    "never",
    "none",
    "nothing",
    "nobody",
    "neither",
    "nor",
    "without",
    "if",
    "unless",
    "until",
    "except",
    "otherwise",
    "when",
    "whenever",
    "only",
    "all",
    "every",
    "each",
    "must",
    "should",
    "may",
    "might",
    "always",
    "exactly",
    "least",
    "most",
    "more",
    "less",
    "fewer",
    "many",
    "few",
    "some",
    "any",
    "several",
    "maximum",
    "minimum",
    "approximately",
    "roughly",
    "about",
    "required",
    "forbidden",
    "mandatory",
    # informal or offensive
    "ass",
    "arse",
    "crap",
    "shit",
    "piss",
    "bum",
    "butt",
    "booze",
    "dope",
    "kill",
    "nuke",
    "bang",
    "screw",
    "lay",
    "bonk",
    "frig",
    "suck",
    "bitch",
    "dick",
    "cock",
    "prick",
    "knock",
    "gut",
    "rag",
    "hump",
    "jerk",
    "fag",
    "hooker",
    "tit",
    "boob",
    "nigger",
    "spic",
    "chink",
    "wop",
    "kike",
    "gook",
    "dyke",
    "queer",
    "homo",
    "retard",
    "cunt",
    "twat",
    "pussy",
    "slut",
    "whore",
    "bastard",
    "damn",
    "hell",
    "god",
    "jesus",
    "christ",
    "cripple",
    "crippled",
    "gimp",
    "gimpy",
    "lame",
    "tooshie",
    "behind",
    "fart",
    "farts",
    "farted",
    "farting",
    "sex",
    "sexes",
    "sexed",
    "sexy",
    "horny",
    "pissed",
    "poop",
    "poo",
    "turd",
    "booty",
    "boobs",
    "tits",
    "shag",
    "wank",
    "wanker",
    "screwed",
    "screwing",
    "sucks",
    "sucked",
    "bitches",
    "bastards",
}


def _pos(synset: Synset) -> str:
    p = synset.pos()
    return "a" if p == "s" else p


def _senses(word: str, pos: str) -> list[Synset]:
    wn_pos = [wn.ADJ, wn.ADJ_SAT] if pos == "a" else [pos]
    out: list[Synset] = []
    for p in wn_pos:
        out.extend(wn.synsets(word, pos=p))
    # Keep WordNet's frequency order for the first part of speech, then the rest.
    seen: set[str] = set()
    unique = []
    for s in out:
        if s.name() not in seen:
            seen.add(s.name())
            unique.append(s)
    return unique


def _dominant(word: str, pos: str) -> Synset | None:
    senses = _senses(word, pos)
    if not senses:
        return None
    if len(senses) == 1:
        return senses[0]
    counts = []
    for s in senses:
        lemma = next((le for le in s.lemmas() if le.name().lower() == word), None)
        counts.append(lemma.count() if lemma else 0)
    total = sum(counts)
    if total == 0 or counts[0] / total < MIN_DOMINANCE:
        return None
    return senses[0]


def _plain(word: str) -> bool:
    """A lowercase dictionary word: no proper nouns, abbreviations or compounds."""
    return (
        word.isascii()
        and word.isalpha()
        and word.islower()
        and len(word) > 2
        and any(v in word for v in "aeiouy")
    )


def _inflect(lemma: str, tag: str) -> str | None:
    """The attested form of a lemma for a tag; never an invented one ("miscellaneouser")."""
    if tag in ("NN", "VB", "JJ", "RB"):
        return lemma
    forms = getInflection(lemma, tag=tag, inflect_oov=False)
    return forms[0] if forms else None


def _pos_set(form: str) -> set[str]:
    return {_pos(s) for s in wn.synsets(form)}


def _phrase_parts(lemma: str) -> list[str] | None:
    """The words of a multi-word WordNet lemma ("take_into_account"), if usable."""
    parts = lemma.split("_")
    if not 2 <= len(parts) <= MAX_PHRASE_WORDS:
        return None
    if not all(p.isascii() and p.isalpha() and p.islower() for p in parts):
        return None
    return parts


def _phrase_forms(parts: list[str], pos: str) -> list[tuple[str, str]]:
    """(tag, phrase form): verbs inflect their first word, nouns their last."""
    base = " ".join(parts)
    if pos == "v":
        out = []
        for tag in TAGS["v"]:
            head = _inflect(parts[0], tag)
            if head:
                out.append((tag, " ".join([head, *parts[1:]])))
        return out
    if pos == "n":
        out = [("NN", base)]
        plural = _inflect(parts[-1], "NNS")
        if plural:
            out.append(("NNS", " ".join([*parts[:-1], plural])))
        return out
    return [(TAGS[pos][0], base)]


def main() -> None:
    nltk.download("wordnet", download_dir=str(NLTK_DIR), quiet=True)
    nltk.data.path.insert(0, str(NLTK_DIR))
    encoders = [tiktoken.get_encoding("o200k_base"), tiktoken.get_encoding("cl100k_base")]

    def cost(text: str) -> tuple[int, ...]:
        return tuple(len(e.encode(" " + text)) for e in encoders)

    common: dict[str, bool] = {}

    def is_common(word: str) -> bool:
        if word not in common:
            common[word] = min(cost(word)) == 1
        return common[word]

    def usable(cand: str) -> bool:
        return _plain(cand) and cand not in NEVER and is_common(cand)

    # (form, tag-level pos, confidence) -> candidate lemmas, in WordNet order.
    #: high: strict tests in the module docstring. medium: any sense of the word.
    high: dict[tuple[str, str], list[str]] = defaultdict(list)
    medium: dict[tuple[str, str], list[str]] = defaultdict(list)
    phrases: dict[tuple[str, str], tuple[str, list[str]]] = {}

    for pos in TAGS:
        synsets = list(wn.all_synsets(pos))
        if pos == "a":
            synsets += list(wn.all_synsets("s"))
        lemmas = sorted({le.name() for s in synsets for le in s.lemmas()})
        for word in lemmas:
            parts = _phrase_parts(word)
            if parts is not None and pos == "v" and len(parts) < 3:
                # Two-word verbs ("do it", "back up", "carry out") also have a literal
                # meaning WordNet does not list: "back up the database" is not "support".
                continue
            if parts is not None and pos != "v" and parts[-1] in DANGLING:
                # "kind of", "sort of": also the start of a noun phrase ("what kind of
                # database"), which a phrase match cannot tell apart.
                continue
            if parts is not None:
                senses = _senses(word, pos)
                # A synonym that is one of the phrase's own words narrows or shifts it
                # ("dollar sign" -> "dollar", "pull out" -> "pull"): never offered.
                cands = [
                    le.name()
                    for sense in senses
                    for le in sense.lemmas()
                    if usable(le.name()) and le.name() not in parts
                ]
                if cands:
                    conf = "high" if len(senses) == 1 else "medium"
                    phrases[(word, pos)] = (conf, list(dict.fromkeys(cands)))
                continue
            if not _plain(word) or word in NEVER:
                continue
            primary = _dominant(word, pos)
            if primary is not None:
                for lemma in primary.lemmas():
                    cand = lemma.name()
                    if cand == word or not usable(cand):
                        continue
                    # The shared sense must be the synonym's own main sense too, and
                    # real text (SemCor) must use the synonym in that sense at least once.
                    if _dominant(cand, pos) != primary or lemma.count() < 1:
                        continue
                    high[(word, pos)].append(cand)
            for sense in _senses(word, pos):
                for lemma in sense.lemmas():
                    cand = lemma.name()
                    if cand != word and usable(cand):
                        medium[(word, pos)].append(cand)

    entries: dict[str, dict[str, object]] = {}

    def offer(form: str, tag: str, cands: list[str], pos: str, conf: str) -> None:
        base = cost(form)
        options: dict[str, tuple[int, ...]] = {}
        for cand in cands:
            cform = _inflect(cand, tag)
            if cform is None or not _plain(cform) or cform in NEVER or cform == form:
                continue
            if cform in form.split(" "):  # "does drugs" -> "drugs"
                continue
            ccost = cost(cform)
            if all(c >= b for c, b in zip(ccost, base, strict=True)):
                continue
            options[cform] = tuple(b - c for b, c in zip(base, ccost, strict=True))
        if not options:
            return
        # Most frequent sense first (WordNet order), not most tokens saved: the app
        # suggests the first option that saves tokens with the selected tokenizer.
        ranked = list(options)
        current = entries.get(form)
        if current is None:
            entries[form] = {"pos": POS_NAME[pos], "c": conf, "to": ranked[:MAX_CANDIDATES]}
            return
        # The same form again ("pandemonium" is singular and plural): merge. From
        # another part of speech it is ambiguous, so the entry drops to medium.
        merged = list(dict.fromkeys([*current["to"], *ranked]))  # type: ignore[misc]
        same_pos = current["pos"] == POS_NAME[pos]
        entries[form] = {
            "pos": current["pos"] if same_pos else "word",
            "c": current["c"] if same_pos and current["c"] == conf else "medium",
            "to": merged[:MAX_CANDIDATES],
        }

    for (word, pos), cands in high.items():
        for tag in TAGS[pos]:
            form = _inflect(word, tag)
            if form and _plain(form) and form not in NEVER and not _pos_set(form) - {pos}:
                offer(form, tag, list(dict.fromkeys(cands)), pos, "high")
    for (word, pos), cands in medium.items():
        for tag in TAGS[pos]:
            form = _inflect(word, tag)
            if form and _plain(form) and form not in NEVER and form not in entries:
                offer(form, tag, list(dict.fromkeys(cands)), pos, "medium")
    for (word, pos), (conf, cands) in phrases.items():
        for tag, form in _phrase_forms(word.split("_"), pos):
            if form not in entries:
                offer(form, tag, cands, pos, conf)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "source": "WordNet 3.0, Princeton University (https://wordnet.princeton.edu)",
        "license": "WordNet 3.0 license: see app/modules/optimization/data/WORDNET_LICENSE",
        "built_with": "scripts/build_synonyms.py",
        "entries": dict(sorted(entries.items())),
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=True, separators=(",", ":")) + "\n")
    counts: dict[str, int] = defaultdict(int)
    for form, e in entries.items():
        counts[f"{'phrase' if ' ' in form else 'word'}_{e['c']}"] += 1
    print(json.dumps({"entries": len(entries), **dict(sorted(counts.items()))}))


if __name__ == "__main__":
    main()
