mod axum_metrics;
mod metrics;
mod portfolio;
mod quotes;

use std::{env, error::Error, str::FromStr, sync::Arc, time::Duration};

use axum::{
    Json, Router,
    extract::State,
    http::StatusCode,
    response::{IntoResponse, Response},
    routing::{get, put},
};
use serde_json::{Number, json};
use sqlx::{
    PgPool,
    postgres::{PgConnectOptions, PgPoolOptions},
};
use tokio::{
    net::TcpListener,
    signal::unix::{SignalKind, signal},
    time::timeout,
};

type Failure = Box<dyn Error + Send + Sync>;
const SYMBOLS: [&str; 3] = ["AAPL", "GOOG", "NVDA"];

fn setting(key: &str, default: &str) -> String {
    env::var(key).unwrap_or_else(|_| default.to_owned())
}

#[tokio::main]
async fn main() -> Result<(), Failure> {
    if env::args().nth(1).as_deref() == Some("--build-info") {
        print!(
            "{}",
            include_str!(concat!(env!("OUT_DIR"), "/build-info.txt"))
        );
        return Ok(());
    }

    let metrics = Arc::new(metrics::Metrics::new());
    let mut terminate = signal(SignalKind::terminate())?;
    let mut interrupt = signal(SignalKind::interrupt())?;
    let url = setting(
        "MARKET_DB_URL",
        "jdbc:postgresql://127.0.0.1:15432/fb_baseline",
    );
    let options = PgConnectOptions::from_str(url.strip_prefix("jdbc:").unwrap_or(&url))?
        .username(&setting("MARKET_DB_USER", "fb_baseline"))
        .password(&setting("MARKET_DB_PASSWORD", "fb_baseline"));
    let db = PgPoolOptions::new()
        .max_connections(4)
        .connect_with(options)
        .await?;
    portfolio::initialize(&db, setting("PORTFOLIO_SEED_USERS", "1000").parse()?).await?;

    let interval: u64 = setting("MARKET_POLL_INTERVAL_MS", "60000").parse()?;
    let delay: u64 = setting("MARKET_POLL_INITIAL_DELAY_MS", "0").parse()?;
    let port: u16 = setting("SERVER_PORT", "8080").parse()?;
    let listener = TcpListener::bind(("0.0.0.0", port)).await?;
    let poller = if setting("MARKET_POLL_ENABLED", "true").eq_ignore_ascii_case("true") {
        if interval == 0 {
            return Err("invalid poll timing".into());
        }
        let client = reqwest::Client::builder()
            .connect_timeout(Duration::from_secs(3))
            .timeout(Duration::from_secs(5))
            .redirect(reqwest::redirect::Policy::none())
            .build()?;
        Some(tokio::spawn(quotes::poll_loop(
            db.clone(),
            client,
            setting("MARKET_FIXTURE_URL", "http://127.0.0.1:8090/quotes"),
            Duration::from_millis(delay),
            Duration::from_millis(interval),
        )))
    } else {
        None
    };
    let router = Router::new()
        .route("/healthz", get(health))
        .route("/readyz", get(ready))
        .route("/users/{id}/portfolio", get(portfolio::portfolio))
        .route("/users/{id}/valuation", get(portfolio::valuation))
        .route("/users/{id}/holdings/{symbol}", put(portfolio::edit))
        .route("/api/quotes/latest", get(quotes::latest))
        .route("/api/quotes/history", get(quotes::history))
        .fallback(|| async { StatusCode::NOT_FOUND })
        .with_state(db.clone());
    let router = axum_metrics::instrument(router, metrics, || "UP");
    let result = axum::serve(listener, router)
        .with_graceful_shutdown(async move {
            tokio::select! {
                _ = terminate.recv() => {},
                _ = interrupt.recv() => {},
            }
        })
        .await;
    if let Some(poller) = poller {
        poller.abort();
        let _ = poller.await;
    }
    db.close().await;
    result?;
    Ok(())
}

async fn health(State(db): State<PgPool>) -> Response {
    let ping = timeout(Duration::from_secs(2), sqlx::query("SELECT 1").execute(&db)).await;
    status(matches!(ping, Ok(Ok(_))))
}

async fn ready(State(db): State<PgPool>) -> Response {
    let result = sqlx::query_scalar(
        "SELECT EXISTS(SELECT 1 FROM portfolio_seed WHERE id=1)
         AND (SELECT count(DISTINCT symbol) FROM quote_samples WHERE symbol IN ('AAPL','GOOG','NVDA'))=3",
    ).fetch_one(&db).await;
    status(matches!(result, Ok(true)))
}

fn status(up: bool) -> Response {
    let (code, value) = if up {
        (StatusCode::OK, "UP")
    } else {
        (StatusCode::SERVICE_UNAVAILABLE, "DOWN")
    };
    (code, Json(json!({"status": value}))).into_response()
}

struct ApiError(StatusCode, &'static str);

impl IntoResponse for ApiError {
    fn into_response(self) -> Response {
        (self.0, Json(json!({"error": self.1}))).into_response()
    }
}

impl From<sqlx::Error> for ApiError {
    fn from(error: sqlx::Error) -> Self {
        if matches!(error, sqlx::Error::RowNotFound) {
            return Self(StatusCode::NOT_FOUND, "user_not_found");
        }
        Self::internal(error)
    }
}

impl ApiError {
    fn internal(error: impl std::fmt::Display) -> Self {
        eprintln!("{error}");
        Self(StatusCode::INTERNAL_SERVER_ERROR, "internal_error")
    }
}

fn number(value: &str) -> Result<Number, ApiError> {
    value.parse().map_err(ApiError::internal)
}
