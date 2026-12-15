package main

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"log"
	"net"
	"net/http"
	"os"
	"os/signal"
	"strconv"
	"strings"
	"syscall"
	"time"

	_ "embed"
	"github.com/jackc/pgx/v5"
	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/shopspring/decimal"
)

//go:embed schema-postgres.sql
var schema string

var symbols = []string{"AAPL", "GOOG", "NVDA"}

type application struct {
	db *pgxpool.Pool
}

func env(key, fallback string) string {
	if value, ok := os.LookupEnv(key); ok {
		return value
	}
	return fallback
}

func setting(key, fallback string) int {
	value, err := strconv.Atoi(env(key, fallback))
	if err != nil {
		log.Fatalf("%s: %v", key, err)
	}
	return value
}

func main() {
	if len(os.Args) == 2 && os.Args[1] == "--build-info" {
		printBuildInfo()
		return
	}
	if err := run(); err != nil {
		log.Fatal(err)
	}
}

func run() error {
	metrics := newStatLiteRecorder(time.Now(), "UP")
	ctx, cancel := signal.NotifyContext(context.Background(), syscall.SIGINT, syscall.SIGTERM)
	defer cancel()

	config, err := pgxpool.ParseConfig(strings.TrimPrefix(env("MARKET_DB_URL",
		"jdbc:postgresql://127.0.0.1:15432/fb_baseline"), "jdbc:"))
	if err != nil {
		return err
	}
	config.ConnConfig.User = env("MARKET_DB_USER", "fb_baseline")
	config.ConnConfig.Password = env("MARKET_DB_PASSWORD", "fb_baseline")
	config.MaxConns = 4
	db, err := pgxpool.NewWithConfig(ctx, config)
	if err != nil {
		return err
	}
	defer db.Close()
	app := application{db: db}
	if err := app.initialize(ctx, setting("PORTFOLIO_SEED_USERS", "1000")); err != nil {
		return err
	}

	enabled := strings.EqualFold(env("MARKET_POLL_ENABLED", "true"), "true")
	interval := setting("MARKET_POLL_INTERVAL_MS", "60000")
	delay := setting("MARKET_POLL_INITIAL_DELAY_MS", "0")
	if enabled && (interval <= 0 || delay < 0) {
		return errors.New("invalid poll timing")
	}

	mux := app.routes()
	mux.HandleFunc("GET "+statLiteMetricsPath, metrics.metricsHandler)
	server := &http.Server{Addr: ":" + env("SERVER_PORT", "8080"), Handler: metrics.middleware(mux),
		ReadHeaderTimeout: 5 * time.Second}
	listener, err := net.Listen("tcp", server.Addr)
	if err != nil {
		return err
	}
	if enabled {
		stopped := make(chan struct{})
		defer func() {
			cancel()
			<-stopped
		}()
		go func() {
			defer close(stopped)
			app.pollLoop(ctx, env("MARKET_FIXTURE_URL", "http://127.0.0.1:8090/quotes"),
				time.Duration(delay)*time.Millisecond, time.Duration(interval)*time.Millisecond)
		}()
	}
	shutdown := make(chan struct{})
	go func() {
		defer close(shutdown)
		<-ctx.Done()
		deadline, stop := context.WithTimeout(context.Background(), 5*time.Second)
		defer stop()
		if err := server.Shutdown(deadline); err != nil {
			server.Close()
		}
	}()
	err = server.Serve(listener)
	cancel()
	<-shutdown
	if errors.Is(err, http.ErrServerClosed) {
		return nil
	}
	return err
}

func (a application) initialize(ctx context.Context, users int) error {
	if users < 1 || users > 1000000 {
		return errors.New("seed-users must be 1..1000000")
	}
	return pgx.BeginFunc(ctx, a.db, func(tx pgx.Tx) error {
		if _, err := tx.Exec(ctx, schema); err != nil {
			return err
		}
		var prior int
		err := tx.QueryRow(ctx, "SELECT user_count FROM portfolio_seed WHERE id=1").Scan(&prior)
		if err == nil {
			if prior != users {
				return errors.New("seed count changed; reset database explicitly")
			}
			return nil
		}
		if !errors.Is(err, pgx.ErrNoRows) {
			return err
		}
		if _, err := tx.Exec(ctx, "INSERT INTO portfolio_seed VALUES (1,$1)", users); err != nil {
			return err
		}
		for id := 1; id <= users; id++ {
			if _, err := tx.Exec(ctx, "INSERT INTO users VALUES ($1,$2)", id, fmt.Sprintf("User %d", id)); err != nil {
				return err
			}
			for ordinal, symbol := range symbols {
				if _, err := tx.Exec(ctx, "INSERT INTO portfolio_holdings VALUES ($1,$2,$3::int)",
					id, symbol, 1+(id*7+ordinal*11)%100); err != nil {
					return err
				}
			}
		}
		return nil
	})
}

func writeJSON(w http.ResponseWriter, status int, value any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	if err := json.NewEncoder(w).Encode(value); err != nil {
		log.Print(err)
	}
}

func writeError(w http.ResponseWriter, status int, code string) {
	writeJSON(w, status, map[string]string{"error": code})
}

func internalError(w http.ResponseWriter, err error) {
	log.Print(err)
	writeError(w, 500, "internal_error")
}

