# 動作確認

push する前に、両方とも通す(ラズパイで1分ほど)。

```sh
python3 verify/check_trivia.py       # 豆知識: 全ピース分・60字以内・重複なし・出典と一致(今の世界は各5本、昔の国は1本以上)
sh verify/run.sh /tmp                # ブラウザで17条件(3並列)。引数はスクリーンショットの保存先
```

- `NG` が無く、終了コードが 0 なら合格。1条件だけなら `node verify/e2e.js attack`
- 条件: 通常・ドパガキ・60秒アタックのクリア、最長の文、世界全体、時間切れ(途中・0枚)、豆知識が読めないとき、共有のコピー、陸路の旅(最短・余分な国・遠回り・大陸間・出題の検査)、昔の世界(4年代のパズル・豆知識・旅・出題の検査)
- 見た目を変えたら、スクリーンショット(360×640)も目で見る
- playwright は npx のキャッシュのものを使う。無ければ `npx playwright install chromium`
- ピースはスクリプトから置いている(`trip` だけはマウスで運ぶ)。指でのドラッグと、実機の共有メニューは自動では確かめていない

push したら数分待ち、公開版が手元と一致することを確かめる。

```sh
for f in index.html data/trivia.json data/trivia_h.json; do curl -s "https://chizu.ryogaotake.com/$f?t=$(date +%s)" | cmp - $f && echo "$f ok"; done
```
