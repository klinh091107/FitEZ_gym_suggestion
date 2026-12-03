# Search with KMP (Knuth-Morris-Pratt): find the typed word inside every exercise name.
# Idea: build a failure table for the pattern, so the text is scanned once without going back.
# Time: O(N x (L + m)) per search (L = name length, m = word length). Space: O(m).
# It also matches parts of words ("squa" finds "squat"); the hash map matches whole words only.

from dsa_core_layer.exercise_search import words_of


def failure_table(pattern):
    table = [0] * len(pattern)
    k = 0
    for i in range(1, len(pattern)):
        while k > 0 and pattern[i] != pattern[k]:
            k = table[k - 1]
        if pattern[i] == pattern[k]:
            k += 1
        table[i] = k
    return table


def kmp_contains(text, pattern, table):
    k = 0
    for char in text:
        while k > 0 and char != pattern[k]:
            k = table[k - 1]
        if char == pattern[k]:
            k += 1
        if k == len(pattern):
            return True
    return False


def kmp_search(exercises, query):
    typed = words_of(query)
    if not typed:
        return []
    tables = [failure_table(word) for word in typed]
    result = []
    for exercise in exercises:
        name = exercise["name"].lower()
        if all(kmp_contains(name, word, table) for word, table in zip(typed, tables)):
            result.append(exercise)
    return result
