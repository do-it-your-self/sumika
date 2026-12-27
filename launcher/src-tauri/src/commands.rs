//! 画面から呼ぶ処理

use std::sync::Mutex;
use std::thread;
use std::time::Duration;

use sysinfo::System;
use tauri::State;

use crate::branches;
use crate::ports::{self, Ports};
use crate::servers::{self, Server};

/// 起動や停止の途中で、ほかの処理が一覧を調べたり、同じポートを選んだりしないように、1 つずつ使う
pub type Processes = Mutex<System>;

#[tauri::command(async)]
pub fn list_branches() -> Result<Vec<String>, String> {
    branches::list()
}

/// GitHub のブランチを取り込んでから、一覧を返す
#[tauri::command(async)]
pub fn fetch_branches() -> Result<Vec<String>, String> {
    branches::fetch()?;
    branches::list()
}

#[tauri::command(async)]
pub fn list_servers(processes: State<Processes>) -> Result<Vec<Server>, String> {
    servers::list(&mut processes.lock().unwrap())
}

/// 動いているものはそのままにして、空いているポートで起動する
#[tauri::command(async)]
pub fn start_on_free_port(branch: &str, processes: State<Processes>) -> Result<(), String> {
    branches::check_can_start(branch)?;
    let mut system = processes.lock().unwrap();
    let mut used = ports::listening()?;
    for server in servers::list(&mut system)? {
        // 続けて押されても、同じブランチは 1 つしか起動しない
        if server.branch == branch {
            return Ok(());
        }
        used.extend(server.ports.both());
    }
    start(branch, ports::find_free(&used), &mut system)
}

/// main のポートで動いているものを止めて、そのポートで起動する
#[tauri::command(async)]
pub fn start_on_main_port(branch: &str, processes: State<Processes>) -> Result<(), String> {
    // 起動できないブランチのために、動いているものを止めない
    branches::check_can_start(branch)?;
    let mut system = processes.lock().unwrap();
    for server in servers::list(&mut system)? {
        if server.is_on_main_port || server.branch == branch {
            servers::stop(&server);
        }
    }
    start(branch, ports::MAIN, &mut system)
}

/// 動いているものを止めて、同じポートで起動し直す
#[tauri::command(async)]
pub fn restart(branch: &str, processes: State<Processes>) -> Result<(), String> {
    // 起動できないブランチのために、動いているものを止めない
    branches::check_can_start(branch)?;
    let mut system = processes.lock().unwrap();
    let running = servers::list(&mut system)?;
    let Some(server) = running.iter().find(|server| server.branch == branch) else {
        return Ok(());
    };
    servers::stop(server);
    start(branch, server.ports, &mut system)
}

#[tauri::command(async)]
pub fn stop(branch: &str, processes: State<Processes>) -> Result<(), String> {
    for server in servers::list(&mut processes.lock().unwrap())? {
        if server.branch == branch {
            servers::stop(&server);
        }
    }
    Ok(())
}

/// 起動して、一覧に出るまで待つ
fn start(branch: &str, ports: Ports, system: &mut System) -> Result<(), String> {
    servers::start(branch, ports)?;
    for _ in 0..20 {
        let running = servers::list(system)?;
        if running.iter().any(|server| server.branch == branch) {
            break;
        }
        thread::sleep(Duration::from_millis(100));
    }
    Ok(())
}