func (a application) routes() *http.ServeMux {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, r *http.Request) {
		ctx, cancel := context.WithTimeout(r.Context(), 2*time.Second)
		defer cancel()
		statusResponse(w, a.db.Ping(ctx) == nil)
	})
	mux.HandleFunc("GET /readyz", func(w http.ResponseWriter, r *http.Request) {
		var ready bool
		err := a.db.QueryRow(r.Context(), `SELECT EXISTS(SELECT 1 FROM portfolio_seed WHERE id=1)
   AND (SELECT count(DISTINCT symbol) FROM quote_samples WHERE symbol IN ('AAPL','GOOG','NVDA'))=3`).Scan(&ready)
		statusResponse(w, err == nil && ready)
	})
	mux.HandleFunc("GET /users/{id}/portfolio", a.readPortfolio)
	mux.HandleFunc("GET /users/{id}/valuation", a.readPortfolio)
	mux.HandleFunc("PUT /users/{id}/holdings/{symbol}", a.editHolding)
	mux.HandleFunc("GET /api/quotes/latest", a.readQuotes)
	mux.HandleFunc("GET /api/quotes/history", a.readQuotes)
	return mux
}

func statusResponse(w http.ResponseWriter, ready bool) {
	if ready {
		writeJSON(w, 200, map[string]string{"status": "UP"})
	} else {
		writeJSON(w, 503, map[string]string{"status": "DOWN"})
	}
}

type holding struct {
	Symbol   string      `json:"symbol"`
	Quantity json.Number `json:"quantity"`
	Price    json.Number `json:"price"`
	Value    json.Number `json:"value"`
}

func (a application) readPortfolio(w http.ResponseWriter, r *http.Request) {
	id, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil {
		writeError(w, 400, "invalid_user_id")
		return
	}
	ctx := r.Context()
	var found int64
	err = a.db.QueryRow(ctx, "SELECT id FROM users WHERE id=$1", id).Scan(&found)
	if errors.Is(err, pgx.ErrNoRows) {
		writeError(w, 404, "user_not_found")
		return
	}
	if err != nil {
		internalError(w, err)
		return
	}
	rows, err := a.db.Query(ctx, `SELECT h.symbol, h.quantity::text, q.price::text FROM portfolio_holdings h
  LEFT JOIN quote_samples q ON q.id=(SELECT MAX(s.id) FROM quote_samples s WHERE s.symbol=h.symbol)
  WHERE h.user_id=$1 ORDER BY h.symbol`, id)
	if err != nil {
		internalError(w, err)
		return
	}
	defer rows.Close()
	holdings := make([]holding, 0, 3)
	total := decimal.Zero
	for rows.Next() {
		var h holding
		var quantity string
		var price *string
		if err := rows.Scan(&h.Symbol, &quantity, &price); err != nil {
			internalError(w, err)
			return
		}
		if price == nil {
			writeError(w, 503, "market_prices_unavailable")
			return
		}
		value := decimal.RequireFromString(quantity).Mul(decimal.RequireFromString(*price))
		total = total.Add(value)
		h.Quantity, h.Price, h.Value = json.Number(quantity), json.Number(*price), json.Number(value.String())
		holdings = append(holdings, h)
	}
	if err := rows.Err(); err != nil {
		internalError(w, err)
		return
	}
	result := map[string]any{"userId": id, "totalValue": json.Number(total.String())}
	if r.Pattern == "GET /users/{id}/portfolio" {
		result["holdings"] = holdings
	}
	writeJSON(w, 200, result)
}

func supported(symbol string) bool {
	return symbol == "AAPL" || symbol == "GOOG" || symbol == "NVDA"
}

var quantityLimit = decimal.New(1, 13)

func (a application) editHolding(w http.ResponseWriter, r *http.Request) {
	id, err := strconv.ParseInt(r.PathValue("id"), 10, 64)
	if err != nil {
		writeError(w, 400, "invalid_user_id")
		return
	}
	symbol := r.PathValue("symbol")
	var input struct {
		Quantity *decimal.Decimal `json:"quantity"`
	}
	decoder := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20))
	if err := decodeJSON(decoder, &input); err != nil || !supported(symbol) || input.Quantity == nil {
		writeError(w, 400, "invalid_holding")
		return
	}
	quantity := *input.Quantity
	if !validQuantity(quantity) {
		writeError(w, 400, "invalid_holding")
		return
	}
	ctx := r.Context()
	err = pgx.BeginFunc(ctx, a.db, func(tx pgx.Tx) error {
		var found int64
		if err := tx.QueryRow(ctx, "SELECT id FROM users WHERE id=$1 FOR UPDATE", id).Scan(&found); err != nil {
			return err
		}
		if quantity.IsZero() {
			_, err := tx.Exec(ctx, "DELETE FROM portfolio_holdings WHERE user_id=$1 AND symbol=$2", id, symbol)
			return err
		}
		tag, err := tx.Exec(ctx, "UPDATE portfolio_holdings SET quantity=$1::text::numeric WHERE user_id=$2 AND symbol=$3",
			quantity.String(), id, symbol)
		if err != nil || tag.RowsAffected() != 0 {
			return err
		}
		_, err = tx.Exec(ctx, "INSERT INTO portfolio_holdings VALUES ($1,$2,$3::text::numeric)", id, symbol, quantity.String())
		return err
	})
	if errors.Is(err, pgx.ErrNoRows) {
		writeError(w, 404, "user_not_found")
	} else if err != nil {
		internalError(w, err)
	} else {
		w.WriteHeader(204)
	}
}

func validQuantity(quantity decimal.Decimal) bool {
	if quantity.IsZero() {
		return true
	}
	if quantity.IsNegative() || int64(quantity.NumDigits())+int64(quantity.Exponent()) > 13 ||
		int64(quantity.NumDigits())+int64(quantity.Exponent()) <= -6 {
		return false
	}
	return quantity.Equal(quantity.Truncate(6)) && quantity.LessThan(quantityLimit)
}
