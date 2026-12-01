# 第7回 解答

## 演習

<!-- アカウント ID・メールアドレス・トークン・パスワード・画面の URL は書かないでください。`aws sts get-caller-identity` の `Arn` にはメールアドレスが含まれるので貼りません。plan は、problem.md の STEP 3 の手順 5 のコマンド（`terraform show -no-color day7.tfplan | sed ...`）の結果から貼ります。終わらなかった STEP は、空欄のままでかまいません。 -->

- STEP 3 の plan の最後の行：`Plan: 36 to add, 0 to change, 0 to destroy.`。CloudShellのStudentロールで、対象アカウントとus-east-1を確認。暗号化・バージョニング・公開ブロックを有効にしたS3にstateを置く。再計画では、Terraform管理対象のリソース名・操作・予定値の一致を確認し、承認後に保存済み計画を適用した。
- 変更計画で確認した Lambda：`simplechat-chat`、Python 3.14、128 MB、30秒、`us.amazon.nova-lite-v1:0`。
- STEP 3 の plan のうち、`aws_lambda_function.chat` のブロック（`# aws_lambda_function.chat will be created` の行から、対応する `}` まで）：

```text
    # aws_lambda_function.chat will be created
    # 設定の抜粋（アカウントIDは伏せ字）
    + resource "aws_lambda_function" "chat" {
        + filename      = "./.build/chat_lambda.zip"
        + function_name = "simplechat-chat"
        + handler       = "index.lambda_handler"
        + memory_size   = 128
        + runtime       = "python3.14"
        + timeout       = 30
        + environment {
            + variables = {
                + "MODEL_ID"                = "us.amazon.nova-lite-v1:0"
                + "SHARED_BEDROCK_ROLE_ARN" = "arn:aws:iam::<ACCOUNT_ID>:role/simplechat-shared-bedrock"
              }
          }
      }
```

- STEP 4 の apply の最後の行：`Apply complete! Resources: 36 added, 0 changed, 0 destroyed.`
- STEP 4 の `cloudfront_distribution_id`：`E2RAO22CNSB9RR`
- STEP 5 のログイン前の API の結果：CloudFrontの画面はHTTP 200。認証ヘッダーなしのAPIはHTTP 401。
- STEP 5 の Lambda のログ：Lambdaへ合成質問を直接送った時の抜粋。別にブラウザのログイン後も質問を送信し、会話画面にNova Liteの回答が返ることを確認した。

```text
Using model: us.amazon.nova-lite-v1:0
stopReason: end_turn
usage: inputTokens=12, outputTokens=21, totalTokens=33
REPORT Duration: 2658.66 ms, Billed Duration: 3071 ms, Memory Size: 128 MB, Max Memory Used: 90 MB, Init Duration: 411.57 ms
```

- 気づき・疑問：画面がHTTP 200でも、質問を送れるとは限らない。ログイン前にAPIが401を返すところと、ログイン後にモデルの応答が画面まで戻るところを分けて確認した。

## 宿題

<!-- 基礎・実装・発展1・発展2の順に進め、できたところまで書いて提出します。 -->

