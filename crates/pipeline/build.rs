fn main() {
    // Commit hash of the build, for the version block of every output line (VOCALOTL_GIT_SHA overrides).
    let sha = std::env::var("VOCALOTL_GIT_SHA").ok().or_else(|| {
        std::process::Command::new("git")
            .args(["rev-parse", "--short=12", "HEAD"])
            .output()
            .ok()
            .filter(|o| o.status.success())
            .map(|o| String::from_utf8_lossy(&o.stdout).trim().to_string())
    });
    println!(
        "cargo:rustc-env=VOCALOTL_GIT_SHA={}",
        sha.unwrap_or_else(|| "unknown".into())
    );
    println!("cargo:rerun-if-env-changed=VOCALOTL_GIT_SHA");
    println!("cargo:rerun-if-changed=../../.git/HEAD");
}
