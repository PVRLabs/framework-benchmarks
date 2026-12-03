package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"log"
	"net"
	"net/http"
	"runtime/debug"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/shopspring/decimal"
)

func printBuildInfo() {
	if info, ok := debug.ReadBuildInfo(); ok {
		fmt.Print(info)
	}
}

func decodeJSON(decoder *json.Decoder, target any) error {
	if err := decoder.Decode(target); err != nil {
		return err
	}
	if decoder.Decode(new(json.RawMessage)) != io.EOF {
		return errors.New("expected a single JSON value")
	}
	return nil
}

type quote struct {
	Symbol string      `json:"symbol"`
	Price  json.Number `json:"price"`
}

type observation struct {
	ID          int64     `json:"id"`
	FetchedAt   time.Time `json:"fetchedAt"`
	Cycle       int       `json:"cycle"`
	SampleIndex int       `json:"sampleIndex"`
	MarketTime  string    `json:"marketTime"`
	quote
}

func (a application) readQuotes(w http.ResponseWriter, r *http.Request) {
	const columns = "id, fetched_at, cycle, sample_index, market_time, symbol, price"
	query := "SELECT id, fetched_at, cycle, sample_index, market_time, symbol, price::text" + " FROM quote_samples WHERE id IN (SELECT MAX(id) FROM quote_samples GROUP BY symbol) ORDER BY symbol"
	if r.Pattern == "GET /api/quotes/history" {
		query = "SELECT id, fetched_at, cycle, sample_index, market_time, symbol, price::text" + " FROM (SELECT " + columns +
			", ROW_NUMBER() OVER (PARTITION BY symbol ORDER BY id DESC) AS position FROM quote_samples) recent WHERE position <= 390 ORDER BY id"
	}
	rows, err := a.db.Query(r.Context(), query)
	if err != nil {
		internalError(w, err)
		return
	}
	defer rows.Close()
	result := make([]observation, 0)
	for rows.Next() {
		var sample observation
		var price string
		if err := rows.Scan(&sample.ID, &sample.FetchedAt, &sample.Cycle, &sample.SampleIndex,
			&sample.MarketTime, &sample.Symbol, &price); err != nil {
			internalError(w, err)
			return
		}
		sample.Price = json.Number(price)
		sample.FetchedAt = sample.FetchedAt.UTC()
		result = append(result, sample)
	}
	if err := rows.Err(); err != nil {
		internalError(w, err)
		return
	}
	writeJSON(w, 200, result)
}

type fixtureBatch struct {
	Cycle       int     `json:"cycle"`
	SampleIndex int     `json:"sampleIndex"`
	MarketTime  string  `json:"marketTime"`
	Quotes      []quote `json:"quotes"`
}

func (a application) pollLoop(ctx context.Context, url string, delay, interval time.Duration) {
	transport := http.DefaultTransport.(*http.Transport).Clone()
	transport.DialContext = (&net.Dialer{Timeout: 3 * time.Second, KeepAlive: 30 * time.Second}).DialContext
	defer transport.CloseIdleConnections()
	client := &http.Client{Transport: transport, Timeout: 5 * time.Second,
		CheckRedirect: func(*http.Request, []*http.Request) error { return http.ErrUseLastResponse }}
	timer := time.NewTimer(delay)
	defer timer.Stop()
	for {
		select {
		case <-ctx.Done():
			return
		case <-timer.C:
			if err := a.poll(ctx, client, url); err != nil {
				log.Printf("Market quote poll failed: %v", err)
			} else {
				log.Print("Synchronized three market quotes")
			}
			timer.Reset(interval)
		}
	}
}

func (a application) poll(ctx context.Context, client *http.Client, url string) error {
	req, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		return err
	}
	response, err := client.Do(req)
	if err != nil {
		return err
	}
	defer response.Body.Close()
	if response.StatusCode != 200 {
		return fmt.Errorf("fixture returned HTTP %d", response.StatusCode)
	}
	var batch fixtureBatch
	if err := decodeJSON(json.NewDecoder(response.Body), &batch); err != nil {
		return err
	}
	minute := 9*60 + 30 + batch.SampleIndex
	if batch.Cycle < 0 || batch.SampleIndex < 0 || batch.SampleIndex >= 390 ||
		batch.MarketTime != fmt.Sprintf("%02d:%02d", minute/60, minute%60) || len(batch.Quotes) != 3 {
		return errors.New("invalid replay metadata or quote count")
	}
	seen := make(map[string]bool, 3)
	for _, q := range batch.Quotes {
		price, err := decimal.NewFromString(q.Price.String())
		if err != nil || !supported(q.Symbol) || seen[q.Symbol] || !price.IsPositive() ||
			price.Exponent() < -4 || int64(price.NumDigits())+int64(price.Exponent()) > 8 {
			return errors.New("fixture must contain one valid price per symbol")
		}
		seen[q.Symbol] = true
	}
	fetchedAt := time.Now()
	return pgx.BeginFunc(ctx, a.db, func(tx pgx.Tx) error {
		for _, q := range batch.Quotes {
			if _, err := tx.Exec(ctx, `INSERT INTO quote_samples(fetched_at,cycle,sample_index,market_time,symbol,price)
    VALUES ($1,$2,$3,$4,$5,$6::text::numeric)`, fetchedAt, batch.Cycle, batch.SampleIndex, batch.MarketTime,
				q.Symbol, q.Price.String()); err != nil {
				return err
			}
		}
		return nil
	})
}
