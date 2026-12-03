# Search exercises by word with a hash map (Python dict).
# Idea: build once: word -> list of exercises that contain the word.
# Search = for each typed word, take the exercises of every indexed word that starts with it,
# so results appear while the user is still typing ("squa" finds squat).
# Build: O(total words). Search: O(W) per typed word (W = different words). Space: O(total words).


def words_of(text):
    return text.lower().replace("-", " ").split()


def build_search_index(exercises):
    index = {}
    for exercise in exercises:
        for word in set(words_of(exercise["name"])):
            if word not in index:
                index[word] = []
            index[word].append(exercise)
    return index


def search(index, query):
    """Exercises whose name contains every typed word."""
    typed = words_of(query)
    if not typed:
        return []
    result = None
    for word in typed:
        ids = {}
        for key in index:
            if key.startswith(word):
                for exercise in index[key]:
                    ids[exercise["id"]] = exercise
        if result is None:
            result = ids
        else:
            result = {i: e for i, e in result.items() if i in ids}
    return list(result.values())
