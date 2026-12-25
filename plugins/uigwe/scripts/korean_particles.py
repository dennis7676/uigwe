import re


def attach(text: str, pair: str) -> str:
    tail = text.rstrip(' \"\'’”)]}')
    number = re.search(r'\d+$', tail)
    if number:
        n = int(number[0])
        syllable = '영' if n == 0 else '일이삼사오육칠팔구'[n % 10 - 1] if n % 10 else ''
        if not syllable:
            for unit, sound in ((10**16, '경'), (10**12, '조'), (10**8, '억'),
                                (10000, '만'), (1000, '천'), (100, '백'), (10, '십')):
                if n % unit == 0:
                    syllable = sound
                    break
    else:
        syllable = tail[-1:]
    final = (ord(syllable) - 0xAC00) % 28 if syllable and '가' <= syllable <= '힣' else 0
    consonant, vowel = pair.split('/')
    return text + (consonant if final and not (pair == '으로/로' and final == 8) else vowel)
