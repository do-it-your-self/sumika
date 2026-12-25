# 開発に要るものをそろえる。そろっているものは飛ばすので、何度動かしてもよい。
# Windows PowerShell 5.1 が日本語を読めるように、BOM 付きの UTF-8 で保存する。

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot

function Invoke-Step([string] $Name, [scriptblock] $Command) {
    Write-Host "== $Name" -ForegroundColor Cyan
    & $Command
    # 外部のコマンドが失敗しても、PowerShell 5.1 は止まらずに先へ進む
    if ($LASTEXITCODE -ne 0) { throw "失敗しました：$Name" }
}

$tools = [ordered]@{
    git    = "Git             https://git-scm.com/"
    node   = "Node.js         https://nodejs.org/"
    uv     = "uv              https://docs.astral.sh/uv/"
    docker = "Docker Desktop  https://docs.docker.com/desktop/"
}
$missing = $tools.Keys | Where-Object { -not (Get-Command $_ -ErrorAction SilentlyContinue) }
if ($missing) {
    $list = $missing | ForEach-Object { $tools[$_] }
    throw "次のものを入れてから、もう一度動かしてください。`n$($list -join "`n")"
}

Invoke-Step "画面の依存パッケージを入れる" {
    npm install --prefix "$root\frontend" --engine-strict --no-audit --no-fund
}
Invoke-Step "API の依存パッケージを入れる" {
    uv sync --project "$root\backend"
}

Invoke-Step "開発用の DB を起動する（Docker Desktop が動いている必要がある）" {
    docker compose --file "$root\compose.yaml" up --detach --wait
}

$settings = "$root\backend\.env"
if (-not (Test-Path $settings)) {
    if ((git -C $root branch --show-current) -eq "main") {
        Copy-Item "$settings.example" $settings
    }
    else {
        Invoke-Step "このブランチの DB を用意する" {
            uv run --directory "$root\backend" python scripts/create_branch_database.py
        }
    }
}
# あとから増えた項目だけを足す。書いてある値は変えない（名前の前に export を付けた書き方もある）
$names = Get-Content $settings -Encoding UTF8 | ForEach-Object { ($_.Split("=")[0] -replace "^\s*export\s").Trim() }
$added = Get-Content "$settings.example" -Encoding UTF8 | Where-Object { $_ -match "^\w+=" -and $_.Split("=")[0] -notin $names }
if ($added) {
    Add-Content $settings (@("") + $added) -Encoding UTF8
    Write-Host "backend\.env に、次の項目を足しました。説明は backend\.env.example にあります。`n$($added -join "`n")"
}

Write-Host "== DB のテーブルをそろえる" -ForegroundColor Cyan
uv run --directory "$root\backend" alembic upgrade head
if ($LASTEXITCODE -ne 0) {
    $head = (uv run --directory "$root\backend" alembic heads).Split(" ")[0]
    Write-Host @"
「Can't locate revision」と出ているときは、ほかのブランチで変えたテーブルが、この DB に残っています。
そのブランチに切り替え、backend フォルダーで次を動かすと、元に戻せます（足したテーブルや列の中身は消えます）。
uv run alembic downgrade $head
"@ -ForegroundColor Yellow
    throw "失敗しました：DB のテーブルをそろえる"
}

# 画面のログインの設定。Vite と同じ順に読むので、あとのファイルに空の行があると、前のファイルの値が消える
$login = [ordered]@{}
foreach ($file in ".env", ".env.local", ".env.development", ".env.development.local") {
    if (-not (Test-Path "$root\frontend\$file")) { continue }
    foreach ($line in Get-Content "$root\frontend\$file" -Encoding UTF8) {
        if ($line -match "^\s*(?:export\s+)?(VITE_COGNITO_\w+)\s*=[\s'`"]*([^\s'`"#]?)") {
            $login[$Matches[1]] = @{ File = $file; IsEmpty = $Matches[2] -eq "" }
        }
    }
}
$empty = $login.Keys | Where-Object { $login[$_].IsEmpty } | ForEach-Object { "frontend\$($login[$_].File) の $_" }
if ($empty) {
    # ログインを飛ばして開発できるので、止めずに知らせる
    Write-Host @"
準備ができました。ただし、次の設定が空なので、ログインは使えません。
$($empty -join "`n")
値を書いてください。frontend\.env のほかのファイルなら、行を消すと、frontend\.env の値が使われます。
"@ -ForegroundColor Yellow
}
else {
    Write-Host "準備ができました" -ForegroundColor Green
}
