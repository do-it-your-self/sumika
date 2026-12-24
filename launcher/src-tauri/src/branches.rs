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
}
