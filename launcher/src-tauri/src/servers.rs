use std::os::windows::process::CommandExt;
use std::path::Path;
use std::process::Command;

use serde::Serialize;
use sysinfo::{Process, ProcessRefreshKind, ProcessesToUpdate, System, UpdateKind};

use crate::ports::{self, Ports};
use crate::programs::{repository, run};

const CREATE_NEW_CONSOLE: u32 = 0x0000_0010;

/// 起動のスクリプトで動いている、1 つのブランチの画面と API
#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Server {
    pub branch: String,
    /// 画面と API の両方につながるようになったか
    is_ready: bool,
    pub is_on_main_port: bool,
    /// この PC で画面を開くアドレス
    url: String,
    /// 同じ LAN の機器から画面を開くアドレス
    lan_url: Option<String>,
    #[serde(skip)]
    pub ports: Ports,
    /// 止めるプログラムの番号。画面では、一覧の行を見分けるのに使う
    process: u32,
}

/// 進み具合とログは、新しく開くウィンドウに出る
pub fn start(branch: &str, ports: Ports) -> Result<(), String> {
    Command::new(repository().join("startup.bat"))
        .args(["-Branch", branch])
        .args(["-FrontendPort", &ports.frontend.to_string()])
        .args(["-BackendPort", &ports.backend.to_string()])
        .creation_flags(CREATE_NEW_CONSOLE)
        .spawn()
        .map_err(|error| format!("起動できませんでした：{error}"))?;
    Ok(())
}

/// もう終わっていたときの失敗は知らせない。止まらなければ、一覧に残るので分かる
pub fn stop(server: &Server) {
    let process = server.process.to_string();
    let _ = run("taskkill", &["/PID", &process, "/T", "/F"]);
}

/// ランチャーを使わずに起動したものも含めて、いま動いているものを調べる
pub fn list(system: &mut System) -> Result<Vec<Server>, String> {
    system.refresh_processes_specifics(
        ProcessesToUpdate::All,
        true,
        ProcessRefreshKind::nothing().with_cmd(UpdateKind::OnlyIfNotSet),
    );
    let listening = ports::listening()?;
    let lan_address = ports::lan_address();
    let mut servers: Vec<Server> = system
        .processes()
        .values()
        .filter_map(|process| {
            let (branch, ports) = read_command(&words(process))?;
            Some(Server {
                branch,
                is_ready: ports.both().iter().all(|port| listening.contains(port)),
                is_on_main_port: ports.frontend == ports::MAIN.frontend,
                url: format!("http://localhost:{}", ports.frontend),
                lan_url: lan_address
                    .map(|address| format!("http://{address}:{}", ports.frontend)),
                ports,
                process: window_of(process, system).pid().as_u32(),
            })
        })
        .collect();
    servers.sort_by_key(|server| server.ports.frontend);
    Ok(servers)
}

fn words(process: &Process) -> Vec<String> {
    let mut words = Vec::new();
    for word in process.cmd() {
        words.push(word.to_string_lossy().into_owned());
    }
    words
}

/// 止めたときにウィンドウも閉じるように、startup.bat から動いていればそちらを選ぶ
fn window_of<'a>(process: &'a Process, system: &'a System) -> &'a Process {
    let parent = process.parent().and_then(|id| system.process(id));
    match parent {
        Some(parent) if words(parent).join(" ").contains("startup.bat") => parent,
        _ => process,
    }
}

/// PowerShell のコマンドラインから、起動したブランチとポートを読み取る
fn read_command(words: &[String]) -> Option<(String, Ports)> {
    let file = words.iter().position(|word| word == "-File")?;
    let (script, options) = words[file + 1..].split_first()?;
    if !is_startup_script(script) {
        return None;
    }
    let port = |name: &str, default: u16| {
        read_option(options, name)
            .and_then(|value| value.parse().ok())
            .unwrap_or(default)
    };
    let branch = read_option(options, "Branch").unwrap_or("main");
    let ports = Ports {
        frontend: port("FrontendPort", ports::MAIN.frontend),
        backend: port("BackendPort", ports::MAIN.backend),
    };
    Some((branch.to_owned(), ports))
}

