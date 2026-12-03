# RUNBOOK：1回の議論の手順

スケジュールタスクはこのファイルの手順どおりに動く。毎回まっさらなセッションで始まるので、必要なことはすべてここに書く。

## 0. 準備
1. `config.yaml`、`rules.md`、`state/levels.json` を読む
2. 今日の追加議論の回数（`state/levels.json` の `extra_runs_today`）を確認する。日付が変わっていたら 0 に戻す
3. 起動理由を決める
   - 定期実行 → `scheduled`
   - 再議論ラインに触れた → `retrigger`（その日の上限を超えていたら、議論せずに「上限のため見送り」とSlackに1行だけ送って終了）

## 1. データ（W00）
`agents/00_data.md` と `agents/_output_format.md` を渡して、ワーカーを1体動かす。
完了を待ってから次へ（全員がこのスナップショットを使うため）。

## 2. 分析ワーカー
`config.yaml` の `mode` に従う。各ワーカーには、担当の指示書・共通フォーマット・W00の結果・config.yaml を渡す。
モデルは `models.worker`。

### mode: lite（4体。Proプラン向け）
同時に動かす：
- ワーカーA：W01 環境認識 ＋ W02 水平線（2つの指示書を渡し、出力も2ブロック）
- ワーカーB：W03 ロング検証（W02は待たず、自分で水平線を確認してよい）
- ワーカーC：W04 ショート検証（同上）
- ワーカーD：W06 類似相場 ＋ W07 見落としリスク（出力は2ブロック）

### mode: full（7体）
W01, W02, W03, W04, W06, W07 を1体ずつ同時に動かす。

## 3. RRとロット（W05）
ワーカーは使わない。まとめ役が `agents/05_risk_reward.md` に従って `scripts/position_size.py` を実行する。
W03・W04 の案すべてについて、平常スプレッドと3倍スプレッドの2通りで計算する。

## 4. 判定
`rules.md` のステップ1〜4を実行する。

## 5. 保存と通知
1. `logs/YYYY-MM-DD_HHMM_<scheduled|retrigger>.md` に、全ワーカーの出力・W05の計算結果・判定の過程・最終出力を保存する
2. `state/levels.json` を更新する（再議論ライン、最終実行時刻、判定、追加議論の回数）
3. コミットして push する（メッセージ例：`council: 2026-12-04 08:47 WAIT`）
4. `templates/slack_message.md` の形で、config の `slack_channel_id` に Slack コネクタで送る（ログのURLは `https://github.com/seraphic0813/gold-council/blob/main/logs/<ファイル名>`）

## 失敗したとき
- ワーカーが失敗したら1回だけやり直す。2回目も失敗したら、その担当は「取得失敗」として扱い、判定は WAIT にする
- Slack に送れなかったら、ログだけ残して終了する（ログに失敗を書く）
