# 3DGS のパイプライン

家の動画から、内見用のスキャンを作るパイプラインのフォルダーです。
今あるのは、パイプラインに要る外部のソフト・モデル・Python の環境をそろえるセットアップだけです。
工程を動かすコードは、まだありません。

> [!WARNING]
> - 全部そろえるには、ダウンロードに約 29 GB、ディスクに約 93 GB が要ります。
> - NVIDIA の GPU（メモリ 8 GB 以上）が無いと動きません。
> - スクリプトだけではそろいません。
>   先に Docker・Node.js・uv・GPU のドライバーを入れ、SAM 3 の利用の申請と、NVIDIA NGC のアカウントの作成を済ませてください。
> - 画面や API の開発には要りません。
>   `npm install`、`uv sync`、`docker compose up` では、ここにあるものは何も入りません。

## 先に用意するもの

| もの | 条件 | 動くことを確かめたバージョン |
|---|---|---|
| OS | Windows（x64）。ffmpeg・COLMAP・Brush の入手元を、まだ Windows 用しか決めていません | Windows 11 |
| GPU | NVIDIA、メモリ 8 GB 以上 | RTX 3050（8 GB） |
| GPU のドライバー | 580 以上。COLMAP が CUDA 13.2 で作られています。Fixer のコンテナは CUDA 12.9 なので、これで足ります | 610.88 |
| 置き場所（既定では、このフォルダーの `installed/`）の空き | 21 GB 以上。コンテナを除く全部と、入れている間の作業用です | |
| Docker がデータを置いているドライブの空き | 75 GB 以上。Fixer のコンテナの分です | |
| Docker に割り当てるメモリ | 8 GB 以上。Fixer が最大で約 5 GB を使います | コンテナの上限を 8 GB にして確認 |
| [uv](https://docs.astral.sh/uv/) | Python（3.10 と 3.12）は uv が入れるので、別に用意しなくてかまいません | 0.12 |
| [Node.js](https://nodejs.org/) | 22 以上 | 24.14 |
| [Docker](https://docs.docker.com/get-started/get-docker/) | コンテナから GPU を使えること | 29.9 |

コンテナから GPU を使えるかは、次のコマンドで GPU の名前が出るかを見ると分かります。

```powershell
docker run --rm --gpus all ubuntu nvidia-smi
```

## 入れ方

1. そろえるものの一覧と、先にしておくことを見ます。

   ```powershell
   cd 3DGS-pipeline
   uv run python -m pipeline_setup status
   ```

2. 下の「申請とログイン」の 2 つを済ませます。
3. Docker がデータを置いているドライブを確かめて、環境変数で指定します。
   コンテナを作る前に、そのドライブの空きを調べるためです。
   場所は、Docker Desktop の設定（Settings）の「Disk image location」に出ます。
   バージョンによって、VM resources か、Resources → Advanced の中にあります。
   たとえば `E:\docker\wsl` と出たら、次のように指定します。

   ```powershell
   $env:SCAN_PIPELINE_DOCKER_DIR = "E:\"
   ```

   違うドライブを指定すると、空きが足りなくてもコンテナを作り始めることがあります。
4. 全部を順に入れます。

   ```powershell
   uv run python -m pipeline_setup install
   ```

もう入っているものは飛ばします。
入らないものがあっても、残りを入れてから、最後に理由をまとめて出します。
原因を直してから同じコマンドを動かすと、残りだけを入れます。
同じソフトが PC に入っていても、それは使わず、バージョンを固定したものを入れます。

Python の環境（`rendering-env`、`segmentation-env`）で `no Python executable was found` と出るときは、環境が壊れて Python の本体が無くなっています。
置き場所にあるその環境のフォルダーを消してから、もう一度動かしてください。

名前を並べると、選んだものだけを入れます。

```powershell
uv run python -m pipeline_setup install ffmpeg colmap brush
```

## そろえるもの

1 GB は 10 億バイトです。

| 名前 | 用途 | ダウンロード | ディスク | ライセンス |
|---|---|---:|---:|---|
| ffmpeg（9.0） | 動画から、ぶれの少ないフレームを取り出す | 0.1 GB | 0.3 GB | GPL 3 |
| colmap（4.2.1） | フレームを撮った位置と向きを計算する | 0.4 GB | 0.8 GB | BSD（SiftGPU を除く。「注意」を参照） |
| brush（0.3.0） | 3DGS を学習して Splat を作る | 0.2 GB | 0.2 GB | Apache 2.0 |
| splat-transform（3.12.0） | Splat を Web で表示する形に変える | 0.1 GB | 0.2 GB | MIT |
| rendering-env | 学習した Splat から、目の高さの画面を描く（gsplat 1.5.3、torch 2.4.1） | 2.6 GB | 4.9 GB | gsplat は Apache 2.0 |
| segmentation-env | SAM 3 を動かして、写真から物を切り抜く（transformers 5.25.1、torch 2.11.0） | 2.8 GB | 4.6 GB | transformers は Apache 2.0 |
| fixer-model | 描いた画面の崩れを直すモデルの重み（NVIDIA Fixer） | 5.5 GB | 5.5 GB | NVIDIA Open Model License |
| fixer-container | NVIDIA Fixer を動かすコンテナ | 13.5 GB | 73.0 GB | Fixer のコードは Apache 2.0。元のイメージは NVIDIA NGC の条件 |
| sam3-model | 写真から物を切り抜くモデルの重み（SAM 3） | 3.4 GB | 3.4 GB | SAM License |
| 合計 | | 28.6 GB | 92.9 GB | |

このほかに、セットアップ自身の環境（`.venv`）に約 0.1 GB を使います。

## 申請とログイン

トークンや API キーは、使う人が自分のものを使います。
このリポジトリのファイルには書かないでください。

### SAM 3 の重み（Hugging Face）

1. <https://huggingface.co/facebook/sam3> で条件を読み、利用を申請します。
2. 承認されたら、ログインします。

   ```powershell
   uv run hf auth login
   ```

### Fixer のコンテナ（NVIDIA NGC）

1. <https://ngc.nvidia.com/> でアカウントを作り、API キーを作ります。
2. ログインします。ユーザー名は `$oauthtoken`（この文字のまま）、パスワードは API キーです。

   ```powershell
   docker login nvcr.io
   ```

### 重みをもう持っているとき

SAM 3 と Fixer の重みは、ダウンロードせずに、持っているファイルを使えます。
この 2 つには、ログインも要りません。
ダウンロードしないときも、使うときの条件は同じです（下の「ライセンス」）。

1. 置き場所の下にフォルダーを作り、ファイルをコピーします。
   元のファイルは、消さずに残してください。
   ファイルの名前は、`dependencies/components.toml` の `[component.files]` にそろえます。

   | 名前 | フォルダー |
   |---|---|
   | sam3-model | `sam3-model-3c879f3/` |
   | fixer-model | `fixer-model-ca20a25/`（中に `base/` と `pretrained/`） |

2. `install` を動かします。
   重みだけを先に確かめるときは、`uv run python -m pipeline_setup install fixer-model sam3-model` を動かします。
   中身の SHA-256 が定義と合えば、そのまま使います。
   足りないファイルは、ダウンロードします（SAM 3 はログインが要ります）。
   中身の違うファイルがあると、その重みはダウンロードせずに、ファイルの名前を示します。
   ほかのものは、続けて入れます。
   違うファイルは消えません。
   正しいファイルに替えるか、ほかのフォルダーへ移してから、もう一度動かしてください。

## 注意

### ディスク

- Fixer のコンテナは、Docker がデータを置いているドライブに入ります。
  そのドライブがいっぱいになると、同じ Docker で動いている開発用の DB も止まるおそれがあります。
  セットアップは、`SCAN_PIPELINE_DOCKER_DIR` で指定されたドライブの空きを調べ、足りなければ作り始めません。
- `docker image ls` に出るコンテナの大きさは 43 GB ですが、実際には約 73 GB を使います。
  Docker が、展開したもの（約 30 GB）をイメージ用とビルド用に 1 組ずつ持つためです。
- Docker Desktop の仮想ディスクは、中のイメージを消しても自動では縮みません。
- Brush は、動かしたときの作業フォルダーに `target/`（GPU の調整の記録）を作ります。
  リポジトリの中で動かすと Git の追加の対象に出るので、作業用のフォルダーで動かしてください。

### メモリ

- Docker Desktop（WSL 2）に割り当てたメモリが少ないと、Fixer の重みを読めずに終わります。
  今の割り当ては、次のコマンドで分かります（単位はバイト）。

  ```powershell
  docker info --format "{{.MemTotal}}"
  ```

- 8 GB より少ないときだけ、`%USERPROFILE%\.wslconfig` に次のように書いて増やします。
  8 GB は最低の値なので、今のほうが大きければ変えないでください。
  変えたあとの `wsl --shutdown` で、動いているコンテナは全部止まります。

  ```ini
  [wsl2]
  memory=8GB
  ```

### GPU と時間

- 8 GB の GPU では、GPU を使う処理を同時に 1 つだけ動かしてください。
  画面の表示だけで 2〜3 GB が使われていることがあります。
- Fixer の公式の推論スクリプトは、既定では 8 枚をまとめて処理します。
  8 GB の GPU ではメモリがあふれるので、`--batch_size 1 --warmup-iters 0` を付けて 1 枚ずつ動かしてください。
- 約 1 時間の動画 1 本からスキャンを作るには、RTX 3050（8 GB）で丸 1 日ほどかかります。

### ライセンス

- COLMAP に入っている SiftGPU は、教育・研究・非営利の目的に限って使えるライセンスです。
  COLMAP が GPU で特徴点を取り出すときに使われます。
  営利の目的で使う前に、使ってよいかを確かめてください。
- SAM 3 と Fixer の重み、Fixer の元のイメージにも、それぞれの条件があります。

## 置き場所を変える・消す

置き場所は `3DGS-pipeline/installed/` で、Git には入りません。
ほかのドライブに置くときは、セットアップを動かすたびに、先に環境変数で指定します。
ほかのファイルを入れていない、専用のフォルダーを指定してください。
ffmpeg・COLMAP・Brush は、`brush-0.3.0` のような同じ名前のフォルダーがあると、中身を消してから入れます。
コンテナだけは Docker がデータを置いているドライブに入り、この指定は効きません。

```powershell
$env:SCAN_PIPELINE_INSTALL_DIR = "E:\sumika-pipeline"
```

- 消すときは、置き場所のフォルダーを消します。
  コンテナは、`docker image ls sumika-fixer-container` で出るイメージを `docker image rm` で消します。
  Docker に残るビルド用の分は、`docker builder prune` で消します。
  ほかのビルドのキャッシュもいっしょに消えます。
- `git clean -fdx` は、Git に入れていないものを全部消します。
  `3DGS-pipeline/installed/` と、作業用の `scan-work/` も消えます。

## そろえるものを変える

| 変えるもの | 直すファイル |
|---|---|
| 入手元、バージョン、SHA-256、大きさ、用途 | `dependencies/components.toml` |
| Python の環境 | `dependencies/<名前>/pyproject.toml`（直したら、そのフォルダーで `uv lock`） |
| splat-transform | `dependencies/splat-transform/package.json`（直したら、そのフォルダーで `npm install --package-lock-only`） |
| Fixer のコンテナ | `dependencies/fixer-container/Dockerfile` |

大きさ・用途・バージョンが変わったら、この文書の「そろえるもの」の表も直します。
表の大きさと合計が定義と違うと、`uv run pytest` が失敗します。
警告、「先に用意するもの」、「注意」に書いた大きさは、テストでは調べないので、いっしょに見直してください。
重みのバージョンを変えたら、「重みをもう持っているとき」の表のフォルダー名も直します。

直したものだけが「まだ」に戻り、次の `install` で入れ直します。
バージョンを変えたソフトとモデルは新しいフォルダーに入り、古いフォルダーは残ります。

## まだ確かめていないこと

- SAM 3 と Fixer の重みを、Hugging Face から最後までダウンロードすること。
  持っているファイルを使って入れることは確かめました。
- Fixer のコンテナの元のイメージを、NVIDIA NGC からダウンロードすること。
  Docker にもう入っている元のイメージから作ることは確かめました。
- Linux で動かすこと。
  COLMAP の公式の配布には Linux 用が無いので、入れる方法から決める必要があります。