- どこまで進んだか：発展1まで。初回デプロイ後、同じ質問で出力上限の変更前後を比較し、その後Geminiに切り替えて認証済みの画面から回答を確認した。
- やったこと：第7回の配布版を取得し、Reactの画面をビルドし、Terraform 1.17.2で構成を検証した。Gemini用の接続処理を追加し、接続先を設定していないときは従来のBedrock経路を使うようにした。
- 基礎の記録：CloudFrontからS3の画面を配信し、CognitoのトークンをAPI Gatewayが検証してから、LambdaがBedrockを呼び出す。S3の直接公開と利用者自身のサインアップは無効。CloudWatch LogsでLambdaの結果を確認した。
- 月額試算：月2万回、入力12・出力21トークン/回と仮定すると、Nova Liteの推論料金は `20,000 × (12 × $0.06 + 21 × $0.24) / 1,000,000 = $0.1152/月`。米国東部のテキスト料金を用いた無料枠適用前の概算。1回の短い試行なので、会話履歴が伸びると入力が増える。配信・API・Lambda・ログ・S3は別途。[AWSの料金資料](https://aws.amazon.com/blogs/migration-and-modernization/migrate-your-ai-workloads-to-amazon-bedrock-with-aws-transform/)
- AI ツールを使った箇所と、自分で確かめた範囲：受講者はStudentロールでのログイン、初回デプロイと専用キーの保存の承認、Cognitoの初回ログインを担当。Codexは実装、テスト、Terraformの適用、ログイン後の再送信とCloudWatchの確認を担当した。
- 気づき・疑問：出力が上限内で止まっても、指定した形式に沿うとは限らなかった。終了理由に加えて、回答に必要な項目があるかと文数を確かめた。

### 実装 の記録

<!-- 実装まで進んだら書きます。 -->

- 変更したところと理由：`simplechat/lambda/index.py`の`maxTokens`を512から48へ変更。出力上限だけを絞ったときに回答の長さと完結性がどう変わるか確かめた。
- plan の差分：`Plan: 0 to add, 1 to change, 0 to destroy.`。`aws_lambda_function.chat`のコードハッシュのみ。適用は`0 added, 1 changed, 0 destroyed`。
- 変更の前後の結果：認証と認可について、定義・チャットでの例・実装の注意点を2文ずつ求めた。毎回履歴なし。変更前は入力46、出力66、`end_turn`。指定の6文には届かなかったが、3項目には触れていた。変更後は入力46、出力48、`max_tokens`。画面上は応答が返ったが、定義の途中で切れ、具体例と注意点は出なかった。HTTPの成功と回答の完結は別に確認する必要がある。
- 戻し方：`git restore -- simplechat/lambda/index.py`で512に戻し、Lambdaのみ1件更新の保存済み計画を適用し、0件追加・1件更新・0件削除。同じ質問を送り、定義から具体例と注意点まで続けて返ることを確認した。

### 発展1 の記録

<!-- 発展1 まで進んだら書きます。API キーは書きません。 -->

- 接続先と、使ったモデル：Gemini Developer APIの`generateContent`、`gemini-3.5-flash-lite`。最初に短い質問でキーとモデルを確認し、その後Lambdaから呼び出した。
- API の仕様（認証・リクエストとレスポンスの形）：`x-goog-api-key`ヘッダーで認証。会話を`contents[].parts[].text`に変換し、`assistant`の役割は`model`に置き換える。回答は`candidates[0].content.parts`から取り出す。`finishReason`と`usageMetadata`をCloudWatchで確認した。
- API キーの渡し方：第1回の課題専用キーを受講者の承認後にSecrets Managerへ保存。Lambdaの環境変数に渡したのはシークレットのARN。実行ロールにはそのARNに対する`secretsmanager:GetSecretValue`だけを追加。Terraformの計画で対象と操作を照合した。
- 観測した失敗と、その原因・修正の根拠：CloudShellで全ファイルを対象にした整形チェックは、既存の`terraform.tfvars`の書式で止まった。変更ファイルに絞って再検査し、`terraform validate`を通した。Geminiへの実リクエストは成功。403、429、タイムアウト、本文なしの扱いはモック7件で確認した。
- 動作の結果：`Plan: 1 to add, 1 to change, 0 to destroy.`。追加は上記のポリシー、更新はチャット用Lambda。履歴を消し、実装課題と同じ質問を認証済みの画面から送った。

| 接続先・条件 | 入力 | 出力 | 終了理由 | 画面で確認したこと |
| --- | ---: | ---: | --- | --- |
| Nova Lite、上限512 | 46 | 66 | `end_turn` | 定義・具体例・注意点あり |
| Nova Lite、上限48 | 46 | 48 | `max_tokens` | 定義の途中で終了 |
| Gemini 3.5 Flash-Lite | 36 | 119 | `STOP` | 3項目を各1文、合計3文で回答 |

- Geminiのログは計155トークン。モデルごとに数え方が異なるため、トークン数だけで文章の長さや良し悪しは判定しなかった。指定は6文で、Geminiの回答は3文だった。
- 元に戻した結果：`Plan: 0 to add, 1 to change, 1 to destroy.`。Lambdaの接続先を戻し、追加した読み取りポリシーだけを削除。画面から同じ質問に回答が返り、CloudWatchで`Using model: us.amazon.nova-lite-v1:0`を確認した。

### 発展2 の記録

<!-- 発展2 まで進んだら書きます。plan やログは、必要な部分を貼り付けてかまいません（アカウント ID・メールアドレスは伏せます。plan は STEP 3 の手順 5 のコマンドの結果から貼ります）。 -->

- 2-1 判断の基準（案）：Greenを10%に設定して30回呼び、5件以上観測できるまで最大60回。無応答・HTTPエラー・途中で切れた回答がなく、コールドスタートを除く応答時間の中央値がBlueの2倍以下なら切替候補。条件を満たさなければBlueへ戻す。
- 2-1 Green の変更案：Bedrockは講座指定のNova Liteを使い続け、Greenだけ最大出力トークン数を下げる。APIの成功と回答の完結を別々に見る。
- 2-1 各段階の plan の最後の行（エイリアス化・カナリア・切り替え・切り戻し）：
- 2-1 カナリアの結果（バージョンごとの回数、ログで見た違い）：
- 2-1 切り替えたか、切り戻したか、その理由：
- 2-1 切り戻しにかかった時間：
- 2-1 Terraform を通さずに切り戻したときの plan と、どちらにそろえたか：
- 2-2 使った AI と、指示（貼り付け）：
- 2-2 ① デプロイの報告と、自分の判断：
- 2-2 ② カナリアの状況の報告と、自分の判断：
- 2-2 ③ 切り替えの報告と、自分の判断：
- 2-2 AI の誤り・ルールに反した動き、自分で行った 2-1 との違い：

## 片付け

<!-- 宿題まで書き終え、もう AWS を使わないと決めたときに片付けて、この欄を書いて push します。
     期限を過ぎても発展を続ける場合は「後で行う」を選んで予定の時期を書き、片付けたらこの欄を書き直して push します。 -->

- 片付けの状況：後で行う。発展2の追加検証に備え、AWS環境とGeminiのシークレットを残した。利用を終えた時点で削除する。
- `terraform destroy` の最後の行：
- state 用のバケットの削除（`delete-state-bucket.sh` の最後の行。バケット名に含まれるアカウント ID は伏せます）：
