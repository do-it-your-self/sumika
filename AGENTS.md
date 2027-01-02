# sumika で作業するときの手順

Windows と PowerShell を使う。
コマンドは、ことわりが無ければリポジトリの直下で動かす。

## 要るもの

- Git
- Node.js 24 以上（古いと、画面のパッケージを入れるところで止まる）
- uv（API が使う Python 3.12 は uv が用意する）
- Docker Desktop（開発用の DB を動かす。セットアップの前に起動しておく）

## セットアップ

```powershell
.\setup.bat
```

何度動かしてもよい。次の順に行う。

1. 画面と API のパッケージを入れる
2. 開発用の DB を Docker で起動する（`compose.yaml`。PostgreSQL 18、`127.0.0.1:5435`）
3. `backend\.env` が無ければ作る。main 以外のブランチでは、main の DB をコピーした専用の DB も作る
4. DB のテーブルをそろえる

## 起動

```powershell
.\startup.bat
```

画面は http://localhost:5173、API は 8000 番で動く。
先にセットアップも行うので、ふだんはこれだけでよい。

この PC の localhost で開くと、ログインは要らない（次の「ログインを飛ばすかの切り替え」）。

別のブランチは、ポートを変えて起動する。
フォルダーが無ければ `.worktrees` に作る。

```powershell
.\startup.bat -Branch <ブランチ名> -FrontendPort 5174 -BackendPort 8001
```

## ログインを飛ばすかの切り替え

`startup.bat` で起動すると、Cognito のログインを飛ばす。
ログインを必須にするときは、次のように起動する。

```powershell
.\startup.bat -RequireLogin
```

切り替えるのは次の 2 つの環境変数で、`scripts\startup.ps1` が起動のたびに両方へ同じ値を入れる。

| 変数 | 読むコード | 効くところ |
| --- | --- | --- |
| `DEVELOPMENT_LOGIN` | `backend/app/settings.py` の `development_login` | API |
| `VITE_DEVELOPMENT_LOGIN` | `frontend/src/authentication/development-login.ts` の `skipsLogin()` | 画面 |

- 2 つはそろえる。画面だけ `true` だと API に断られ、API だけ `true` だと画面がログインを求める
- `startup.bat` で起動するときは、`.env` に書いても、スクリプトが入れる値が優先される
- `ANTHROPIC_API_KEY` と `OPENAI_API_KEY` は逆で、`backend\.env` にあれば、Windows の環境変数に同じ名前の値があっても、`.env` の値を使う

飛ばすのは、次の条件がそろったときだけ。

- 画面：開発サーバーで動いていて、変数が `true` で、開いたアドレスが `localhost` か `127.0.0.1`
- API：変数が `true` で、リクエスト元が `127.0.0.1`

同じ LAN のスマートフォンから開いたときと、ビルドした画面では、ログインが要る。
開いた機器のアドレスは、画面の開発サーバーが API に伝える（`frontend/vite.config.ts` の `xfwd`）。

飛ばすときは、次のように動く。

- 画面は、アクセストークンの代わりに `development-company` を送る（`send-access-token.ts`）
- API は、Cognito の確認より先にこの値を受け付ける（`access_token.py` の `verify_access_token` から、`development_login.py` の `find_development_claims` を呼ぶ）
- 会社の役は、最初に登録した会社になる。会社が無ければ「開発用の会社」を作る
- いつも会社の役になる。一般ユーザーとして見るときは、`.\startup.bat -RequireLogin` で起動して、一般ユーザーのアカウントでログインする
- ログアウトはできない。マイページに、ログアウトのボタンは出ない（`MyPageButton.tsx`）
- 内見の品質（マイページの「設定」）は、アカウントの代わりに、開いたブラウザーに覚える（`saved-quality.ts`）。視点の感度は、ログインしていても、ブラウザーに覚える（`look-sensitivity/sensitivity.ts`）
- 会社の名前は、仮のものなので、画面に出さない（`MyPageButton.tsx`、`CompanyPage.tsx`）

