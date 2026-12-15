use std::{collections::HashSet, str::FromStr, time::Duration};

use axum::{Json, extract::State};
use bigdecimal::{BigDecimal, Signed};
use chrono::{DateTime, Utc};
use serde::{Deserialize, Serialize};
use serde_json::Number;
use sqlx::PgPool;

use crate::{ApiError, Failure, SYMBOLS, number};

#[derive(Serialize)]
#[serde(rename_all = "camelCase")]
pub struct Observation {
    id: i64,
    fetched_at: DateTime<Utc>,
    cycle: i32,
    sample_index: i32,
    market_time: String,
    symbol: String,
    price: Number,
}

pub async fn latest(State(db): State<PgPool>) -> Result<Json<Vec<Observation>>, ApiError> {
    read(
        &db,
        "SELECT id, fetched_at, cycle, sample_index, market_time, symbol, price::text
        FROM quote_samples WHERE id IN (SELECT MAX(id) FROM quote_samples GROUP BY symbol)
        ORDER BY symbol",
    )
    .await
}

pub async fn history(State(db): State<PgPool>) -> Result<Json<Vec<Observation>>, ApiError> {
    read(
        &db,
        "SELECT id, fetched_at, cycle, sample_index, market_time, symbol, price::text
        FROM (SELECT id, fetched_at, cycle, sample_index, market_time, symbol, price,
        ROW_NUMBER() OVER (PARTITION BY symbol ORDER BY id DESC) AS position FROM quote_samples)
        recent WHERE position <= 390 ORDER BY id",
    )
    .await
}

async fn read(db: &PgPool, query: &'static str) -> Result<Json<Vec<Observation>>, ApiError> {
    let rows = sqlx::query_as::<_, (i64, DateTime<Utc>, i32, i32, String, String, String)>(query)
        .fetch_all(db)
        .await?;
    let observations = rows
        .into_iter()
        .map(
            |(id, fetched_at, cycle, sample_index, market_time, symbol, price)| {
                Ok(Observation {
                    id,
                    fetched_at,
                    cycle,
                    sample_index,
                    market_time,
                    symbol,
                    price: number(&price)?,
                })
            },
        )
        .collect::<Result<_, ApiError>>()?;
    Ok(Json(observations))
}

#[derive(Deserialize)]
struct Quote {
    symbol: String,
    price: Number,
}

#[derive(Deserialize)]
#[serde(rename_all = "camelCase")]
struct Batch {
    cycle: i32,
    sample_index: i32,
    market_time: String,
    quotes: Vec<Quote>,
}

pub async fn poll_loop(
    db: PgPool,
    client: reqwest::Client,
    url: String,
    delay: Duration,
    interval: Duration,
) {
    tokio::time::sleep(delay).await;
    loop {
        match poll(&db, &client, &url).await {
            Ok(()) => eprintln!("Synchronized three market quotes"),
            Err(error) => eprintln!("Market quote poll failed: {error}"),
        }
        tokio::time::sleep(interval).await;
    }
}

async fn poll(db: &PgPool, client: &reqwest::Client, url: &str) -> Result<(), Failure> {
    let response = client.get(url).send().await?;
    if response.status() != reqwest::StatusCode::OK {
        return Err(format!("fixture returned HTTP {}", response.status()).into());
    }
    let batch: Batch = serde_json::from_slice(&response.bytes().await?)?;
    if batch.cycle < 0
        || !(0..390).contains(&batch.sample_index)
        || batch.quotes.len() != SYMBOLS.len()
    {
        return Err("invalid replay metadata or quote count".into());
    }
    let minute = 9 * 60 + 30 + batch.sample_index;
    if batch.market_time != format!("{:02}:{:02}", minute / 60, minute % 60) {
        return Err("invalid replay market time".into());
    }
    let mut seen = HashSet::new();
    for quote in &batch.quotes {
        let price = BigDecimal::from_str(&quote.price.to_string())?;
        let (_, scale) = price.as_bigint_and_exponent();
        if !SYMBOLS.contains(&quote.symbol.as_str())
            || !seen.insert(&quote.symbol)
            || !price.is_positive()
            || scale > 4
            || i128::from(price.digits()) - i128::from(scale) > 8
        {
            return Err("fixture must contain one valid price per symbol".into());
        }
    }

    let fetched_at = Utc::now();
    let mut tx = db.begin().await?;
    for quote in batch.quotes {
        sqlx::query(
            "INSERT INTO quote_samples(fetched_at,cycle,sample_index,market_time,symbol,price)
                     VALUES ($1,$2,$3,$4,$5,$6::text::numeric)",
        )
        .bind(fetched_at)
        .bind(batch.cycle)
        .bind(batch.sample_index)
        .bind(&batch.market_time)
        .bind(quote.symbol)
        .bind(quote.price.to_string())
        .execute(&mut *tx)
        .await?;
    }
    tx.commit().await?;
    Ok(())
}
