# Prebloom

**AI の研究をコーディングエージェントに任せるときの、3 つの点検。**

Claude Code や Codex、Antigravity などのエージェントに実験を組ませて回させると、エラーは 1 つも出ないのに、お金と時間だけが消えていくことがあります。
比べる相手が一番弱いやり方だった。採点が壊れたものを通していた。GPU の仕事が 7 時間遅いまま誰も気づかなかった。
Prebloom は、作者がエージェントと 1 か月あまり研究を進めるなかで、実際に起きた失敗から作ったスキル集です。実が結ぶ（お金をかける）前に、花の段階で点検します。

## 3 つのスキル

| スキル | 確かめること | 主な中身 |
|---|---|---|
| `design-check` | そもそも実験する価値があるか | 一番強い比べる相手、大きさと条件をそろえる、伸びしろ、基準を先に決める |
| `signal-check` | 正しいものを学習・評価しているか | 採点を両方向に試す、打ち切りの割合、選好ペアの逆転、学習と推論の形のずれ |
| `gpu-run` | 計算資源を適切に運用しているか | 毎分確認しない待ち方、確認する時刻、Kaggle の実行と待ちのスクリプト、Colab と Mac の注意 |

順番に使うことを想定しています。計画を立てたら `design-check`、データと採点ができたら `signal-check`、回すときに `gpu-run`。

それぞれのフォルダの `SKILL.md` がエージェント向けの決まり（英語）で、`README.md` がそのもとになった失敗の実例（日本語）です。
`SKILL.md` は使うたびにエージェントに読み込まれるので、決まりだけに絞っています。

## 入れ方

Claude Code、Codex、Antigravity で使えます。中身（`skills/` の 3 つのスキル）はどれも同じです。

### Claude Code

```bash
claude plugin marketplace add Methurcoder/ml-prebloom
```

```bash
claude plugin install ml-prebloom@prebloom
```

スキルは `/ml-prebloom:design-check` のように、プラグインの名前つきで呼べます。

### Codex

```bash
codex plugin marketplace add Methurcoder/ml-prebloom
```

```bash
codex plugin add ml-prebloom@prebloom
```

スキルは `$ml-prebloom:design-check` のように呼べます。作業の内容に合えば、呼ばなくても使われます。

### Antigravity

リポジトリを手元に置いてから、プラグインとして入れます。

```bash
git clone https://github.com/Methurcoder/ml-prebloom.git
```

```bash
agy plugin install ml-prebloom
```

作業の内容に合えば自動で使われます。名前で呼ぶこともできます。

### そのほかのエージェント

`SKILL.md` の形式に対応したエージェントなら、`skills/` の中の 3 つのフォルダを、プロジェクトの `.agents/skills/` に置けば読まれます（Codex と Antigravity もここを読みます）。

`gpu-run` の Kaggle のスクリプトを使うには、Kaggle CLI とその認証（`~/.kaggle/`）が要ります。

## 更新のしかた

いまの版は、各ツールのプラグインの一覧で確かめられます（`claude plugin list`、`codex plugin list`、`agy plugin list`）。

### Claude Code

```bash
claude plugin marketplace update prebloom
```

```bash
claude plugin update ml-prebloom@prebloom
```

新しい版は、Claude Code を起動し直すと使われます。

### Codex

```bash
codex plugin marketplace upgrade prebloom
```

入れてあるプラグインも、これで新しい版になります。

### Antigravity

入れたときに使ったリポジトリを最新にしてから、もう一度入れます（前の版は置き換えられます）。

```bash
git -C ml-prebloom pull
```

```bash
agy plugin install ml-prebloom
```

### そのほかのエージェント

`.agents/skills/` に置いた 3 つのフォルダを、新しいものに置き換えます。

## 中身の確かさ

- 実際のパイプラインに使った結果（何件見つかり、何件が実バグだったか）は [results.md](results.md) にあります。
- 失敗の実例は、作者の実験のログと記録から書いています。数字はそのときのものです。
- `gpu-run` のスクリプトは、Kaggle CLI 2.2.5 で試しています。試していないことは、`gpu-run` の README の「まだ確かめていないこと」に分けて書いています。
- Colab の部分は、作者の経験からの心得で、付属のスクリプトはありません。
- 入れ方は、Claude Code 2.1.284、Codex CLI 0.170.0、Antigravity CLI 1.5.12 で、上の手順どおり GitHub から入れて 3 つのスキルが読み込まれることを確かめています。Codex と Antigravity の更新は、0.1.1 を入れてから 0.1.2 に上げて確かめました。

## 作者

個人で、ローカル AI を使ったアプリを OSS（MIT ライセンス）で作っています。よければこちらも見てください。

- [Castor](https://github.com/Methurcoder/Castor)：自分のイラストから、デスクトップに住む小さな相棒を作るアプリ。呼吸やまばたき、視線が動き、ローカル AI で会話もします。Mac / Windows。
- [Namelia](https://github.com/Methurcoder/Namelia)：ローカル AI で画像や動画に名前を付け、ことばで探せる常駐アプリ。Mac / Windows。

`gpu-run` の失敗例に出てくる「永遠に空かない」常駐サーバーは、実は Namelia のものです。