/// PowerShell は、-Br のような省略形や、-Branch:feature/a、--Branch、長いダッシュの形も受け取る
fn read_option<'a>(options: &'a [String], name: &str) -> Option<&'a str> {
    let at = options.iter().position(|word| {
        let key = word.split(':').next().unwrap_or_default();
        let short = key.trim_start_matches(['-', '–', '—', '―']);
        short.len() < key.len()
            && !short.is_empty()
            && name.to_lowercase().starts_with(&short.to_lowercase())
    })?;
    match options[at].split_once(':') {
        Some((_, value)) if !value.is_empty() => Some(value),
        _ => options.get(at + 1).map(String::as_str),
    }
}

/// ほかのプロジェクトにある、同じ名前のスクリプトと取り違えないようにする
fn is_startup_script(path: &str) -> bool {
    // PowerShell は、区切りが / のパスでもスクリプトを動かせる
    let path = path.to_lowercase().replace('/', r"\");
    let repository = repository().to_string_lossy().to_lowercase();
    Path::new(&path).starts_with(repository) && path.ends_with(r"\scripts\startup.ps1")
}

#[cfg(test)]
mod tests {
    use super::*;

    fn command(script: &str, options: &[&str]) -> Vec<String> {
        let start = ["powershell", "-NoProfile", "-File", script];
        let words = start.iter().chain(options);
        words.map(|word| word.to_string()).collect()
    }

    fn in_repository(script: &str) -> String {
        repository().join(script).to_string_lossy().into_owned()
    }

    #[test]
    fn reads_the_branch_and_ports() {
        let script = in_repository(r"scripts\startup.ps1");
        let options = [
            "-Branch",
            "feature/a",
            "-FrontendPort",
            "5174",
            "-BackendPort",
            "8001",
        ];
        let ports = Ports {
            frontend: 5174,
            backend: 8001,
        };
        assert_eq!(
            read_command(&command(&script, &options)),
            Some(("feature/a".to_owned(), ports))
        );
    }

    #[test]
    fn reads_every_form_that_powershell_accepts() {
        let script = in_repository(r"scripts\startup.ps1");
        let short = ["-Br", "feature/a", "-F", "5174", "-backend", "8001"];
        let colon = ["-Branch:feature/a", "-F:5174", "-BackendPort:", "8001"];
        let double = ["--Branch", "feature/a", "--F", "5174", "--Ba", "8001"];
        let long = ["–Branch", "feature/a", "—F:5174", "―Ba", "8001"];
        let ports = Ports {
            frontend: 5174,
            backend: 8001,
        };
        for options in [&short[..], &colon[..], &double[..], &long[..]] {
            assert_eq!(
                read_command(&command(&script, options)),
                Some(("feature/a".to_owned(), ports))
            );
        }
    }

    #[test]
    fn defaults_to_main() {
        let script = in_repository(r"scripts\startup.ps1");
        assert_eq!(
            read_command(&command(&script, &[])),
            Some(("main".to_owned(), ports::MAIN))
        );
    }

    #[test]
    fn reads_a_script_path_with_forward_slashes() {
        let script = in_repository(r"scripts\startup.ps1").replace('\\', "/");
        assert_eq!(
            read_command(&command(&script, &[])),
            Some(("main".to_owned(), ports::MAIN))
        );
    }

    #[test]
    fn ignores_other_scripts() {
        let setup = in_repository(r"scripts\setup.ps1");
        assert_eq!(read_command(&command(&setup, &[])), None);
        let other = r"C:\other\scripts\startup.ps1";
        assert_eq!(read_command(&command(other, &[])), None);
    }
}