## 内見用の URL のアドレス

発行した内見用の URL の先頭は、画面をビルドするときの環境変数 `VITE_PUBLIC_SITE_URL`（例：`https://sumika.example`）で決まる。
入れないと、画面を開いているアドレスになる。開発では入れなくてよい。
公開の環境では、デプロイのときに、`infra\production\terraform.tfvars` の `site_url` と同じ値が入る。

## 画像を作る API のキー

内見のツールバーの「壁紙・家具・カメラ」は、見ている画面の画像と指示の文を OpenAI に送り、変えた画像を作る。
使うには、OpenAI の API キーを、`backend\.env` の `OPENAI_API_KEY` に書く。秘密なので、Git に入れない。無くても、ほかの機能は動く。

- 作るたびに、費用がかかる。回数の上限は無いので、OpenAI の管理画面で、利用額の上限か通知を設定する
- モデルと品質は、`IMAGE_EDIT_MODEL`（標準は `gpt-image-2.6-flare`）と `IMAGE_EDIT_QUALITY`（標準は `low`）で替えられる
- 自動テストは、キーがあっても OpenAI には送らない

## スキャンの読み込み

家のスキャンのデータは Git に入れないので、持っている人から受け取る。

1. 受け取った `data` フォルダーを、main のフォルダーの直下に置く
2. `.\setup.bat` を済ませてから、`backend` フォルダーで読み込む

```powershell
uv run python -m app.scan_loading ..\data\scans\<家>\<撮影日>\<バージョン>\scene\manifest.json
```

- 読み込みは main のフォルダーで行う。別のフォルダーの `data` を読み込むときは、`--data-dir` で場所を渡す
- DB には、`scans/` から始まるパスだけが入る。どこから読むかは、起動のしかたで決まる（次の表）
- `data` の中のファイルは書き換えない。DB に入った値やハッシュと合わなくなる
- 同じスキャンは 2 回読み込めない
- 窓やドアの幅や高さ、床の高さ、物どうしの距離は、3DGS から測ると誤差が大きいので、値のファイルにあっても DB に入れない
- ブランチの DB は、作る時点の main の DB のコピーになる。スキャンは先に main で読み込んでおく

### スキャンをどこから読むか

API が環境変数 `SCAN_DATA_FOLDER` を見て決める（`backend/app/scans/stored_files.py`）。`startup.bat` が、ログインを飛ばすかどうかに合わせて入れる。

| 起動のしかた | `SCAN_DATA_FOLDER` | 読む所 |
| --- | --- | --- |
| `.\startup.bat` | main のフォルダーの `data` | この PC のフォルダー |
| `.\startup.bat -RequireLogin`、本番 | 無し | S3 のバケットの `scans/` |

- S3 から読むとき、画面は、API が見てよい人かを確かめて返した URL で、Splat と粒ごとのラベルを S3 から直接読む。URL は、長くても 30 分で使えなくなる。写真は API が読んで返す
- S3 から直接読めるのは、`http://localhost:5173` か `http://127.0.0.1:5173` で開いた画面だけ（`infra\uploads` の CORS の設定）
- `backend\.env` に `SCAN_DATA_FOLDER` を書くと、`-RequireLogin` でも、そのフォルダーから読む

### スキャンを S3 に置く

読み込んだスキャンを S3 からも読めるようにするには、`backend` フォルダーで次を動かす。`--dry-run` を付けると、置くファイルの数と大きさだけを出す。

```powershell
uv run python scripts/upload_scan.py ..\data\scans\<家>\<撮影日>\<バージョン>\scene\manifest.json
```

- 置くのは、Splat、粒ごとのラベル、写真、成果物の一覧と値のファイルだけ
- 途中で止まったら、もう一度動かす。同じ大きさで置いてあるものは飛ばす

