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
- `ANTHROPIC_API_KEY` は逆で、`backend\.env` にあれば、Windows の環境変数に同じ名前の値があっても、`.env` の値を使う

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

物件の資料に添えた PDF と画像、物件の画像、メモの画像は、開発でも S3 のバケットに置く。
バケットの名前とリージョンは、Git に入る `backend\uploads.env` にある。
中は、`scans/`（スキャン）と `documents/`（ほかのファイル）に分け、`documents/` の下は物件の ID で分ける。DB には、バケットの中のキーをそのまま入れる。

| ファイル | キー |
| --- | --- |
| 資料のファイル | `documents/<物件 ID>/<資料 ID>/<ランダムな名前>` |
| 物件の画像 | `documents/<物件 ID>/images/<ランダムな名前>` |
| メモの画像 | `documents/<物件 ID>/memos/<ランダムな名前>` |

資料と物件の画像を小さくした絵は、元のファイルの隣に、名前の後ろへ `-thumbnail` を付けて置く。

- 読み書きには、このバケット専用のキーが要る。持っている人から受け取り、`backend\.env` の `UPLOADS_ACCESS_KEY_ID` と `UPLOADS_SECRET_ACCESS_KEY` に書く。秘密なので、Git に入れない。無いと、資料にファイルを添える所、物件の画像を追加する所、メモを残す所が失敗し、スキャンを S3 から読めない
- AWS CLI のプロファイルは要らない
- キーでできるのは、資料用のバケット（名前が `sumika-uploads-` で始まるもの）の中の読み書きだけ
- キーを持つのは、API だけ。画面には渡さない（スキャンだけは、短い間使える URL を渡す）。だれが何を読み書きできるかは、API がログインと物件の持ち主、公開かどうかを見て決める
- バケットと、キーの持ち主の利用者（`sumika-uploads`）は、`infra\uploads` の Terraform で作ってある。外からは見えない設定で、消したファイルは 30 日で完全に消える。`scans/` は作り直しに時間がかかるので、消しても残す
- この PC だけ別の置き場所にするときは、`backend\.env` に `UPLOADS_BUCKET` を書く
- 1 つのファイルは 100 MB まで。物件の画像は、1 枚 20 MB、1 物件 20 枚までで、縮めた画像だけを置く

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
