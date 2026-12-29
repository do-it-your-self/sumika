# Windows PowerShell 5.1 が日本語を読めるように、BOM 付きの UTF-8 で保存する

<#
.SYNOPSIS
    画面と API を起動する。コードを変えると、どちらも自動で反映される。Ctrl+C で両方止まる。
.PARAMETER Branch
    起動するブランチ。開いているフォルダーが無ければ、.worktrees に作る。
.PARAMETER FrontendPort
    画面のポート。同じ LAN の機器からも開ける。
.PARAMETER BackendPort
    API のポート。この PC の中からだけ開ける。
.PARAMETER RequireLogin
    この PC で開くときも、ログインを必須にし、スキャンを S3 から読む。ログインの画面や、本番と同じ読み方を試すときに付ける。
.EXAMPLE
    .\startup.bat -Branch feature/example -FrontendPort 5174 -BackendPort 8001
#>
# ランチャーは、動いているもののブランチとポートを引数の名前で見分けるので、名前を省けないようにする
[CmdletBinding(PositionalBinding = $false)]
param(
    [string] $Branch = "main",
    [int] $FrontendPort = 5173,
    [int] $BackendPort = 8000,
    [switch] $RequireLogin
)

$ErrorActionPreference = "Stop"

# Git はフォルダーの名前を UTF-8 で出すので、読む間だけ文字コードを合わせる
function Get-Worktree {
    $encoding = [Console]::OutputEncoding
    [Console]::OutputEncoding = [Text.Encoding]::UTF8
    git -C $PSScriptRoot worktree list --porcelain
    [Console]::OutputEncoding = $encoding
}

# git worktree を使うと、ブランチごとにフォルダーが分かれる
function Get-BranchFolder {
    foreach ($line in Get-Worktree) {
        if ($line.StartsWith("worktree ")) { $folder = $line.Substring("worktree ".Length) }
        if ($line -eq "branch refs/heads/$Branch") { return $folder }
    }
}

function New-BranchFolder {
    # 一覧の最初は、いつもおおもとのフォルダー
    $root = (Get-Worktree)[0].Substring("worktree ".Length)
    $folder = "$root/.worktrees/$Branch"
    git -C $root worktree add $folder $Branch | Out-Host
    if ($LASTEXITCODE -ne 0) { throw "$Branch ブランチのフォルダーを作れませんでした" }

    # この PC だけの設定は Git に入っていないので、おおもとのフォルダーからコピーする
    $settings = @("frontend/.env.development.local")
    # main 以外は使う DB が違うので、setup.ps1 が作る
    if ($Branch -eq "main") { $settings += "backend/.env" }
    foreach ($file in $settings) {
        if (Test-Path "$root/$file") { Copy-Item "$root/$file" "$folder/$file" }
    }
    return $folder
}

function Assert-PortIsFree([int] $Port) {
    $listener = Get-NetTCPConnection -State Listen -LocalPort $Port -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($listener) {
        $process = Get-Process -Id $listener.OwningProcess
        throw "$Port 番のポートは、$($process.ProcessName)（PID $($process.Id)）が使っています。止めるか、-FrontendPort と -BackendPort で別の番号を選んでください。同じブランチは、同時に 1 つしか起動できません。"
    }
}

$folder = Get-BranchFolder
Assert-PortIsFree $FrontendPort
Assert-PortIsFree $BackendPort

if (-not $folder) { $folder = New-BranchFolder }
if (-not (Test-Path "$folder\scripts\setup.ps1")) {
    throw "$Branch ブランチには、まだ起動のスクリプトがありません。main を取り込んでから、もう一度起動してください。"
}
& "$folder\scripts\setup.ps1"

Write-Host "$Branch ブランチを起動します（$folder）" -ForegroundColor Green

# この PC の画面では、ログインを飛ばす。DEVELOPMENT_LOGIN は API が、VITE_ の付くほうは画面が読む
$env:DEVELOPMENT_LOGIN = "$(-not $RequireLogin)".ToLower()
$env:VITE_DEVELOPMENT_LOGIN = $env:DEVELOPMENT_LOGIN

# ログインを飛ばすときは、スキャンもこの PC のフォルダーから読む。ログインを必須にするときは、本番と同じく S3 から読む。
# data は、どのブランチでも、おおもとのフォルダーのものを使う
if ($RequireLogin) {
    Remove-Item Env:SCAN_DATA_FOLDER -ErrorAction SilentlyContinue
}
else {
    $env:SCAN_DATA_FOLDER = (Get-Worktree)[0].Substring("worktree ".Length) + "/data"
}

# Windows の環境変数に AI の API キーが残っていると、backend\.env の値より優先され、チャットなどが使えなくなる。
# .env にキーがあるときは、そちらを使う
foreach ($name in "ANTHROPIC_API_KEY", "OPENAI_API_KEY") {
    if ((Test-Path "$folder\backend\.env") -and (Select-String -Path "$folder\backend\.env" -Pattern "^$name=\S" -Quiet)) {
        Remove-Item "Env:$name" -ErrorAction SilentlyContinue
    }
}

# uvicorn の --reload は使わない。Windows では、再起動のたびに Ctrl+C が画面のサーバーにも届いて止まる
$backend = Start-Process uv -WorkingDirectory "$folder\backend" -NoNewWindow -PassThru -ArgumentList `
    "run", "watchfiles", "`"uvicorn app.main:app --port $BackendPort`"", "app"
try {
    Push-Location "$folder\frontend"
    $env:BACKEND_PORT = $BackendPort
    # npm run dev を通すと、npm のバージョンによっては --port が Vite に届かない
    node node_modules\vite\bin\vite.js --port $FrontendPort
    if ($LASTEXITCODE -ne 0) { throw "画面のサーバーが止まりました" }
}
finally {
    Pop-Location
    # Ctrl+C は API にも届くので、自分で終わるのを待ち、残ったときだけ止める
    if (-not $backend.WaitForExit(3000)) { taskkill /PID $backend.Id /T /F | Out-Null }
}