## 資料のファイルの置き場所

物件の資料に添えた PDF と画像、物件の画像、メモの画像、問い合わせに添えた PDF と画像は、開発でも S3 のバケットに置く。
バケットの名前とリージョンは、Git に入る `backend\uploads.env` にある。
中は、`scans/`（スキャン）と `documents/`（ほかのファイル）に分け、`documents/` の下は物件の ID で分ける。DB には、バケットの中のキーをそのまま入れる。

| ファイル | キー |
| --- | --- |
| 資料のファイル | `documents/<物件 ID>/<資料 ID>/<ランダムな名前>` |
| 物件の画像 | `documents/<物件 ID>/images/<ランダムな名前>` |
| メモの画像（サムネイルと、AI で変える前と後の画像） | `documents/<物件 ID>/memos/<ランダムな名前>` |
| 問い合わせと返信に添えたファイル | `documents/<物件 ID>/inquiries/<ランダムな名前>` |

資料と物件の画像を小さくした絵は、元のファイルの隣に、名前の後ろへ `-thumbnail` を付けて置く。

- 読み書きには、このバケット専用のキーが要る。持っている人から受け取り、`backend\.env` の `UPLOADS_ACCESS_KEY_ID` と `UPLOADS_SECRET_ACCESS_KEY` に書く。秘密なので、Git に入れない。無いと、資料にファイルを添える所、物件の画像を追加する所、メモを残す所が失敗し、スキャンを S3 から読めない
- AWS CLI のプロファイルは要らない
- キーでできるのは、資料用のバケット（名前が `sumika-uploads-` で始まるもの）の中の読み書きだけ
- キーを持つのは、API だけ。画面には渡さない（スキャンだけは、短い間使える URL を渡す）。だれが何を読み書きできるかは、API がログインと物件の持ち主、公開かどうかを見て決める
- バケットと、キーの持ち主の利用者（`sumika-uploads`）は、`infra\uploads` の Terraform で作ってある。外からは見えない設定で、消したファイルは 30 日で完全に消える。`scans/` は作り直しに時間がかかるので、消しても残す
- この PC だけ別の置き場所にするときは、`backend\.env` に `UPLOADS_BUCKET` を書く
- 1 つのファイルは 90 MB まで。物件の画像は、1 枚 20 MB、1 物件 20 枚までで、縮めた画像だけを置く。問い合わせと返信に添えるファイルは、1 つ 15 MB、1 回に 5 つまで

## 会社の登録

ログインを飛ばして開発するだけなら、登録は要らない（「開発用の会社」が自動で使われる）。
実際のアカウントで会社としてログインするときだけ登録する。
AWS CLI と、AWS のアクセスキーを入れたプロファイル（`infra\scripts\set_aws_profile.py` で作る）が要る。
ユーザープールの ID は `backend\cognito.env` にある。

1. 画面でアカウントを作る
2. そのアカウントを、Cognito のグループ `company` に入れる

```powershell
aws cognito-idp admin-add-user-to-group --user-pool-id <ユーザープールの ID> --username <メールアドレス> --group-name company --profile sumika-profile
```

3. ユーザー ID（sub）を調べる

```powershell
aws cognito-idp admin-get-user --user-pool-id <ユーザープールの ID> --username <メールアドレス> --profile sumika-profile --query "UserAttributes[?Name=='sub'].Value" --output text
```

4. `backend` フォルダーで、DB に登録する

```powershell
uv run python -m app.companies.register "<会社名>" <ユーザー ID>
```

グループに入れる前からログインしていたときは、ログアウトしてログインし直す。

## 公開

画面は Cloudflare Workers、API と DB は Amazon Lightsail（東京）、ファイルは本番用の S3 のバケットに置く。
Worker は、`/api/` で始まるリクエストを API に中継し、ほかは画面のファイルを返す（`frontend/wrangler.jsonc`、`frontend/worker/relay-api.ts`）。
ログインは、開発と同じ Cognito のユーザープールを使う。

