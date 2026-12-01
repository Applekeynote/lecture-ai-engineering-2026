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

- 気づき・疑問：

## 宿題

<!-- 基礎・実装・発展1・発展2の順に進め、できたところまで書いて提出します。 -->

- どこまで進んだか：初回デプロイを適用。CloudFront、未ログインのAPI、LambdaからBedrockへの接続を確認した。受講者がCognitoで初回ログインし、ログイン後のブラウザからの往復を確認。実装では1か所を変更して同じ入力で比較した。発展1・2はローカル検証まで。
- やったこと：第7回の配布版を取得し、Reactの画面をビルドし、Terraform 1.17.2で構成を検証した。Gemini用の接続処理を追加し、接続先を設定していないときは従来のBedrock経路を使うようにした。
- 基礎の記録：CloudFrontからS3の画面を配信し、CognitoのトークンをAPI Gatewayが検証してから、LambdaがBedrockを呼び出す。S3の直接公開と利用者自身のサインアップは無効。CloudWatch LogsでLambdaの結果を確認した。
- 月額試算：月2万回、入力12・出力21トークン/回と仮定すると、Nova Liteの推論料金は `20,000 × (12 × $0.06 + 21 × $0.24) / 1,000,000 = $0.1152/月`。米国東部のテキスト料金を用いた無料枠適用前の概算。1回の短い試行なので、会話履歴が伸びると入力が増える。配信・API・Lambda・ログ・S3は別途。[AWSの料金資料](https://aws.amazon.com/blogs/migration-and-modernization/migrate-your-ai-workloads-to-amazon-bedrock-with-aws-transform/)
- AI ツールを使った箇所と、自分で確かめた範囲：Codexでコード変更、ローカルビルドとモック検証を実施。受講者の承認後、CodexでAWS環境への適用と未認証API・推論の確認を実施。
- 気づき・疑問：

### 実装 の記録

<!-- 実装まで進んだら書きます。 -->

- 変更したところと理由：`simplechat/lambda/index.py`の`maxTokens`を512から48へ変更。出力上限だけを絞ったときに回答の長さと完結性がどう変わるか確かめた。
- plan の差分：`Plan: 0 to add, 1 to change, 0 to destroy.`。`aws_lambda_function.chat`のコードハッシュのみ。適用は`0 added, 1 changed, 0 destroyed`。
- 変更の前後の結果：認証と認可について、定義・チャットでの例・実装の注意点を2文ずつ求めた。毎回履歴なし。変更前は入力46、出力66、`end_turn`。指定の6文には届かなかったが、3項目には触れていた。変更後は入力46、出力48、`max_tokens`。画面上は応答が返ったが、定義の途中で切れ、具体例と注意点は出なかった。HTTPの成功と回答の完結は別に確認する必要がある。
- 戻し方：`git restore -- simplechat/lambda/index.py`で512に戻し、Lambdaのみ1件更新の保存済み計画を適用し、0件追加・1件更新・0件削除。同じ質問を送り、定義から具体例と注意点まで続けて返ることを確認した。

### 発展1 の記録

<!-- 発展1 まで進んだら書きます。API キーは書きません。 -->

- 接続先と、使ったモデル：接続先としてGeminiのgenerateContentを実装。AWS実機では未実施。
- API の仕様（認証・リクエストとレスポンスの形）：x-goog-api-keyで認証。会話をcontentsとpartsに変換し、ブラウザ側のassistantはGeminiに送るときだけmodelに変える。応答の本文はcandidatesのテキストから取り出す。
- API キーの渡し方：Secrets Managerに作成したシークレットを名前で参照する設計。Lambdaの環境変数はARNのみで、実行ロールはそのシークレットだけを読み出せる。
- 観測した失敗と、その原因・修正の根拠：モックで403、429、タイムアウト、本文なしを再現し、別のエラーとして扱えることを確認。AWSまたはGeminiの実測エラーは未確認。
- 動作の結果（Lambda のログなど）：
- 元に戻した結果（発展2 に進む場合。plan の最後の行と、ログの `Using model:`）：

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

- 片付けの状況：後で行う。AWS環境は次の実測に使うため稼働中。利用を終える日程は未確定。
- `terraform destroy` の最後の行：
- state 用のバケットの削除（`delete-state-bucket.sh` の最後の行。バケット名に含まれるアカウント ID は伏せます）：
