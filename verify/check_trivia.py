"""豆知識の検査: 全ピースぶんあるか、60字以内・重複なしか、出典の本文が今の文と一致するか。
今の世界(trivia.json)は各5本。昔の国(trivia_h.json)は国ごとに1本以上で、全部に出典がいる"""
import glob, json, os, re, sys

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'data')
OTHER = {'trivia.json', 'trivia_sources.json', 'trivia_h.json', 'trivia_h_sources.json'}
load = lambda n: json.load(open(f'{DATA}/{n}', encoding='utf-8'))
all_ids = {p['id'] for f in glob.glob(DATA + '/*.json') if os.path.basename(f) not in OTHER
       for p in json.load(open(f, encoding='utf-8'))['pieces']}
errors, seen = [], set()


def check(label, ids, trivia, sources, count_ok):
    errors.extend(f'不足 {i}' for i in sorted(ids - set(trivia)))
    errors.extend(f'余分 {i}' for i in sorted(set(trivia) - ids))
    n = 0
    for i, texts in trivia.items():
        if not count_ok(len(texts)):
            errors.append(f'{i}: {len(texts)}本')
        for t in texts:
            n += 1
            if not t or len(t) > 60:
                errors.append(f'{i}: {len(t)}字 {t}')
            if t in seen:
                errors.append(f'{i}: 重複 {t}')
            if t != t.strip() or re.search(r'[<>]', t):
                errors.append(f'{i}: 表記 {t}')
            seen.add(t)
    for s in sources:
        if s['text'] not in trivia.get(s['id'], []):
            errors.append(f"出典の本文が今の文と違う {s['id']}: {s['text']}")
    print(f'{label}: {len(trivia)}か所 {n}本 出典{len(sources)}件')


check('今の世界', {i for i in all_ids if not i.startswith('h-')},
      load('trivia.json'), load('trivia_sources.json'), lambda n: n == 5)
old, old_src = load('trivia_h.json'), load('trivia_h_sources.json')
# 離れた領土(「国: 地名」)は本国の話を使う
check('昔の世界', {i.split(': ')[0] for i in all_ids if i.startswith('h-')},
      {k: v['t'] for k, v in old.items()}, old_src, lambda n: n >= 1)
errors += [f'日本語名なし {k}' for k, v in old.items() if not v.get('ja')]
have = {(s['id'], s['text']) for s in old_src}
errors += [f'出典なし {k}: {t}' for k, v in old.items() for t in v['t'] if (k, t) not in have]
print('NG' if errors else 'OK')
print('\n'.join(errors))
sys.exit(bool(errors))
