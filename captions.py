"""Small Turkish phrase-aware caption grouping over already aligned display tokens."""
import re

CONNECTORS = {'ama', 've', 'çünkü', 'fakat', 'oysa', 'yani'}
ATTACH_NEXT = {'bir', 'bu', 'şu', 'o', 'en', 'daha', 'çok'} | CONNECTORS


def clean(word):
    return word.replace('İ','i').replace('I','ı').lower().strip('.,:;!?…')


def group(tokens, max_words=5):
    groups, current = [], []
    for token in tokens:
        word,start,end = token
        if current:
            last = current[-1]
            pause = start - last[2] >= .18
            punctuation = bool(re.search(r'[.,:;!?…]["”\')]*$', last[0]))
            phrase_start = clean(word) in CONNECTORS and len(current) >= 2
            full = len(current) >= max_words or len(' '.join(t[0] for t in current) + ' ' + word) > 36
            attached = clean(last[0]) in ATTACH_NEXT and len(current) < max_words + 1
            if punctuation or pause or phrase_start or (full and not attached):
                groups.append(current)
                current = []
        current.append(token)
    if current:
        groups.append(current)
    return groups
