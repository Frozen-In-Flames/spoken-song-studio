"""Lyric syllabification and distribution across melody notes.

Port of the syllable logic proven in Collaborative MIDI's Spoken
Melody Export (queue item 5): split one word into syllables by its
vowel groups. Between two vowel groups, a single consonant starts
the next syllable and two or more consonants split after the first.
A trailing silent "e" after a consonant is not its own syllable.
Deterministic and small on purpose: this distributes a lyric line
across notes, it is not a linguistics engine, and its behaviour is
pinned by the tests.
"""

import re

VOWELS = "aeiouy"


def syllables_of_word(word):
    """Split one word into syllables."""
    w = re.sub(r"[^a-z']", "", word.lower())
    if not w:
        return []
    if len(w) <= 3:
        return [w]
    # Vowel-group spans: (start, end) with end exclusive.
    groups = []
    i = 0
    while i < len(w):
        if w[i] in VOWELS:
            j = i
            while j < len(w) and w[j] in VOWELS:
                j += 1
            groups.append((i, j))
            i = j
        else:
            i += 1
    if not groups:
        return [w]
    # A trailing silent "e" after a consonant is not a syllable.
    if (len(w) > 1 and w[-1] == "e" and w[-2] not in VOWELS
            and len(groups) > 1 and groups[-1][0] == len(w) - 1):
        groups.pop()
    if len(groups) == 1:
        return [w]
    # Boundaries between groups: a single consonant starts the next
    # syllable (boundary right after the vowel group); two or more
    # consonants split after the first.
    bounds = [0]
    for idx in range(len(groups) - 1):
        group_end = groups[idx][1]
        next_start = groups[idx + 1][0]
        consonants = next_start - group_end
        if consonants <= 1:
            bounds.append(group_end)
        else:
            bounds.append(group_end + 1)
    bounds.append(len(w))
    return [w[bounds[i]:bounds[i + 1]] for i in range(len(bounds) - 1)]


def syllables_of_line(line):
    """All syllables of one lyric line, in order."""
    out = []
    for word in re.findall(r"[A-Za-z']+", line):
        out.extend(syllables_of_word(word))
    return out


def syllables_of_lyrics(text):
    """All syllables of a lyric sheet, in order, one per melody note."""
    out = []
    for line in text.splitlines():
        out.extend(syllables_of_line(line))
    return out
