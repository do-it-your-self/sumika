# ランチャー（SysOvarLay）を開く。初めてのときと、コードが変わったときは、先にビルドする。
# Windows PowerShell 5.1 が日本語を読めるように、BOM 付きの UTF-8 で保存する。

$ErrorActionPreference = "Stop"
$launcher = "$(Split-Path $PSScriptRoot)\launcher"
$program = "$launcher\src-tauri\target\release\SysOvarLay.exe"

# 変わっていなくてもビルドには 1 分ほどかかるので、変わったときだけ行う
function Test-BuildIsNeeded {
    if (-not (Test-Path $program)) { return $true }
    $built = (Get-Item $program).LastWriteTime
    $files = git -C $launcher ls-files --cached --others --exclude-standard
    return [bool] ($files | Where-Object { (Get-Item "$launcher\$_" -ErrorAction SilentlyContinue).LastWriteTime -gt $built })
}

function Build-Launcher {
    $tools = @{ npm = "Node.js（https://nodejs.org/）"; cargo = "Rust（https://rustup.rs/）" }
    foreach ($tool in $tools.Keys) {
        if (-not (Get-Command $tool -ErrorAction SilentlyContinue)) { throw "$($tools[$tool]) を入れてから、もう一度動かしてください。" }
    }
    npm install --prefix $launcher --engine-strict --no-audit --no-fund
    if ($LASTEXITCODE -ne 0) { throw "ランチャーの依存パッケージを入れられませんでした" }
    npm run tauri --prefix $launcher -- build --no-bundle
    if ($LASTEXITCODE -ne 0) { throw "ランチャーをビルドできませんでした。開いているランチャーがあれば、閉じてから、もう一度動かしてください。" }
}

if (Test-BuildIsNeeded) { Build-Launcher }
Start-Process $program
