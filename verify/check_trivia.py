"""data/trivia.json の検査: 全ピースぶんあるか、各5本・60字以内・重複なしか、出典の本文が今の文と一致するか"""
import glob, json, os, re, sys

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
OTHER = {'trivia.json', 'trivia_sources.json'}
ids = {p['id'] for f in glob.glob(DATA + '/*.json') if os.path.basename(f) not in OTHER
       for p in json.load(open(f, encoding='utf-8'))['pieces']
       if not p['id'].startswith('h-')}   # 昔の国には豆知識が無い
trivia = json.load(open(DATA + '/trivia.json', encoding='utf-8'))
sources = json.load(open(DATA + '/trivia_sources.json', encoding='utf-8'))
errors = [f'不足 {i}' for i in sorted(ids - set(trivia))] + [f'余分 {i}' for i in sorted(set(trivia) - ids)]
seen = set()
for i, texts in trivia.items():
    if len(texts) != 5:
        errors.append(f'{i}: {len(texts)}本')
    for t in texts:
        if len(t) > 60:
            errors.append(f'{i}: {len(t)}字 {t}')
        if t in seen:
            errors.append(f'{i}: 重複 {t}')
        if t != t.strip() or re.search(r'[<>]', t):
            errors.append(f'{i}: 表記 {t}')
        seen.add(t)
for s in sources:
    if s['text'] not in trivia.get(s['id'], []):
        errors.append(f"出典の本文が今の文と違う {s['id']}: {s['text']}")
print(f'{len(trivia)}か所 {len(seen)}本 出典{len(sources)}件', 'NG' if errors else 'OK')
print('\n'.join(errors))
sys.exit(bool(errors))
