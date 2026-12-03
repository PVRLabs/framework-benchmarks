package pvrlabs.marketreplay;

import io.helidon.data.jdbc.JdbcClient;
import io.helidon.transaction.Tx;

import java.math.BigDecimal;
import java.time.Instant;
import java.sql.Timestamp;
import java.util.List;

final class QuoteRepository {
    private static final String COLUMNS =
            "id, fetched_at, cycle, sample_index, market_time, symbol, price";
    private final JdbcClient jdbc;

    QuoteRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    void insert(Instant fetchedAt, QuoteBatch batch) {
        Tx.transaction(() -> {
            for (FixtureQuote quote : batch.quotes()) {
                jdbc.create("""
                        INSERT INTO quote_samples(fetched_at,cycle,sample_index,market_time,symbol,price)
                        VALUES (?,?,?,?,?,?)
                        """)
                        .bind(1, Timestamp.from(fetchedAt))
                        .bind(2, batch.cycle()).bind(3, batch.sampleIndex())
                        .bind(4, batch.marketTime()).bind(5, quote.symbol()).bind(6, quote.price())
                        .execute();
            }
            return null;
        });
    }

    List<QuoteObservation> latest() {
        return jdbc.create("SELECT " + COLUMNS + " FROM quote_samples WHERE id IN "
                + "(SELECT MAX(id) FROM quote_samples GROUP BY symbol) ORDER BY symbol")
                .map(QuoteRepository::observation).list();
    }

    List<QuoteObservation> history() {
        return jdbc.create("SELECT " + COLUMNS + " FROM (SELECT " + COLUMNS
                + ", ROW_NUMBER() OVER (PARTITION BY symbol ORDER BY id DESC) AS position "
                + "FROM quote_samples) recent WHERE position <= 390 ORDER BY id")
                .map(QuoteRepository::observation).list();
    }

    private static QuoteObservation observation(JdbcClient.Row row) {
        return new QuoteObservation(row.get("id", Long.class),
                row.get("fetched_at", Timestamp.class).toInstant(),
                row.get("cycle", Integer.class), row.get("sample_index", Integer.class),
                row.get("market_time", String.class), row.get("symbol", String.class),
                row.get("price", BigDecimal.class));
    }

    boolean hasMarketPrices() {
        return jdbc.create("""
                SELECT COUNT(DISTINCT symbol) FROM quote_samples WHERE symbol IN ('AAPL','GOOG','NVDA')
                """).map(Long.class).one() == 3;
    }
}
