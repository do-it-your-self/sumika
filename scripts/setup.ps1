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

$settings = "$root\backend\.env"
if (-not (Test-Path $settings)) { Copy-Item "$settings.example" $settings }
# あとから増えた項目だけを足す。書いてある値は変えない
$names = Get-Content $settings -Encoding UTF8 | ForEach-Object { $_.Split("=")[0].Trim() }
$added = Get-Content "$settings.example" -Encoding UTF8 | Where-Object { $_ -match "^\w+=" -and $_.Split("=")[0] -notin $names }
if ($added) {
    Add-Content $settings (@("") + $added) -Encoding UTF8
    Write-Host "backend\.env に、次の項目を足しました。説明は backend\.env.example にあります。`n$($added -join "`n")"
}

Invoke-Step "開発用の DB を起動する（Docker Desktop が動いている必要がある）" {
    docker compose --file "$root\compose.yaml" up --detach --wait
}
Invoke-Step "DB のテーブルをそろえる" {
    uv run --directory "$root\backend" alembic upgrade head
}

Write-Host "準備ができました" -ForegroundColor Green
