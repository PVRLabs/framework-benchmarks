use std::{env, process::Command};

fn main() {
    println!("cargo:rerun-if-changed=Cargo.lock");
    println!("cargo:rerun-if-changed=build.rs");
    let compiler = Command::new(env::var_os("RUSTC").unwrap())
        .args(["--version", "--verbose"])
        .output()
        .expect("run rustc");
    assert!(compiler.status.success());
    let compiler = String::from_utf8(compiler.stdout).expect("rustc version in UTF-8");
    let lock = std::fs::read_to_string("Cargo.lock").expect("read Cargo.lock");
    let mut info = format!(
        "{}\ntarget: {}\nprofile: {}\n",
        compiler.trim_end(),
        env::var("TARGET").unwrap(),
        env::var("PROFILE").unwrap()
    );
    for package in lock.split("[[package]]") {
        let mut lines = package.trim().lines();
        if let Some(name) = lines
            .next()
            .and_then(|line| line.strip_prefix("name = \""))
            .and_then(|line| line.strip_suffix('"'))
        {
            if [
                "axum",
                "bigdecimal",
                "chrono",
                "reqwest",
                "serde",
                "serde_json",
                "sqlx",
                "tokio",
            ]
            .contains(&name)
            {
                let version = lines
                    .next()
                    .unwrap()
                    .trim_start_matches("version = ")
                    .trim_matches('"');
                info.push_str(&format!("{name} {version}\n"));
            }
        }
    }
    std::fs::write(
        std::path::Path::new(&env::var_os("OUT_DIR").unwrap()).join("build-info.txt"),
        info,
    )
    .expect("write build information");
}
