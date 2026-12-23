# 3DGS のパイプラインのセットアップ

家の動画から内見用のスキャンを作るパイプラインに要る、外部のソフト・モデル・Python の環境をそろえます。

> [!WARNING]
> 全部で約 29 GB をダウンロードし、ディスクを約 63 GB 使います。
> 要るのは、パイプラインを動かす人だけです。
> 内見の画面や API を開発するだけなら、入れる必要はありません。

## 要る容量と用途

| 名前 | 用途 | ダウンロード | ディスク |
| --- | --- | ---: | ---: |
| `ffmpeg` | 動画から、ぶれの少ないフレームを取り出す | 0.1 GB | 0.3 GB |
| `colmap` | フレームを撮った位置と向きを計算する | 0.4 GB | 0.8 GB |
| `brush` | 3DGS を学習して Splat を作る | 0.2 GB | 0.2 GB |
| `splat-transform` | Splat を Web で表示する形に変える | 0.1 GB | 0.2 GB |
| `rendering-env` | 学習した Splat から、目の高さの画面を描く（gsplat） | 2.6 GB | 4.9 GB |
| `segmentation-env` | SAM 3 を動かして、写真から物を切り抜く | 2.8 GB | 4.6 GB |
| `fixer-model` | 描いた画面の崩れを直すモデルの重み（NVIDIA Fixer） | 5.5 GB | 5.5 GB |
| `fixer-container` | NVIDIA Fixer を動かすコンテナ | 13.5 GB | 43.2 GB |
| `sam3-model` | 写真から物を切り抜くモデルの重み（SAM 3） | 3.4 GB | 3.4 GB |
| 合計 | | 28.6 GB | 63.2 GB |

大きさは Windows で測った値です。
入れる場所は 2 つに分かれるので、空きもそれぞれに要ります。

| 入れる場所 | 入るもの | 要る空き |
| --- | --- | ---: |
| `3DGS-pipeline/installed/`（変えられます） | `fixer-container` のほかのすべて | 21 GB 以上 |
| Docker が使うドライブ | `fixer-container` | 45 GB 以上 |

動画や、パイプラインが作るファイルの分は、この中に入っていません。

## 先に用意するもの

- Windows と、NVIDIA の GPU。
  `ffmpeg`、`colmap`、`brush` の入手元は、まだ Windows 用だけです。
  GeForce RTX 3050（8 GB）の Windows 11 で確かめています。
- [uv](https://docs.astral.sh/uv/)
- Node.js 22 以上（`splat-transform` に使います）
- Docker（`fixer-container` に使います）。
  [NVIDIA NGC](https://ngc.nvidia.com/) のアカウントで、先に `docker login nvcr.io` をします。
- Hugging Face のアカウント（`sam3-model` に使います）。
  [SAM 3 のページ](https://huggingface.co/facebook/sam3)で利用を申請し、承認されたら `uv run hf auth login` でログインします。

## 使い方

`3DGS-pipeline` フォルダーで動かします。

```powershell
uv run python -m pipeline_setup status                # 一覧と大きさ、入っているかを見る
uv run python -m pipeline_setup install               # 足りないものを順に入れる
uv run python -m pipeline_setup install colmap brush  # 選んだものだけを入れる
```

もう入っているものは飛ばします。
途中で止まったら、理由を直してもう一度動かすと、続きから入ります。

`install` は、失敗したところで止まります。
Docker や NGC の用意がまだのときは、`fixer-container` を外し、入れるものの名前を並べて動かしてください。

## 置き場所を変える

環境変数 `SCAN_PIPELINE_INSTALL_DIR` に、入れたいフォルダーを書きます。
`fixer-container` には効きません。

```powershell
$env:SCAN_PIPELINE_INSTALL_DIR = "D:\sumika-pipeline"
```

この書き方は、開いているターミナルの中だけで効きます。

## ライセンスの注意

`colmap` に入っている SiftGPU は、教育・研究・非営利の目的に限って使えます。
営利の目的で使う前に、別の方法に替えるかを決める必要があります。

ほかのソフトとモデルも、使う前にそれぞれのライセンスを確かめてください。
