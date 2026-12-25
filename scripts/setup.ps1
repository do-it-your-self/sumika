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

# 名前が $Prefix で始まる項目のうち、どの設定のファイルにも値が無いもの。項目の一覧は、$List のファイルから取る
function Get-MissingSetting([string] $Folder, [string] $List, [string[]] $Files, [string] $Prefix) {
    $lines = $Files | ForEach-Object { "$Folder\$_" } | Where-Object { Test-Path $_ } |
        ForEach-Object { Get-Content $_ -Encoding UTF8 }
    Get-Content "$Folder\$List" -Encoding UTF8 | Where-Object { $_ -match "^$Prefix\w+=" } |
        ForEach-Object { $_.Split("=")[0] } |
        Where-Object { -not ($lines -match "^\s*(export\s+)?$_\s*=[\s'`"]*[^\s'`"#]") }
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

# ログインの設定が無くても、ログインを飛ばして開発できるので、止めずに知らせる
$places = @(
    # 画面の設定は、Vite が開発のときに読むファイルのどれに書いてもよい
    @{ Folder = "frontend"; File = ".env.development.local"; List = ".env"; Prefix = "VITE_COGNITO_"
       Files = ".env", ".env.local", ".env.development", ".env.development.local" }
    @{ Folder = "backend"; File = ".env"; List = "cognito.env"; Prefix = "COGNITO_"
       Files = "cognito.env", ".env" }
)
$notices = foreach ($place in $places) {
    $names = Get-MissingSetting "$root\$($place.Folder)" $place.List $place.Files $place.Prefix
    if ($names) {
        "$($place.Folder)\$($place.File) に書く（値は $($place.Folder)\$($place.List) にあります）"
        $names | ForEach-Object { "  $_" }
    }
}
if ($notices) {
    Write-Host "準備ができました。ただし、次の設定が足りないので、ログインは使えません。`n$($notices -join "`n")" -ForegroundColor Yellow
}
else {
    Write-Host "準備ができました" -ForegroundColor Green
}
