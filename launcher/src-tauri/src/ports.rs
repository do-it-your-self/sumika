use std::collections::HashSet;
use std::net::{IpAddr, UdpSocket};

use crate::programs::run;

/// 画面と API が使うポートの組
#[derive(Clone, Copy, Debug, PartialEq)]
pub struct Ports {
    pub frontend: u16,
    pub backend: u16,
}

impl Ports {
    pub fn both(self) -> [u16; 2] {
        [self.frontend, self.backend]
    }
}

/// main のポート。startup.ps1 の既定と同じ番号にする
pub const MAIN: Ports = Ports {
    frontend: 5173,
    backend: 8000,
};

/// この PC で待ち受けているポート
pub fn listening() -> Result<HashSet<u16>, String> {
    Ok(read_listening(&run("netstat", &["-an"])?))
}

fn read_listening(netstat: &str) -> HashSet<u16> {
    netstat
        .lines()
        .filter(|line| line.contains("LISTENING"))
        .filter_map(|line| {
            let (_, port) = line.split_whitespace().nth(1)?.rsplit_once(':')?;
            port.parse().ok()
        })
        .collect()
}

/// main のポートから番号を 1 つずつ上げ、画面と API の両方が空いている組を選ぶ
pub fn find_free(used: &HashSet<u16>) -> Ports {
    let mut ports = MAIN;
    while ports.both().iter().any(|port| used.contains(port)) {
        ports.frontend += 1;
        ports.backend += 1;
    }
    ports
}

/// 同じ LAN の機器から見た、この PC のアドレス
pub fn lan_address() -> Option<IpAddr> {
    let socket = UdpSocket::bind("0.0.0.0:0").ok()?;
    // UDP の connect は何も送らず、外へ出るときに使うアドレスが決まるだけ。宛先は文書用の番号
    socket.connect("192.0.2.1:9").ok()?;
    Some(socket.local_addr().ok()?.ip())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reads_only_listening_ports() {
        let netstat = "\r
  プロトコル  ローカル アドレス      外部アドレス           状態\r
  TCP         0.0.0.0:5173           0.0.0.0:0              LISTENING\r
  TCP         127.0.0.1:52000        127.0.0.1:5173         ESTABLISHED\r
  TCP         [::1]:8000             [::]:0                 LISTENING\r
  UDP         0.0.0.0:5353           *:*                    \r
";
        assert_eq!(read_listening(netstat), HashSet::from([5173, 8000]));
    }

    #[test]
    fn uses_the_main_ports_when_free() {
        assert_eq!(find_free(&HashSet::new()), MAIN);
    }

    #[test]
    fn skips_a_pair_when_either_port_is_used() {
        let used = HashSet::from([5173, 8001]);
        let expected = Ports {
            frontend: 5175,
            backend: 8002,
        };
        assert_eq!(find_free(&used), expected);
    }
}
