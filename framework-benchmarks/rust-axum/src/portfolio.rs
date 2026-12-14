use std::str::FromStr;

use axum::{
    Json,
    body::{Body, to_bytes},
    extract::{Path, State},
    http::StatusCode,
};
use bigdecimal::{BigDecimal, Signed, Zero};
use serde::{Deserialize, Serialize};
use serde_json::{Number, Value, json};
use sqlx::PgPool;

use crate::{ApiError, Failure, SYMBOLS, number};

const SCHEMA: &str =
    include_str!("../../../market-replay-portfolio/app/src/main/resources/schema-postgres.sql");
const INVALID_HOLDING: ApiError = ApiError(StatusCode::BAD_REQUEST, "invalid_holding");

pub async fn initialize(db: &PgPool, users: i32) -> Result<(), Failure> {
    if !(1..=1_000_000).contains(&users) {
        return Err("seed-users must be 1..1000000".into());
    }
    let mut tx = db.begin().await?;
    sqlx::raw_sql(SCHEMA).execute(&mut *tx).await?;
    let prior: Option<i32> = sqlx::query_scalar("SELECT user_count FROM portfolio_seed WHERE id=1")
        .fetch_optional(&mut *tx)
        .await?;
    if let Some(prior) = prior {
        if prior != users {
            return Err("seed count changed; reset database explicitly".into());
        }
    } else {
        sqlx::query("INSERT INTO portfolio_seed VALUES (1,$1)")
            .bind(users)
            .execute(&mut *tx)
            .await?;
        for id in 1..=users {
            sqlx::query("INSERT INTO users VALUES ($1,$2)")
                .bind(i64::from(id))
                .bind(format!("User {id}"))
                .execute(&mut *tx)
                .await?;
            for (ordinal, symbol) in SYMBOLS.iter().enumerate() {
                sqlx::query("INSERT INTO portfolio_holdings VALUES ($1,$2,$3::int)")
                    .bind(i64::from(id))
                    .bind(*symbol)
                    .bind(1 + (id * 7 + ordinal as i32 * 11) % 100)
                    .execute(&mut *tx)
                    .await?;
            }
        }
    }
    tx.commit().await?;
    Ok(())
}

fn user_id(id: &str) -> Result<i64, ApiError> {
    id.parse()
        .map_err(|_| ApiError(StatusCode::BAD_REQUEST, "invalid_user_id"))
}

#[derive(Serialize)]
struct Holding {
    symbol: String,
    quantity: Number,
    price: Number,
    value: Number,
}

pub async fn portfolio(
    State(db): State<PgPool>,
    Path(id): Path<String>,
) -> Result<Json<Value>, ApiError> {
    read(&db, user_id(&id)?, true).await
}

pub async fn valuation(
    State(db): State<PgPool>,
    Path(id): Path<String>,
) -> Result<Json<Value>, ApiError> {
    read(&db, user_id(&id)?, false).await
}

async fn read(db: &PgPool, id: i64, include_holdings: bool) -> Result<Json<Value>, ApiError> {
    sqlx::query_scalar::<_, i64>("SELECT id FROM users WHERE id=$1")
        .bind(id)
        .fetch_one(db)
        .await?;
    let rows: Vec<(String, String, Option<String>)> = sqlx::query_as(
        "SELECT h.symbol, h.quantity::text, q.price::text FROM portfolio_holdings h
         LEFT JOIN quote_samples q ON q.id=(SELECT MAX(s.id) FROM quote_samples s WHERE s.symbol=h.symbol)
         WHERE h.user_id=$1 ORDER BY h.symbol",
    ).bind(id).fetch_all(db).await?;
    let mut holdings = Vec::with_capacity(rows.len());
    let mut total = BigDecimal::zero();
    for (symbol, quantity, price) in rows {
        let price = price.ok_or(ApiError(
            StatusCode::SERVICE_UNAVAILABLE,
            "market_prices_unavailable",
        ))?;
        let value = BigDecimal::from_str(&quantity).map_err(ApiError::internal)?
            * BigDecimal::from_str(&price).map_err(ApiError::internal)?;
        total += &value;
        holdings.push(Holding {
            symbol,
            quantity: number(&quantity)?,
            price: number(&price)?,
            value: number(&value.to_plain_string())?,
        });
    }
    let mut result = json!({"userId": id, "totalValue": number(&total.to_plain_string())?});
    if include_holdings {
        result["holdings"] = json!(holdings);
    }
    Ok(Json(result))
}

#[derive(Deserialize)]
struct EditInput {
    quantity: Value,
}

fn parse_quantity(input: Value) -> Option<BigDecimal> {
    let text = match input {
        Value::String(text) => text,
        Value::Number(value) => value.to_string(),
        _ => return None,
    };
    let quantity = BigDecimal::from_str(&text).ok()?;
    if quantity.is_zero() {
        return Some(BigDecimal::zero());
    }
    // Check magnitude before expanding an exponent into a plain decimal.
    let digits = i128::from(quantity.digits());
    let (_, scale) = quantity.as_bigint_and_exponent();
    let integer_digits = digits - i128::from(scale);
    if quantity.is_negative() || !(-5..=13).contains(&integer_digits) {
        return None;
    }
    let quantity = quantity.normalized();
    let (_, scale) = quantity.as_bigint_and_exponent();
    (scale <= 6).then_some(quantity)
}

pub async fn edit(
    State(db): State<PgPool>,
    Path((id, symbol)): Path<(String, String)>,
    body: Body,
) -> Result<StatusCode, ApiError> {
    let id = user_id(&id)?;
    let bytes = to_bytes(body, 1 << 20).await.map_err(|_| INVALID_HOLDING)?;
    let input: EditInput = serde_json::from_slice(&bytes).map_err(|_| INVALID_HOLDING)?;
    let quantity = parse_quantity(input.quantity).ok_or(INVALID_HOLDING)?;
    if !SYMBOLS.contains(&symbol.as_str()) {
        return Err(INVALID_HOLDING);
    }

    let mut tx = db.begin().await?;
    sqlx::query_scalar::<_, i64>("SELECT id FROM users WHERE id=$1 FOR UPDATE")
        .bind(id)
        .fetch_one(&mut *tx)
        .await?;
    if quantity.is_zero() {
        sqlx::query("DELETE FROM portfolio_holdings WHERE user_id=$1 AND symbol=$2")
            .bind(id)
            .bind(&symbol)
            .execute(&mut *tx)
            .await?;
    } else {
        let quantity = quantity.to_plain_string();
        let updated = sqlx::query(
            "UPDATE portfolio_holdings SET quantity=$1::text::numeric WHERE user_id=$2 AND symbol=$3",
        ).bind(&quantity).bind(id).bind(&symbol).execute(&mut *tx).await?;
        if updated.rows_affected() == 0 {
            sqlx::query("INSERT INTO portfolio_holdings VALUES ($1,$2,$3::text::numeric)")
                .bind(id)
                .bind(symbol)
                .bind(quantity)
                .execute(&mut *tx)
                .await?;
        }
    }
    tx.commit().await?;
    Ok(StatusCode::NO_CONTENT)
}
