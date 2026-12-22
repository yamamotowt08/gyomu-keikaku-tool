# 地方厚生局の病院一覧（電話番号）を集めた道具

`vendor/hosp.json` の電話番号のもと。8 つの地方厚生局の「コード内容別医療機関一覧表」（保険医療機関の指定一覧・医科、県ごとの Excel・ZIP）から、
病院（病床 20 床以上、休止中を除く）を集めて `hospitals.csv`（pref,name,zip,address,tel,beds）にしたもの（2026-12-01 現在、7,920 病院）。

- `sources.csv`：県ごとに使ったファイルの URL と日付
- `links.py`：厚生局のページからファイルの URL と前後の文字を出す
- `parse.py`：ダウンロードした Excel を読んで、1 医療機関ずつ（名前・住所・電話・病床）にまとめる（2〜3 行に分かれた書き方も）
- `write.py`：病院だけを残して `hospitals.csv`・`sources.csv` を書く（外字は直す）

作り直すときは、`sources.csv` の URL（毎月新しいファイルになる）を各厚生局のページで確かめてダウンロードし、`parse.py` → `write.py` の順に動かして、
`python3 tools/make_hosp.py <厚労省の病院施設票 CSV> hospitals.csv` で `vendor/hosp.json` を作ります。
