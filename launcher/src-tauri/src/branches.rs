use crate::programs::run;

/// GitHub のブランチを取り込む
pub fn fetch() -> Result<(), String> {
    run("git", &["fetch", "--prune", "origin"])
        .map_err(|reason| format!("GitHub のブランチを取り込めませんでした\n{reason}"))?;
    Ok(())
}

/// 手元と GitHub のブランチ。main を先頭に、新しい順に並べる
pub fn list() -> Result<Vec<String>, String> {
    let refs = run(
        "git",
        &[
            "for-each-ref",
            "--sort=-committerdate",
            "--format=%(refname)",
            "refs/heads",
            "refs/remotes/origin",
        ],
    )?;
    Ok(read_names(&refs))
}

/// 起動のスクリプトがまだ入っていないブランチなら、理由を返す
pub fn check_can_start(branch: &str) -> Result<(), String> {
    let mut source = format!("refs/heads/{branch}");
    // ローカルに無いブランチは、GitHub のコードで起動する
    if run("git", &["rev-parse", "--verify", "--quiet", &source]).is_err() {
        source = format!("refs/remotes/origin/{branch}");
    }
    if has_startup_script(&source) {
        return Ok(());
    }
    Err(format!(
        "{branch} ブランチには、まだ起動のスクリプトがありません。main を取り込んでから、もう一度起動してください。"
    ))
}

fn has_startup_script(commit: &str) -> bool {
    let script = format!("{commit}:scripts/setup.ps1");
    run("git", &["cat-file", "-e", &script]).is_ok()
}

fn read_names(refs: &str) -> Vec<String> {
    let mut names = vec!["main".to_owned()];
    for line in refs.lines() {
        let name = line
            .strip_prefix("refs/heads/")
            .or_else(|| line.strip_prefix("refs/remotes/origin/"));
        if let Some(name) = name
            && name != "HEAD"
            && !names.iter().any(|known| known == name)
        {
            names.push(name.to_owned());
        }
    }
    names
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn merges_local_and_remote_branches_with_main_first() {
        let refs = "refs/heads/feature/b\n\
                    refs/remotes/origin/feature/b\n\
                    refs/remotes/origin/feature/a\n\
                    refs/remotes/origin/HEAD\n\
                    refs/remotes/origin/main\n\
                    refs/heads/main\n";
        assert_eq!(read_names(refs), ["main", "feature/b", "feature/a"]);
    }

    #[test]
    fn finds_the_startup_script_only_where_it_is_committed() {
        // Git が「空のフォルダー」に決めている番号
        let empty = "4b825dc642cb6eb9a060e54bf8d69288fbee4904";
        assert!(has_startup_script("HEAD"));
        assert!(!has_startup_script(empty));
    }
}
