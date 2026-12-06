"""
Search exercises by word with a hash map (Python dict).
Idea: build once: prefix -> exercises whose name has a word starting with it.
Every prefix of a word is a key, so one lookup per typed word finds the matches while the
user is still typing ("squa" finds squat).
"""


def words_of(text):
    return text.lower().replace("-", " ").split()


def build_search_index(exercises):
    """Every prefix of every word -> {exercise id: exercise} (insertion order kept)."""
    index = {}
    for exercise in exercises:
        for word in set(words_of(exercise["name"])):
            for end in range(1, len(word) + 1):
                prefix = word[:end]
                if prefix not in index:
                    index[prefix] = {}
                index[prefix][exercise["id"]] = exercise
    return index


def search(index, query):
    """Exercises whose name contains every typed word (as the start of a word)."""
    typed = words_of(query)
    if not typed:
        return []
    result = index.get(typed[0], {})
    for word in typed[1:]:
        found = index.get(word, {})
        result = {i: e for i, e in result.items() if i in found}
    return list(result.values())