### デプロイ

GitHub の Actions で「デプロイ」を選び、main で「Run workflow」を押す（`.github/workflows/deploy.yml`）。
main にマージしただけでは、公開の環境は変わらない。

1. 画面をビルドする
2. API のイメージを作り、Lightsail で動かす。起動するときに、本番の DB のテーブルをそろえる
3. API が動いたら、画面を公開する

API を起動できなければ、前の API と画面が動いたままになる。
ただし、DB のテーブルは新しくなっていることがある。

### 最初の準備

初めて公開するときだけ、上から順に行う。
Lightsail の API と DB は、`terraform apply` をした時から、使わなくても月に約 30 ドルかかる。

1. AWS Settings の Billing で、spend limit（利用額の上限）が、増える費用より大きいことを確かめる。上限を超えると、公開した画面も使えなくなる
2. Cloudflare のアカウントを作り、「Workers & Pages」で `workers.dev` のサブドメインを決める。画面のアドレスは `https://sumika.<サブドメイン>.workers.dev` になる
3. `infra\production\terraform.tfvars` の `site_url` に、そのアドレスを書いて、コミットする
4. `infra\production` フォルダーで、AWS のリソースを作る

```powershell
terraform init
```

```powershell
terraform apply
```

5. Claude の Console と OpenAI の管理画面で、それぞれ本番用の API キーを作り、利用額の上限を決める。OpenAI では、組織の本人確認が要ることがある
6. リポジトリの直下で、API のシークレットを AWS の Parameter Store に入れる。Claude のキーと OpenAI のキーを、順に貼り付ける。S3 のキーは自動で作られる。あとから片方だけを替えるときは、もう片方は何も貼り付けずに Enter を押す

```powershell
uv run --no-project --with boto3 python infra/scripts/set_production_secrets.py
```

7. Cloudflare で、「Edit Cloudflare Workers」のテンプレートから API トークンを作る
8. GitHub のリポジトリの Settings で、Actions の Secrets に `CLOUDFLARE_API_TOKEN` と `CLOUDFLARE_ACCOUNT_ID` を入れる
9. デプロイする

### 本番にスキャンを入れる

1 回デプロイして、DB のテーブルができてから行う。

1. 開発用のバケットにあるスキャンを、本番用のバケットにコピーする。バケットの名前は、`infra\production` で `terraform output files_bucket` を動かすと分かる

```powershell
aws s3 cp s3://<開発用のバケット>/scans/ s3://<本番用のバケット>/scans/ --recursive --profile sumika-profile
```

2. 本番の DB に、この PC からつながるようにする。変わるまで数分かかる

```powershell
aws lightsail update-relational-database --relational-database-name sumika --publicly-accessible --apply-immediately --profile sumika-profile
```

3. `backend` フォルダーで、つなぐ先を本番の DB にする。このターミナルだけで効く

```powershell
$env:DATABASE_URL = aws ssm get-parameter --name /sumika/production/api/DATABASE_URL --with-decryption --query Parameter.Value --output text --profile sumika-profile
```

4. 「スキャンの読み込み」のコマンドでスキャンを読み込み、「会社の登録」の手順で会社を登録する
5. つなぐ先を戻し、DB に外からつながらないようにする

```powershell
Remove-Item Env:DATABASE_URL
```

```powershell
aws lightsail update-relational-database --relational-database-name sumika --no-publicly-accessible --apply-immediately --profile sumika-profile
```

6. 公開した画面に会社としてログインし、物件を登録してスキャンを付ける。公開の範囲は「非公開」にする

### 独自のドメインに替える

1. ドメインを Cloudflare に登録し、Worker に割り当てる
2. `site_url` を新しいアドレスにして、`terraform apply` をする。S3 からスキャンを読める画面のアドレスも変わる
3. デプロイする
