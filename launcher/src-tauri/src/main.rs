//! ブランチを選んで、画面と API を起動・停止する

#![cfg_attr(not(debug_assertions), windows_subsystem = "windows")]

mod branches;
mod commands;
mod ports;
mod programs;
mod servers;

use sysinfo::System;

fn main() {
    let system = System::new().expect("sysinfo は Windows に対応している");
    tauri::Builder::default()
        .plugin(tauri_plugin_opener::init())
        .manage(commands::Processes::new(system))
        .invoke_handler(tauri::generate_handler![
            commands::list_branches,
            commands::fetch_branches,
            commands::list_servers,
            commands::start_on_free_port,
            commands::start_on_main_port,
            commands::restart,
            commands::stop,
        ])
        .run(tauri::generate_context!())
        .expect("ランチャーの画面を開けない");
}
