use std::os::windows::process::CommandExt;
use std::path::Path;
use std::process::Command;

const CREATE_NO_WINDOW: u32 = 0x0800_0000;

/// このランチャーをビルドしたリポジトリのフォルダー
pub fn repository() -> &'static Path {
    Path::new(env!("CARGO_MANIFEST_DIR"))
        .ancestors()
        .nth(2)
        .expect("launcher はリポジトリの直下にある")
}

/// ウィンドウを出さずに動かし、出力を受け取る。失敗したら、相手が出した理由を返す
pub fn run(program: &str, arguments: &[&str]) -> Result<String, String> {
    let output = Command::new(program)
        .args(arguments)
        .current_dir(repository())
        .creation_flags(CREATE_NO_WINDOW)
        .output()
        .map_err(|error| format!("{program} を動かせませんでした：{error}"))?;
    if !output.status.success() {
        return Err(String::from_utf8_lossy(&output.stderr).trim().to_owned());
    }
    Ok(String::from_utf8_lossy(&output.stdout).into_owned())
}
