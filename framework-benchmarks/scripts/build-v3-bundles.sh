#!/usr/bin/env bash
# Build and stage selected reference candidates from the repository root.
set -euo pipefail
destination=${1:?bundle directory required}
shift
test "$#" -gt 0
mkdir -p "$destination"
destination=$(realpath "$destination")
framework=framework-benchmarks
for candidate do
    bundle="$destination/$candidate"
    mkdir "$bundle"
    case "$candidate" in
        spring-boot)
            app=market-replay-portfolio/app
            mvn -B -P reference -f "$app/pom.xml" clean package dependency:tree -DoutputFile=target/dependencies.txt
            java -Djarmode=tools -jar "$app/target/market-replay-portfolio-0.1.0-SNAPSHOT.jar" extract --destination "$bundle"
            mv "$bundle/"{market-replay-portfolio-0.1.0-SNAPSHOT,application}.jar
            cp "$app/target/dependencies.txt" "$bundle/"
            ;;
        jex-coilbase|quarkus-coilbase|micronaut-data-jdbc|helidon-data-jdbc|vertx)
            app="$framework/$candidate"
            mvn -B -f "$app/pom.xml" clean package dependency:tree -DoutputFile=target/dependencies.txt
            case "$candidate" in
                jex-coilbase) cp -a "$app/target/"{portfolio-jex-coilbase.jar,lib} "$bundle/" ;;
                quarkus-coilbase) cp -a "$app/target/quarkus-app" "$bundle/" ;;
                *) cp -a "$app/target/distribution/." "$bundle/" ;;
            esac
            cp "$app/target/dependencies.txt" "$bundle/"
            ;;
        go-net-http)
            (cd "$framework/$candidate"; CGO_ENABLED=0 go build -mod=readonly -trimpath -o "$bundle/fb-go-http" .)
            "$bundle/fb-go-http" --build-info > "$bundle/go-build.txt"
            ;;
        rust-axum)
            app="$framework/$candidate"
            CARGO_TARGET_DIR="$destination/rust-target" cargo build --locked --release --manifest-path "$app/Cargo.toml"
            cp "$destination/rust-target/release/fb-rust-axum" "$bundle/"
            "$bundle/fb-rust-axum" --build-info > "$bundle/rust-build.txt"
            ;;
        *) echo "Unknown candidate $candidate" >&2; exit 2 ;;
    esac
    cp "$framework/scripts/colocated-guest.py" tools/benchmark-preflight.py "$bundle/"
done
