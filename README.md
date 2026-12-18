# ちずパズル

都道府県と世界の国の地図パズル。ピースを地図の正しい位置に置いていきます。

https://chizu.ryogaotake.com/

- 都道府県: 全国 / 地方別、世界の国: 世界全体 / 地域別
- むずかしさ: かんたん(境目の線あり)/ ふつう(陸の形だけ)/ むずかしい(最初の1枚に隣をつないでいく)
- 島(セットの中で隣り合う相手がいないピース)は、だいたいの位置に置けばはまる
- 記録は端末の中(localStorage)にだけ保存します

## ファイル

| ファイル | 中身 |
|---|---|
| `index.html` | アプリ本体(HTML・CSS・JS を1ファイルに) |
| `data/*.json` | セットごとのピース(SVG パス)。`chizu_build.py` の出力 |
| `chizu_build.py` | 地図データの生成。Natural Earth を取得し、mapshaper(`npx`)で隣との境界を保ったまま簡略化する |

データを作り直したら `index.html` の `DATA_VER` を上げる(古いキャッシュを使わせないため)。

## 地図データ

[Natural Earth](https://www.naturalearthdata.com/)(パブリックドメイン)。国境・国名の扱いは Natural Earth に従い、表記だけ通称に直しています。面積 2,500km² 未満の国はピースにしていません。
