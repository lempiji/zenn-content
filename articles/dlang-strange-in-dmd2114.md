---
title: "世にも奇妙なD言語 2026 ― 未来への扉"
emoji: "🎭"
type: "tech"
topics: ["dlang", "compiler"]
published: false
---

[![dlang-strange-in-dmd2114](https://github.com/lempiji/zenn-content/actions/workflows/test-dlang-strange-in-dmd2114.yml/badge.svg)](https://github.com/lempiji/zenn-content/actions/workflows/test-dlang-strange-in-dmd2114.yml)

奇妙な世界へようこそ。

[前回](https://zenn.dev/lempiji/articles/dlang-strange-in-dmd2112)は少し変わったD言語のコードをご紹介しましたが、あれからまた随分と新しい機能が増えてきました。

D言語には `-preview` というコンパイラオプションがあります。将来の言語仕様を一足先に試せるものです。
今回はDMD 2.114.0の新機能にも触れながら、色々なpreviewを有効にして、少し未来のD言語をのぞいてみましょう。

例によって題材はユーザー管理。前回のAliceさんたちに、今回はDianaさんも加わります。
登録、最年少のユーザーの確認、誕生日、削除、そして一覧表示。最後にD言語を使う人とそれ以外の人の人数や平均年齢を比べます。

さて、見慣れない書き方はいくつ見つかるでしょうか？ これをコンパイルしたらどうなるか、想像しながら読んでみてください。
では、未来への扉を開けてみましょう。

## コード

```d:users.d
import std.algorithm : filter, minElement;
import std.array : array;
import std.stdio : writefln, writeln;
import std.typecons : tuple;

struct User
{
    string name;
    int age;
    string language;

    alias fields = User.tupleof;
    alias this = fields;
}

@__ctfe string heading(string title)
{
    return "=== " ~ title ~ " ===";
}

auto statistics(User[] users)
{
    size_t dCount, otherCount;
    long dAgeSum, otherAgeSum;

    foreach (user; users)
    {
        if (user.language == "D")
        {
            ++dCount;
            dAgeSum += user.age;
        }
        else
        {
            ++otherCount;
            otherAgeSum += user.age;
        }
    }

    double dAverage, otherAverage = cast(double)otherAgeSum / otherCount;
    return tuple(tuple(dCount, dAverage),
                 tuple(otherCount, otherAverage),
                 dAverage - otherAverage);
}

void main()
{
    User[$] initial = [
        User("Alice", 30, "D"),
        User("Bob", 25, "C"),
        User("Charlie", 17, "Python"),
    ];
    auto users = initial[].dup;

    with (auto newcomer = User("Diana", 22, "D"))
    {
        writefln("New user: %s (%s, %s)", name, age, language);
        users ~= newcomer;
    }

    auto (youngestName, youngestAge, youngestLanguage) = users.minElement!(u => u.age);
    writefln("Youngest user: %s (%s, %s)",
             youngestName, youngestAge, youngestLanguage);

    foreach ((name, ref age, language); users)
        if (name == "Alice")
            ++age;

    users = users.filter!(((name, _age, _language)) => name != "Bob").array;

    enum title = heading("Users");
    writeln(title);
    foreach (i, (name, age, language); users)
        writefln("%s: %s (%s, %s)", i + 1, name, age, language);

    auto ((dCount, dAverage), (otherCount, otherAverage), gap) = statistics(users);
    writefln("D: %s (average %.2f), Others: %s (average %.2f)",
             dCount, dAverage, otherCount, otherAverage);
    writefln("Age gap: %.2f", gap);
}
```

## 解説

さて、今回はやけに括弧が多いですね。

どこから見ていきましょうか。

---

### 第一夜「長さの分からない静的配列」

```d
User[$] initial = [
    User("Alice", 30, "D"),
    User("Bob", 25, "C"),
    User("Charlie", 17, "Python"),
];
```

`User[]` は動的配列、`User[3]` は要素数3の静的配列。では `User[$]` は？

2.113.0から、静的配列の長さを初期化子から推論できるようになりました。今回は3人いるので `User[3]` です。人数が変わっても数字を書き換えなくて済むわけですね。

この後 `initial[].dup` で動的配列にコピーしています。

---

### 第二夜「withの中で生まれる変数」

```d
with (auto newcomer = User("Diana", 22, "D"))
{
    writefln("New user: %s (%s, %s)", name, age, language);
    users ~= newcomer;
}
```

`with` は対象のメンバーを名前だけで参照できるおなじみの構文です。2.113.0からは変数宣言も書けるようになりました。

今回は `newcomer` としてDianaさんを迎えます。ブロックの中では `newcomer.name` と書かずに `name` だけで参照でき、そのまま一覧にも登録できます。

---

### 第三夜「ばらばらになるUser」

```d
auto (youngestName, youngestAge, youngestLanguage) = users.minElement!(u => u.age);
writefln("Youngest user: %s (%s, %s)",
         youngestName, youngestAge, youngestLanguage);
```

4人になったところで、最年少のユーザーを探してみましょう。`minElement` が返すのは年齢が最小のUserです。

その戻り値を受け取る宣言、ちょっと変わっていますね。2.114.0でプレビュー機能として追加されたタプル分解です。複数の値を一度に取り出し、別々の変数として宣言できます。

しかし、今回分解しているのはタプルではなく普通の構造体です。
種は `User` の定義にあります。

```d
struct User
{
    string name;
    int age;
    string language;

    alias fields = User.tupleof;
    alias this = fields;
}
```

`tupleof` は構造体のフィールドを宣言順に並べたシーケンスです。これに `fields` という名前を付けて `alias this` の委譲先にしています。昔ながらの `alias fields this;` でも同じ指定ができます。

これでUserが名前、年齢、使用言語の3つに分かれました。別途タプルを作らなくても、既存の構造体をそのまま分解できるのが面白いところです。

ちなみに、分解の対象や順番を選びたい場合は `std.meta` の `AliasSeq` を使って `alias fields = AliasSeq!(name, age, language);` と書くこともできます。

---

### 第四夜「一歳の違い」

```d
foreach ((name, ref age, language); users)
    if (name == "Alice")
        ++age;

foreach (i, (name, age, language); users)
    writefln("%s: %s (%s, %s)", i + 1, name, age, language);
```

Aliceさんの誕生日です。`foreach` でもタプル分解が使えるようになりましたが、注目したいのは年齢だけに付けた `ref` です。`++age` で元のUserの年齢が一歳増えます。

後半のように、従来どおりインデックス `i` を受け取りつつ、配列の要素だけを分解することもできます。

---

### 第五夜「引数もばらばら」

```d
users = users.filter!(((name, _age, _language)) => name != "Bob").array;
```

`filter` が渡す引数はUser一つ。それなのに、ラムダ式には3つの名前が並んでいます。

型推論を使うラムダ式でも引数を分解できます。分解の括弧、ラムダ式の引数リストの括弧、そして `filter!(...)` の括弧。見事な三重括弧です。

もちろん `u => u.name != "Bob"` でも十分なのですが、せっかくなので分解してみました。使わない変数には `_` を付けています。

---

### 第六夜「括弧の中にも括弧」

```d
auto ((dCount, dAverage), (otherCount, otherAverage), gap) = statistics(users);
```

今度は分解の括弧の中に、さらに括弧があります。`statistics` の戻り値を見てみましょう。

```d
return tuple(tuple(dCount, dAverage),
                 tuple(otherCount, otherAverage),
                 dAverage - otherAverage);
```

D言語を使う人とそれ以外の人、それぞれの人数と平均年齢が組になっています。最後の一つは平均年齢の差です。その形を宣言にも書いて、一度に5つの変数へ取り出しているわけです。

Pythonではおなじみの書き方ですね。D言語でもここまでできるようになりました。[^nested]

以上のタプル分解は `-preview=tuples` を指定すると利用できます。詳細は[2.114.0のリリースまとめ](https://qiita.com/lempiji/items/100a2480251b2d836add)でも紹介しています。

---

### 第七夜「本番には出ない役者」

```d
@__ctfe string heading(string title)
{
    return "=== " ~ title ~ " ===";
}

enum title = heading("Users");
```

D言語には[CTFE（Compile Time Function Execution）](https://dlang.org/spec/function.html#ctfe)という、関数をコンパイル時にも評価できる機能があります。

2.114.0で追加された `@__ctfe` は、それとは少し違ってコンパイル時にしか呼び出せない関数を定義するための属性です。今回は `enum` で見出しを作っていますが、`heading` を実行時に呼び出そうとするとエラーになります。本番には出ない役者です。

ちなみに第一夜、第二夜とこの属性は、previewを指定しなくても使えます。

---

## 最終夜「未来への扉」

さて、ここまで紹介した構文に加え、今回は色々とpreviewを有効にしてみましょう。
冒頭のコードを `users.d` として保存し、DMD 2.114.0で次のオプションを指定してコンパイルします。

```powershell
dmd users.d -preview=tuples -preview=dip1000 -preview=dip1008 -preview=fieldwise -preview=fixAliasThis -preview=dtorfields -preview=rvaluerefparam -preview=safer -preview=nosharedaccess -preview=in -preview=inclusiveincontracts -preview=fixImmutableConv -preview=systemVariables -preview=fastdfa
```

全部で14個です。さて、何が起きるのでしょうか。

```text
users.d(43): Error: Expression reads a default initialized variable that is a floating point type
                 dAverage - otherAverage);
users.d(43):        It will have the value of Not Any Number(nan), it will be propagated with mathematical operations
users.d(40):        For variable `dAverage`
    double dAverage, otherAverage = cast(double)otherAgeSum / otherCount;
users.d(40):        Initialize to double.nan or 0 explicitly to disable this error
```

（パスとキャレット、重複するソース行を省略）

……おや？

そうなのです。このコマンドではコンパイルできません。

`statistics` の中に、次のような宣言がありました。

```d
double dAverage, otherAverage = cast(double)otherAgeSum / otherCount;
```

実は `dAverage` の初期化子が抜けています。D言語の浮動小数点型のデフォルト初期値は0ではなくNaNです。
`-preview=tuples` だけでコンパイルして実行すると、D利用者の平均年齢と年齢差は `nan` になります。

ここで登場するのが2.113.0で追加された `-preview=fastdfa` です。データフロー解析によって、年齢差を計算するときに既定初期化された `dAverage` を読むところをコンパイラが見つけました。

あれほど奇妙な書き方が並んでいたのに、引っかかったのはこの何気ない変数宣言と引き算だったのです。

```d
double dAverage = cast(double)dAgeSum / dCount, otherAverage = cast(double)otherAgeSum / otherCount;
```

こう書き換えて同じオプションでコンパイルし、WindowsのPowerShellなら `.\users.exe` で実行します。次のように出力されました。

```text
New user: Diana (22, D)
Youngest user: Charlie (17, Python)
=== Users ===
1: Alice (31, D)
2: Charlie (17, Python)
3: Diana (22, D)
D: 2 (average 26.50), Others: 1 (average 17.00)
Age gap: 9.50
```

（集計は両方のグループに人がいる前提です。）

今回有効にしたpreviewには、新しい書き方を可能にするものだけでなく、`dip1000` の参照寿命の検査や `safer` の安全性チェック、`systemVariables` のアクセス制約など、今まで通ったコードをより厳しく検査するものもいくつも含まれています。
未来のD言語では、書けるコードが増えるだけでなく、書けなくなるコードもあるわけですね。

ちなみに `-preview=all` という指定もあります。冒頭の修正前の `users.d` に戻して試してみましょう。

```powershell
dmd users.d -preview=all
```

こちらでは先ほどの診断に加え、標準ライブラリの浮動小数点数の書式化処理でもエラーになりました。`std/format/internal/floats.d` の196行目に出た別の診断の冒頭を抜粋します。

```text
more than one mutable reference to `hex_mant`
```

previewで有効になるチェックに標準ライブラリがまだ対応していないこともあります。DMD 2.114.0ではこの例で `dip1021` が該当するので、今回は外しています。

検証環境：Windows x64、DMD 2.114.0と同梱Phobos。

## 最後に

というわけで、今年は未来のD言語を少しだけ体験してみました。

新しい書き方も、書けなくなるコードも。どちらもこれからのD言語です。

皆さんもたまには `dmd -preview=?` の表示を手がかりに、気になる機能を試してみてはいかがでしょうか。

それでは、次の扉が開く日まで！

### 関連記事

- [DMD 2.113.0 ChangeLog](https://dlang.org/changelog/2.113.0.html)
- [DMD 2.114.0 ChangeLog](https://dlang.org/changelog/2.114.0.html)
- [DIP 1053 - A Tale of Tuples](https://blog.dlang.org/2026/04/12/dip-1053-a-tale-of-tuples/)
- [世にも奇妙なD言語（前作）](https://zenn.dev/lempiji/articles/dlang-strange-in-dmd2112)

[^nested]: C++23の[構造化束縛](https://en.cppreference.com/w/cpp/language/structured_binding)でこのような入れ子のタプルを分解する場合は、外側と内側を二段階に分ける必要があります。
