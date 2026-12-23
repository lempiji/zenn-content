---
title: "メモリ割当量を条件にしてDustMiteで原因を絞り込む"
emoji: "🔍"
type: "tech"
topics: ["dlang", "dustmite", "gc"]
published: true
---

[![dustmite-memory](https://github.com/lempiji/zenn-content/actions/workflows/test-dustmite-memory.yml/badge.svg)](https://github.com/lempiji/zenn-content/actions/workflows/test-dustmite-memory.yml)

プログラムが正しく動くようになったものの、思ったよりメモリを使っている、ということがあります。調べようにも、読むべきコードが多すぎてどこから手を付けたらよいか分からないこともあります。

今回はD言語のソースコード削減ツールであるDustMiteを使って、GC割当量が多い処理の調査範囲を絞ってみます。後半では、設定や入出力など複数の機能を持つ、請求明細を集計するサンプルCLIアプリケーションを題材に、過剰な割当を再現するコードから、元のプログラムで見直すべき処理を探ります。

まずコンパイルエラーを残す基本例で使い方を確認し、次にGC割当量を条件に加えます。最後のアプリケーションの例では、全体集計の結果と過剰な割当を残しながら、5ファイルのコードを1ファイルに削減します。削減したコードを読み、元のコードでどの1行を変えればよいか見つけてみてください。

## DustMiteとは

[DustMite](https://github.com/CyberShadow/DustMite/wiki) は、指定した条件を満たすようにソースコードを小さくしていくツールです。例えば、数千行のプログラムをコンパイルしたときに特定のエラーが出るなら、そのエラーが残る範囲でコードを削っていくことができます。

何を残すべきかは利用者が条件コマンドで指定します。DustMiteはソースコードの一部を取り除いてそのコマンドを実行し、終了コード0なら削除を採用します。0以外なら採用せず、別の削除を試します。

つまり、DustMiteにエラーの意味や原因を理解させる必要はありません。調べたい現象が残っているかを、コマンドで判定できればよいのです。

## DustMiteを使う準備

今回は単体の `dustmite` コマンドを使います。D言語の環境がまだなければ、[D言語環境構築 2025年版](https://zenn.dev/outlandkarasu/articles/ceeb5f31cbd543) が参考になります。[DMD公式のダウンロードページ](https://dlang.org/download.html) からDMDを入手できます。今回使用するDMD 2.114.0のLinux x86-64配布物には[DustMiteも同梱されています](https://dlang.org/dmd-linux.html#files)。

DMDを導入してPATHを設定したら、`dmd --version` と `dustmite --help` で両方のコマンドが使えることを確認してください。検証環境はLinux x86-64（WSLを含む）、DMD 2.114.0と同梱のDustMite、Python 3.14.4です。後半の手順ではGNU版の `timeout` も使います。UbuntuなどではGNU版が `gnutimeout` という名前で入っている場合もあります。`timeout --version` または `gnutimeout --version` の表示がGNU coreutilsであることを確認してください。

DUBにも `dub dustmite` というコマンドがありますが、今回は任意の判定コマンドを渡し、独自の計測器と複数の入力を使いたいので、単体版で進めます。

この記事で使うサンプルと実行手順は、次のリポジトリで配布しています。

[再現用コードと実行手順（README）](https://github.com/lempiji/zenn-content/tree/main/examples/dustmite-memory)

## 1. コンパイルエラーを残して再現コードを小さくする

例えば、固定長のブロックを扱うプログラムに、ブロックの大きさが4096バイトの倍数でなければならないという制約があるとします。

```d:work/main.d
enum blockSize = 1024;
enum headerSize = 16;

static assert(blockSize % 4096 == 0,
              "block size must be a multiple of 4096");

ubyte[] makeBlock()
{
    auto block = new ubyte[blockSize];
    block[0] = cast(ubyte)headerSize;
    return block;
}
```

この設定では `static assert` が失敗します。今回はこの診断を再現するコードだけを残してみます。

### 判定器を作る

この例では `basic/` を作業ディレクトリにします。次のように配置します。削減するのは `work/` の中だけで、判定器 `check.sh` は `basic/` の直下に置きます。

```text
basic/
├── check.sh
└── work/
    └── main.d
```

```sh:check.sh
#!/bin/sh
log=$(mktemp) || exit 1
trap 'rm -f "$log"' 0

dmd -c -o- main.d > "$log" 2>&1
status=$?
[ "$status" -eq 1 ] || exit 1
grep -F 'Error: static assert' "$log" |
    grep -Fq 'block size must be a multiple of 4096'
```

判定器では、DMDの終了コードが1で、目的の診断が出ている場合だけを成功（終了コード0）とします。コンパイルが成功した場合や、目的の診断が出ない場合は非0を返します。

### DustMiteでコードを削減する

`work/` に不要な生成物がないことを確かめ、`basic/` の直下で次のコマンドを実行します。DustMiteは `work/` の隣に `work.reduced/` を作り、削減結果を保存します。以前の `work.reduced/` がある場合は上書きせず停止するので、残したい結果は別名に移してから実行してください。

```sh
(cd work && sh ../check.sh) || exit 1
dustmite work 'sh ../check.sh' || exit 1
(cd work.reduced && sh ../check.sh) || exit 1
```

1行目で元のコードが条件を満たすことを確かめ、2行目で削減します。DustMiteは削減候補のディレクトリで判定器を実行するため、`../check.sh` を指定します。3行目では削減後のコードでも同じ条件が成立するかを確認します。

実行後のディレクトリ構成は次のようになります。元の `work/main.d` と判定器 `check.sh` はそのまま残ります。

```text
basic/
├── check.sh
├── work/
│   └── main.d
└── work.reduced/
    └── main.d
```

### 削減結果を読む

元のコードは次の診断でコンパイルに失敗し、判定器は0を返しました。

```text
main.d(4): Error: static assert: "block size must be a multiple of 4096"
```

削減結果の `work.reduced/main.d` は、次の2行です。

```d
static assert(0,
              "block size must be a multiple of 4096");
```

元の定数や配列の処理はなくなり、同じエラーメッセージを発生させる `static assert` だけが残っています。元のコードの `blockSize` を4096に変えて正常にコンパイルできるようにした場合や、別の診断文に置き換えた場合には、判定器は非0を返します。


ここで、元の `blockSize % 4096 == 0` という式まで `0` に置き換わっていることに注目してください。エラーは残りましたが、元の制約の意味は残っていません。判定器が要求したのは特定の診断であって、その式や変数ではないためです。

得られた縮小コードはエラーの再現例であり、そのまま元のプログラムへ適用する修正ではありません。どのような条件を残すかによって、削減したコードから何が読み取れるかも変わります。元の処理を調査するなら、縮小コードと元コードを比較して対応関係を追うことが重要です。

## 2. メモリ条件を付けて問題箇所が残るようにする

前述の例では特定のコンパイルエラーを条件としました。正常に動作するプログラムでも、例えば次のような条件で削減できます。

> 計算結果が期待どおりであり、かつ、GCによる割当量が一定以上であること。

| 候補コードの実行結果 | GC割当量 | 今回の削除候補 |
| --- | --- | --- |
| 期待どおり | 閾値以上 | 採用 |
| 期待どおり | 閾値未満 | 棄却 |
| 期待と異なる、または実行できない | 問わない | 棄却 |

メモリ消費を減らすために、割当量の大きい処理が残るようにコードを削り、そこから改善策を考える、というのがポイントです。

### 何を測るか

今回使うのは、`core.memory.GC.allocatedInCurrentThread()` です。[DMD 2.114.0のcore.memoryの実装・説明](https://github.com/dlang/dmd/blob/v2.114.0/druntime/src/core/memory.d)にあるように、現在のスレッドのGC割当カウンタを取得できます。割当を観測する手軽な指標ですが、すべてのメモリ確保経路の総量を表すとは限りません。

調べたい処理の直前と直後でこの値を取得し、差を取ります。GCによって回収される一時配列が多数作られるような処理を調べたいときに使える指標です。

注意したいのは、この差が処理後に生き残ったオブジェクトのサイズや、OSから見たピークメモリ使用量ではないことです。別スレッドの割当やGCを経由しない確保も対象外です。今回は単一スレッドでGC割当量が多いという現象に絞ります。メモリリークの有無をこの値だけで判断するものではありません。

### 小さなGC割当の例で仕組みを確認する

まず、割当量の条件によってどの処理が残るのか、小さな例で確かめます。大きさの異なる2つの配列を確保するコードを用意します。

```d:work/workload.d
// work/workload.d
module workload;

void expensive()
{
    auto scratch = new ubyte[1024 * 1024];
    scratch[0] = 7;
}

void incidental()
{
    auto scratch = new ubyte[4096];
    scratch[0] = 3;
}

ulong runWorkload()
{
    expensive();
    incidental();
    return 42;
}
```

大きな確保と小さな確保を行い、最後に42を返します。大きな確保が残るように、今回は512 KiB以上という条件を選びました。まず元のコードを計測し、この条件を満たすことを確かめます。

#### 計測するコードを削減対象の外に置く

候補ごとに変えるのは調べたい処理だけです。同じ範囲を同じ方法で測るため、計測用の `driver.d` は削減対象の `work/` の外に固定します。

```d:driver.d
// driver.d (workの外に固定)
import core.memory : GC;
import core.stdc.stdio : printf;
import workload : runWorkload;

void main()
{
    const before = GC.allocatedInCurrentThread();
    const result = runWorkload();
    const after = GC.allocatedInCurrentThread();
    assert(after >= before);
    printf("GC_BYTES=%llu CHECKSUM=%llu\n", after - before, result);
}
```

このコードは、対象処理の実行結果とGC割当量を1行で出力します。

#### 判定器を作る

判定器は削減候補のディレクトリで起動されます。そこでコンパイルし、実行結果が期待どおりでGC割当量が閾値以上であれば0を返すようにします。今回は割当量のばらつきにも備えて、別々のプロセスで3回実行し、すべてが条件を満たした場合に0を返します。実行回数は、対象の安定性や判定にかかる時間に応じて選ぶ値です。

:::details GC割当量を判定するスクリプト（oracle.py）
```python:oracle.py
import re
import subprocess
import tempfile
from pathlib import Path

PATTERN = re.compile(rb"GC_BYTES=([0-9]{1,20}) CHECKSUM=42\n?")
THRESHOLD = 512 * 1024

def accepts(samples):
    if len(samples) != 3:
        return False
    for rc, out in samples:
        m = PATTERN.fullmatch(out)
        if rc != 0 or not m or not THRESHOLD <= int(m.group(1)) <= 2**64 - 1:
            return False
    return True

def main():
    driver = Path(__file__).resolve().parent / "driver.d"
    try:
        with tempfile.TemporaryDirectory() as temp:
            exe = Path(temp) / "probe"
            build = subprocess.run(
                ["dmd", "-I.", "-od=" + temp, "-of=" + str(exe),
                 str(driver), "workload.d"],
                capture_output=True, timeout=30,
            )
            if build.returncode != 0:
                return 1
            samples = []
            for _ in range(3):
                run = subprocess.run([str(exe)], capture_output=True, timeout=5)
                samples.append((run.returncode, run.stdout))
            return 0 if accepts(samples) else 1
    except (OSError, subprocess.TimeoutExpired):
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
```
:::

毎回一時ディレクトリにビルドするのは、以前の実行ファイルや生成物を判定に使ったり、削減対象に混ぜたりしないためです。

DustMiteが見るのは、判定コマンドの終了コードが0かどうかです。コンパイルできない場合、出力が異なる場合、割当量が閾値に達しない場合など、条件を満たさない理由ごとに終了コードを変える必要はありません。

#### DustMiteでコードを削減する

ここまでの3ファイルを次のように配置します。

```text
memory-example/
├── driver.d
├── oracle.py
└── work/
    └── workload.d
```

次のコマンドは、上の3ファイルを配置した新しい `memory-example/` の直下で実行します。配布コードを使う場合は、`examples/dustmite-memory/` から `driver.d`、`oracle.py`、`work/` を新しいディレクトリへコピーしてください。GNU版のコマンド名が `gnutimeout` の場合は、以下の `timeout` を `gnutimeout` に読み替えてください。

```sh
if [ -e work.reduced ] || [ -L work.reduced ]; then
    exit 1
fi
(cd work && python3 ../oracle.py) || exit 1
# -j0 が先読み無効であることを実機版で確認してから実行
timeout --kill-after=5s 295s dustmite -j0 work 'python3 ../oracle.py'
rc=$?
printf 'dustmite_exit=%s\n' "$rc"
[ "$rc" -eq 0 ] || exit "$rc"
```

この手順では、元のコードで判定器が0を返すことを確認してから、GNU版の `timeout` で時間の上限を設けて削減を実行します。DustMiteが正常終了したら、次の節で結果を読みます。時間切れなどで終了した場合の途中結果の扱いは、後半の応用例で説明します。

#### 削減結果を読む

削減すると、`work.reduced/workload.d` には次のコードが残りました。

```d
void expensive()
{
new ubyte[1024 * 1024];
}

ulong runWorkload()
{
    expensive;
    return 42;
}
```

狙いどおり、大きな配列を確保する処理と、計算結果を返すためのコードだけが残りました！ 元のコードと削減後のコードを計測して比べてみましょう。

| | 元 | 削減後 |
| --- | ---: | ---: |
| 計算結果 | 42 | 42 |
| GC割当量（バイト） | 1,060,864 | 1,052,672 |
| 512 KiB以上 | ○ | ○ |

4 KiBの配列確保と両配列への代入はなくなりましたが、約1 MiBの配列を確保する処理は残っています。


手元で試す場合も、まず出力先の `work.reduced` に対して同じ判定器を実行します。条件が維持されていれば、`diff` で削除された処理と残った処理を読み比べられます。

```sh
(cd work.reduced && python3 ../oracle.py) || exit 1
diff -ru work work.reduced
```

この例では、残ったコードを読むだけで大きな配列確保を見つけられます。実際のプログラムでは、割当を行う箇所だけでなく、そこに至る呼出しをたどることで、そもそもその配列が必要なのかという観点からも調査できます。

実際のアプリケーションで同じことをするには、どの入力・操作で問題が起こるのかを決め、その操作の結果を判定条件にします。例えば集計結果を調べたいなら、正しい集計結果が得られることを要求します。調査対象ではない他の機能まで動作するよう求めると、問題に無関係な処理も残りやすくなります。逆に割当量だけを条件にすると、別の処理で大量に確保するだけのコードが残るかもしれません。計測する処理の範囲を固定し、縮小後の処理が元のどこに対応するかも確かめます。

## 3. 残った処理をたどり、元のアプリケーションの過剰確保を直す

ここからは、請求明細を集計するサンプルCLIアプリケーションを使います。全体集計を実行するとGC割当が発生するので、どの処理を見直せばよいか調べてみましょう。

### 元のアプリケーション

このアプリケーションには、全体集計（有効明細の件数・合計金額・最大金額）、明細一覧、カテゴリ別集計の3種類の集計機能があります。そのほか、設定の読込、CSVの入出力、詳細ログ、実行計画だけを表示するdry-runがあります。

入力CSVの `quantity` × `unit_price` を金額とし、`cancelled=1` の明細を除きます。全体集計では件数・合計・最大を1行のCSVデータとして出力します。

調査対象は次の5ファイル（214非空行）ですが、今回は全体集計だけに注目します。全コードを読む必要はなく、後で削減前後の呼出しを比較します。

```text
work/
├── app.d       # 実行制御、dry-run、ログ
├── config.d    # 設定の読込と検証
├── input.d     # CSVの読込、明細の検証
├── reports.d   # レポートの選択と集計
└── output.d    # CSVへの変換、保存
```

```text
runApplication
├── loadSettings
├── dry-run / ログ
├── readInvoiceLines
├── makeReport                 ← この呼出しを計測
│   ├── summarize             (summary)
│   ├── itemizedAmounts       (detail)
│   └── summarizeByCategory   (category)
└── saveReport                 ← 種類ごとに出力が分岐
```

:::details 元のアプリケーションの全コード（削減対象5ファイル）
```d:application-example/work/app.d
module app;

import config : loadSettings;
import input : readInvoiceLines;
import measurement : Measurement;
import output : saveReport;
import reports : makeReport;
import std.file : exists;
import std.exception : enforce;
import std.stdio : stderr;

void runApplication(string configPath, ref Measurement measurement)
{
    const settings = loadSettings(configPath);
    if (settings.dryRun)
    {
        enforce(exists(settings.input), "missing input");
        stderr.writeln("dry-run: ", settings.kind, " ", settings.input, " -> ", settings.output);
        return;
    }
    if (settings.verbose)
        stderr.writeln("reading invoices: ", settings.input);
    auto lines = readInvoiceLines(settings.input);
    if (settings.verbose)
        stderr.writeln("building ", settings.kind, " from ", lines.length, " rows");
    const report = measurement.observe(() => makeReport(settings.kind, lines));
    saveReport(settings.output, report);
    if (settings.verbose)
        stderr.writeln("wrote ", settings.output);
}
```

```d:application-example/work/config.d
module config;

import invoice_types : ReportKind;
import std.exception : enforce;
import std.file : readText;
import std.string : splitLines, strip;

struct Settings
{
    string input;
    string output;
    ReportKind kind;
    bool verbose;
    bool dryRun;
}

private bool parseBool(string value)
{
    if (value == "true")
        return true;
    enforce(value == "false", "invalid boolean");
    return false;
}

Settings loadSettings(string path)
{
    Settings settings;
    bool[string] seen;
    foreach (line; readText(path).splitLines)
    {
        import std.string : indexOf;
        const separator = line.indexOf('=');
        enforce(separator > 0, "invalid config line");
        const key = line[0 .. separator].strip;
        const value = line[separator + 1 .. $].strip;
        enforce(value.length && key !in seen, "empty or duplicate config entry");
        seen[key] = true;
        switch (key)
        {
            case "input": settings.input = value; break;
            case "output": settings.output = value; break;
            case "verbose": settings.verbose = parseBool(value); break;
            case "dry_run": settings.dryRun = parseBool(value); break;
            case "kind":
                switch (value)
                {
                    case "summary": settings.kind = ReportKind.summary; break;
                    case "detail": settings.kind = ReportKind.detail; break;
                    case "category": settings.kind = ReportKind.category; break;
                    default: throw new Exception("unknown report kind");
                }
                break;
            default: throw new Exception("unknown config key");
        }
    }
    enforce(seen.length == 5, "config requires input, output, kind, verbose and dry_run");
    enforce(settings.input != settings.output, "input and output must differ");
    return settings;
}
```

```d:application-example/work/input.d
module input;

import invoice_types : Line;
import std.conv : to;
import std.exception : enforce;
import std.stdio : File;
import std.string : split, strip;

private ulong parseNumber(scope const(char)[] field)
{
    enforce(field.length, "empty numeric field");
    foreach (digit; field)
        enforce(digit >= '0' && digit <= '9', "invalid numeric field");
    return to!ulong(field);
}

Line[] readInvoiceLines(string path)
{
    auto file = File(path, "r");
    enforce(file.readln().strip == "category,quantity,unit_price,cancelled",
            "invalid invoice header");
    Line[] lines;
    foreach (line; file.byLineCopy)
    {
        auto fields = line.strip.split(",");
        enforce(fields.length == 4, "invoice row requires four fields");
        enforce(fields[0] == "A" || fields[0] == "B" || fields[0] == "C",
                "invalid category");
        const quantity = parseNumber(fields[1]);
        const price = parseNumber(fields[2]);
        enforce(price == 0 || quantity <= ulong.max / price, "amount overflows");
        enforce(fields[3] == "0" || fields[3] == "1", "invalid cancellation flag");
        lines ~= Line(fields[0].idup, quantity, price, fields[3] == "1");
    }
    return lines;
}
```

```d:application-example/work/reports.d
module reports;

import invoice_types : CategoryTotals, Line, Report, ReportKind, Totals;
import std.algorithm.iteration : filter, map;
import std.algorithm.sorting : sort;
import std.array : array;
import std.exception : enforce;

private void add(ref Totals totals, ulong amount)
{
    enforce(amount <= ulong.max - totals.total, "total overflows");
    ++totals.count;
    totals.total += amount;
    if (amount > totals.largest)
        totals.largest = amount;
}

private auto activeAmounts(const(Line)[] lines)
{
    return lines.filter!(line => !line.cancelled)
                .map!((line) {
                    ulong amount = line.quantity * line.unitPrice;
                    return amount;
                });
}

private ulong[] itemizedAmounts(const(Line)[] lines)
{
    return activeAmounts(lines).array;
}

private Totals summarize(const(Line)[] lines)
{
    Totals result;
    foreach (amount; itemizedAmounts(lines))
        add(result, amount);
    return result;
}

private CategoryTotals[] summarizeByCategory(const(Line)[] lines)
{
    Totals[string] totals;
    foreach (const ref line; lines)
        if (!line.cancelled)
        {
            const amount = line.quantity * line.unitPrice;
            if (auto existing = line.category in totals)
                add(*existing, amount);
            else
            {
                Totals group;
                add(group, amount);
                totals[line.category] = group;
            }
        }
    CategoryTotals[] result;
    foreach (category, group; totals)
        result ~= CategoryTotals(category, group);
    result.sort!((a, b) => a.category < b.category);
    return result;
}

Report makeReport(ReportKind kind, const(Line)[] lines)
{
    Report result;
    result.kind = kind;
    final switch (kind)
    {
        case ReportKind.summary: result.totals = summarize(lines); break;
        case ReportKind.detail: result.amounts = itemizedAmounts(lines); break;
        case ReportKind.category: result.groups = summarizeByCategory(lines); break;
    }
    return result;
}
```

```d:application-example/work/output.d
module output;

import invoice_types : Report, ReportKind;
import std.array : appender;
import std.exception : enforce;
import std.file : exists, write;
import std.format : formattedWrite;

void saveReport(string path, const ref Report report)
{
    enforce(!exists(path), "output already exists");
    auto csv = appender!string;
    final switch (report.kind)
    {
        case ReportKind.summary:
            csv.put("count,total,largest\n");
            auto t = report.totals;
            csv.formattedWrite("%s,%s,%s\n", t.count, t.total, t.largest);
            break;
        case ReportKind.detail:
            csv.put("amount\n");
            foreach (amount; report.amounts)
                csv.formattedWrite("%s\n", amount);
            break;
        case ReportKind.category:
            csv.put("category,count,total,largest\n");
            foreach (ref group; report.groups)
                csv.formattedWrite("%s,%s,%s,%s\n", group.category,
                    group.totals.count, group.totals.total, group.totals.largest);
            break;
    }
    write(path, csv.data);
}
```
:::

### 判定条件と計測範囲を決める

今回は `kind=summary` の操作だけを調査します。CSVの読込や保存は計測範囲から外し、レポートの種類選択と生成を囲む `measurement.observe` の中で計測します。

応用例は上の5ファイルだけではビルドできないので、`application-example/` の配布コード一式を使います。削減対象は `work/` だけです。観測器、起動器、共有型、入力と期待出力は削減対象の外に置きます。判定器は、起動器の標準出力 `GC_BYTES=...` と、アプリケーションが保存するCSVを確認します。

明細データは固定した2種類のCSVです。取消明細を除く件数・合計・最大値をPythonの逐次集計で別途求め、期待レポートを固定します。

| 入力 | 入力明細数 | 有効件数 | 合計金額 | 最大金額 |
| --- | ---: | ---: | ---: | ---: |
| first | 131,072 | 104,857 | 62,909,672 | 1,400 |
| second | 98,304 | 78,643 | 47,183,498 | 1,400 |

今回は改善候補を用意した比較実験なので、元のGC割当カウンタ差の最小値8,160 Bと改善候補の最大値0 Bの中間を超える最小整数、4,081 Bを閾値に設定しました。元・改善候補は両入力を各3回測定して閾値を決め、削減中は候補ごとに両入力を各1回判定します。

一般の調査では、調べたい割当がなくなると条件を満たさなくなるように閾値を決めます。対象の割当が計測区間の大部分を占めるなら、まず元の割当量の8〜9割を目安に試すとよいでしょう。例えば、元の割当量を100としたとき、調べたい割当を取り除くと75になり、別の不要な処理だけを取り除くと90になるなら、閾値85で後者だけを採用できます。

対象の割合が小さい場合は、計測範囲や入力を絞ったり、異なる閾値で別々に削減して比較したりします。計測値にばらつきがある場合は、複数回測定してから決めます。元のコードで条件が成立することを確かめ、1回の削減の途中で閾値は変えないようにします。

削減中は候補を毎回新規ビルドし、両入力での正常終了、期待CSVとの完全一致、有効な観測1回、閾値以上を判定します。明細一覧やカテゴリ別集計、dry-runまで動作する必要はありません。何度もコンパイルするという力技が許されるのも、Dのコンパイルが速いからですね。

### DustMiteでコードを削減する

ここからは、どの処理が削減され、残ったコードからどのように改善箇所を見つけたのかを見ていきます。削減を実行せずに調査の流れを追いたい場合は、次の「削減結果を読む」へ進んでください。

手元でも結果を確かめたい場合は、再現用READMEの [まずは保存済みの3版を比較する](https://github.com/lempiji/zenn-content/blob/main/examples/dustmite-memory/README.md#まずは保存済みの3版を比較する) を参照してください。元のアプリケーション、削減後の再現コード、修正後のアプリケーションを、削減を実行せずに比較できます。

:::details 実際にDustMiteで削減する手順（探索の再開を含む）

以下は、改善候補を用意済みの今回の比較実験で、削減そのものを試す手順です。一般の調査では改善候補を先に用意する必要はありません。固定した観測器や保存済みの再現用コードを保護し、実行ごとの生成物を分離するため、削減対象の `work/` は専用の一時領域にコピーします。以下の操作は、別に起動したシェル（`sh` など）の中で続けて実行します。次のコードでは `gnu_timeout` に、準備の節で確認したGNU版コマンドの絶対パスを指定してください。

```sh
# application-example/ の直下。実環境に合わせて絶対パスを指定
export DMD=/absolute/path/to/dmd
dustmite=/absolute/path/to/dustmite
gnu_timeout=/usr/bin/gnutimeout # 環境によっては /usr/bin/timeout
project=$PWD
box=$(mktemp -d) || exit 1
mkdir "$box/tmp" || exit 1
export TMPDIR="$box/tmp"
python3 -B verify.py "$box/fixtures" > "$box/measurements.json" || exit 1
T=$(python3 -B -c 'import json,sys; print(json.load(open(sys.argv[1]))["threshold"])' \
    "$box/measurements.json") || exit 1
cp -R work "$box/reduction" || exit 1
(cd "$box/reduction" && python3 -B "$project/oracle.py" "$box/fixtures/manifest.json" "$T") || exit 1
```

同じシェルで削減を実行します。長い探索を区切って試せるよう、ここでは約15分でいったん時間制限を設けます。作業パスにはシェルの引用符などを含めないようにしてください。

```sh
if [ -e "$box/reduction.reduced" ] || [ -L "$box/reduction.reduced" ]; then
    exit 1
fi
(cd "$box" && "$gnu_timeout" --verbose --kill-after=5s 895s "$dustmite" -j0 reduction \
    "python3 -B '$project/oracle.py' '$box/fixtures/manifest.json' '$T'")
rc=$?
printf 'dustmite_exit=%s\n' "$rc"
```

終了コード0なら、今回の出力を同じ判定器で再確認し、その結果を調査に使えます。終了コードが124で、時間切れによるシグナル送信の診断が出た場合は、今回の処理と子プロセスが停止し、今回の出力が残っていることを確かめた場合に限り、中間候補として再判定します。それ以外の終了値、または停止・出力の由来を確認できない場合は中止してください。入力コピーや未採用の試行用ディレクトリを削減結果として扱わないようにします。

```sh
# 削減ジョブの停止と今回の出力であることを確認した後に実行
[ -d "$box/reduction.reduced" ] || exit 1
(cd "$box/reduction.reduced" && python3 -B "$project/oracle.py" "$box/fixtures/manifest.json" "$T") || exit 1
python3 -B verify.py "$box/fixtures" --candidate "$box/reduction.reduced" || exit 1
```

初回の実測では約895秒で時間制限に達し（終了コード124）、再判定に合格する中間候補が得られました。時間切れの場合は、その候補から同じ条件で削減を続けられます。例えば、上の再判定に合格した `reduction.reduced/` を、新しい名前でコピーして実行します。

```sh
[ "$rc" -eq 124 ] || exit 1
[ ! -e "$box/continuation" ] && [ ! -L "$box/continuation" ] || exit 1
[ ! -e "$box/continuation.reduced" ] && [ ! -L "$box/continuation.reduced" ] || exit 1
cp -R "$box/reduction.reduced" "$box/continuation" || exit 1
(cd "$box" && "$gnu_timeout" --verbose --kill-after=5s 4495s "$dustmite" -j0 continuation \
    "python3 -B '$project/oracle.py' '$box/fixtures/manifest.json' '$T'")
rc=$?
[ "$rc" -eq 0 ] || exit "$rc"
(cd "$box/continuation.reduced" && python3 -B "$project/oracle.py" "$box/fixtures/manifest.json" "$T") || exit 1
python3 -B verify.py "$box/fixtures" --candidate "$box/continuation.reduced" || exit 1
```

実測では中間候補から同じ2入力・閾値4,081 Bで探索を続けると、1,152回の試行、3分36.250秒（DustMiteの表示時間）で正常終了しました。結果は中間候補とバイト単位で同一で、同じ判定器による再判定にも合格しています。つまり、この候補では追加探索でさらに削れる箇所は見つかりませんでした。3分36秒は追加探索だけの時間であり、元のコードから一度に削減した場合の所要時間ではありません。正常終了は指定条件で探索が終わったことを示すもので、最小のコードであることを保証するものではありません。

調査に使うコードと計測結果を保存し、処理の停止を確認してから、この実行専用の一時領域を片付け、作業用のシェルを終了します。GNU timeoutの終了値だけで停止や収束を判断しません。

:::

### 削減結果を読む

正常終了した削減結果では、5ファイルが1ファイルにまとまり、非空行は214行から111行になりました。次は実際に得られたコードです。手作業で整理したコードではありません。

:::details 削減後の再現コード（全118行）
```d:application-example/reduced/app.d
import measurement ;
void runApplication(string configPath, ref Measurement measurement)
{
    const settings = loadSettings(configPath);
    auto lines = readInvoiceLines(settings.input);
    const report = measurement.observe(() => makeReport(settings.kind, lines));
    saveReport(settings.output, report);
}
import invoice_types ;
import std;
struct Settings
{
    string input;
    string output;
    ReportKind kind;
}

Settings loadSettings(string path)
{
    Settings settings;
    foreach (line; readText(path).splitLines)
    {
        const separator = line.indexOf('=');
        const key = line[0 .. separator];
        const value = line[separator + 1 .. $];
        switch (key)
        {
            case "input": settings.input = value; break;
            case "output": settings.output = value; break;
            default: new Exception("unknown config key");
        }
    }
    return settings;
}
ulong parseNumber(const(char)[] field)
{
    return to!ulong(field);
}

Line[] readInvoiceLines(string path)
{
    auto file = File(path);
file.readln;
    Line[] lines;
    foreach (line; file.byLineCopy)
    {
        auto fields = line.split(",");
        const quantity = parseNumber(fields[1]);
        const price = parseNumber(fields[2]);
        lines ~= Line([], quantity, price, fields[3] == "1");
    }
    return lines;
}
import std.file : exists, write;
void saveReport(string path, const Report report)
{
    auto csv = appender!string;
    final switch (report.kind)
    {
        case ReportKind.summary:
            csv.put("count,total,largest\n");
            auto t = report.totals;
            csv.formattedWrite("%s,%s,%s\n", t.count, t.total, t.largest);
            break;
        case ReportKind.detail:
            csv.put("amount\n");
            break;
        case ReportKind.category:
            csv.put("category,count,total,largest\n");
    }
    write(path, csv.data);
}
void add(ref Totals totals, ulong amount)
{
    ++totals.count;
    totals.total += amount;
    if (amount > totals.largest)
        totals.largest = amount;
}

auto activeAmounts(const(Line)[] lines)
{
    return lines.filter!(line => !line.cancelled)
                .map!((line) {
                    ulong amount = line.quantity * line.unitPrice;
                    return amount;
                });
}

ulong[] itemizedAmounts(const(Line)[] lines)
{
    return activeAmounts(lines).array;
}

Totals summarize(const(Line)[] lines)
{
    Totals result;
    foreach (amount; itemizedAmounts(lines))
        add(result, amount);
    return result;
}

CategoryTotals[] summarizeByCategory()
{
    CategoryTotals[] result;
    return result;
}

Report makeReport(ReportKind kind, const(Line)[] lines)
{
    Report result;
    final switch (kind)
    {
        case ReportKind.summary: result.totals = summarize(lines); break;
        case ReportKind.detail: result.amounts = itemizedAmounts(lines); break;
        case ReportKind.category: result.groups = summarizeByCategory;     }
    return result;
}
```
:::

どのような処理が削減されたかにも注目してみましょう。

| 処理 | 元のコード | 削減後 |
| --- | --- | --- |
| 設定 | 種類・ログ・dry-runの指定と検証 | input/outputの読込。種類は既定値を使用 |
| 実行制御 | dry-run、verboseの分岐 | 実装が削られた |
| 入力 | 列・カテゴリ・数値・取消・オーバーフローの検証 | 必要な明細値の読み取りが残る。`enforce` による検証はなくなった |
| カテゴリ集計 | 連想配列による集計とソート | 空の結果を返すだけになった |
| 明細出力 | 各金額を出力するループ | ループがなくなった |
| 全体集計 | 件数・合計・最大金額、金額の配列化 | 件数・合計・最大金額の計算と不要な配列化が残る |

種類を読み取る処理まで消えたのは、共有型の列挙の既定値が `summary` であり、固定した調査操作が全体集計だけだからです。明細やカテゴリの分岐の枠は一部残っていますが、その機能を維持しているわけではありません。

両入力で期待CSVと観測区間のGC割当量を保ったまま、設定の検証や、明細一覧・カテゴリ別集計のための処理を読み分ける必要がなくなりました。これなら全体集計の処理に集中できますね。

### 元のプログラムを改善する

条件を保ったまま残った呼出しを末端までたどると、割当の原因候補を探しやすくなります。残った全体集計の処理を呼出し順にたどってみましょう。

```text
runApplication
  └─ measurement.observe
      └─ makeReport
          └─ summarize
              └─ itemizedAmounts
                  └─ activeAmounts(lines).array
```

残った `summarize` は `itemizedAmounts(lines)` の結果を反復しています。`itemizedAmounts` の本体は `return activeAmounts(lines).array;` の1行です。`activeAmounts(lines)` は遅延評価されるRangeですが、この例では呼出しの末端にある `.array` で配列として実体化しています。全体集計で必要なのは個々の金額を順に読むことであり、一覧として配列にしておく必要はありません。ここが修正候補です。

縮小コードで `summarize` の反復対象を `activeAmounts(lines)` に変更すると、両入力で同じ期待CSVを得ながら、観測区間のGC割当カウンタ差は0バイトになります。元のコードにも同じ変更を適用します。`application-example/work/reports.d` の変更は次の1行です。

```diff
-    foreach (amount; itemizedAmounts(lines))
+    foreach (amount; activeAmounts(lines))
```

一覧を返す `itemizedAmounts` は別の機能に必要なので残します。縮小コードをアプリケーションの修正版として使うのではなく、原因調査で得た知見を元のコードに反映します。

次の表は、反復対象を1行変える前後のGC割当カウンタの差です。

| 入力 | 元 | 削減後の再現例 | 元コードへの修正後 |
| --- | ---: | ---: | ---: |
| first | 8,160 B | 8,160 B | 0 B |
| second | 409,568 B | 409,568 B | 0 B |

元と改善版は全体集計・明細一覧・カテゴリ別集計・空入力・dry-run・異常入力の固定8ケースに加え、カテゴリをB、Aの順に読んでもA、Bの順で出力する対照にも合格しています。縮小コードで見つけた変更を元のアプリケーションに適用し、全体集計に加えてほかの機能も確認するのがポイントです。

表の数値は観測区間における呼出しスレッドのGC割当カウンタの差です。配列の要素数と要素サイズから求めた容量とは一致するとは限りません。今回の0 Bはこのカウンタ差が0だったという結果であり、すべての割当経路で割当がなかったことや、プロセス全体のメモリ消費量を示すものではありません。


## おわりに

コンパイルエラーだけでなく、GC割当量のような数値も判定条件にすれば、DustMiteで調べたい処理を絞り込めます。今回のアプリケーションでは、全体集計に不要な配列化を特定し、元のコードの反復対象を1行変えることで、集計結果を保ったまま観測区間のGC割当カウンタ差を0 Bにできました。

大きなプログラムを前にして、どこから読めばよいか分からないとき、独自の判定器（oracle）を書けば、エラーだけでなくメモリ割当など、調べたい現象を残してコードを絞り込めます。もっと便利な使い方を見つけたら、ぜひ記事にして共有してください。