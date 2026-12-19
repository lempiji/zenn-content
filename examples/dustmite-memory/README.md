# DustMiteによるGC割当量の調査 — 再現用コード

この記事の実行例をまとめたディレクトリです。Linux x86-64、DMD 2.114.0、同梱のDustMite、Python 3、GNU timeoutを使用します。静的な掲載コード検査にはNode.js 22.16.0を使用します。

## 構成

- `basic/`：目的のコンパイル診断を条件にした基本例。
- `work/workload.d`、`driver.d`、`oracle.py`：最小のGC割当量の例。
- `application-example/work/`：請求明細レポートの元アプリケーション。
- `application-example/reduced/`：初回の時間制限後に同じ条件で探索を続け、正常終了した再現コード。最小性・全機能の維持は保証しません。
- `application-example/improved/`：元のアプリケーションに原因候補への修正を適用した版。
- `application-example/` 直下のD・Pythonファイル：固定の計測器、独立した入力・期待値の生成、検証と判定。
- `ci/`：掲載コードとの同一性、機能、過剰確保の保持、修正後の割当量を検査。

## まずは保存済みの3版を比較する

`examples/dustmite-memory/` から、次のコマンドを実行します。PATH上のDMDが2.114.0であることを確かめてください。削減処理を実行せず、元・改善の機能と割当量、保存済み再現コードの条件成立を確認できます。

```sh
(
    set -eu
    cd application-example
    box=$(mktemp -d)
    trap 'rm -rf -- "$box"' 0
    python3 -B verify.py "$box/fixtures" > "$box/measurements.json"
    cat "$box/measurements.json"
    T=$(python3 -B -c 'import json,sys; print(json.load(open(sys.argv[1]))["threshold"])' \
        "$box/measurements.json")
    (cd reduced; python3 -B ../oracle.py "$box/fixtures/manifest.json" "$T")
    python3 -B verify.py "$box/fixtures" --candidate "$PWD/reduced"
)
```

入力はスクリプトが生成する合成CSVです。元・改善は全9ケース、縮小例は大規模summaryの2入力を検査します。判定閾値はその環境で測定した元・改善の値から決定し、`oracle.py` で保存済み縮小版の条件成立を確認します。最後の `verify.py --candidate` は縮小版の2入力を各3回計測する操作で、単独では閾値の合否を判定しません。実測値は環境・版・割当器に依存し、記事と同じバイト数になる必要はありません。観測対象はレポート生成区間における呼出しスレッドのD GC累積割当カウンタの差であり、ピークRSSや全プログラムの割当量ではありません。

## 基本例と実際の削減を試す

記事本文の各節に記載したコマンドを使います。基本例は、不要な生成物を含まない `basic/work/` を用意し、`basic/` の直下で実行します。以前の `work.reduced/` がある場合、DustMiteは上書きしないので、残したい結果は別名に移してから実行してください。

GC割当量の小例では、このディレクトリの `driver.d`、`oracle.py`、`work/` を新しい作業ディレクトリへコピーし、記事の手順に従います。応用例も本文の専用コピーの手順に従ってください。`timeout --version` または `gnutimeout --version` でGNU coreutils版を確認し、コマンド名・絶対パスを本文の手順に合わせて指定します。

判定器と入力・期待結果は削減対象外に置き、開始前に元コードで判定が成立することを確認します。時間切れ時の出力を採用する場合は、対象ジョブが停止したことを確認してから、今回の出力を新規ビルドし同じ条件で再判定してください。途中結果を正常終了と扱わないでください。記事の追加削減手順のように、再判定済みの候補を別名でコピーし、同じ入力・閾値・判定器で探索を続けることもできます。保存済みの縮小例はこの追加探索で内容が変わらず、正常終了したものです。

## 記事・コードの検査

`examples/dustmite-memory/` から実行します。

```sh
node ci/check-article.mjs ../../articles/dustmite-memory.md
python3 -B ci/check-runtime.py
```

動的検査ではPATH上の`dmd`を一つ選び、版の検査とすべてのDコードのコンパイルに同じ実行ファイルを使用します。検査中は環境変数`DMD`もこの実行ファイルに揃えます。個別の計測スクリプトで別のDMDを指定する場合は、その版を自分で確認してください。

静的検査は記事内の名前付きコードと改善差分を照合します。動的検査は基本の診断と負対照、最小GC例、請求明細の元・改善・保存済み再現コードを検査します。DustMiteによる削減の再実行、掲載した歴史的測定値の完全一致、Zennの表示検査はこのCIに含みません。
