package pvrlabs.marketreplay;

import io.vertx.core.Future;
import io.vertx.sqlclient.Pool;
import io.vertx.sqlclient.SqlClient;
import io.vertx.sqlclient.Row;
import io.vertx.sqlclient.RowSet;
import io.vertx.sqlclient.Tuple;

import java.time.Instant;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.List;

final class QuoteRepository {
    private static final String COLUMNS = "id, fetched_at, cycle, sample_index, market_time, symbol, price";
    private final Pool pool;
    private final SqlClient reads;

    QuoteRepository(Pool pool, SqlClient reads) {
        this.reads = reads;
        this.pool = pool;
    }

    Future<Void> insert(Instant fetchedAt, QuoteBatch batch) {
        return pool.withTransaction(connection -> {
            var insert = connection.preparedQuery("""
                    INSERT INTO quote_samples(fetched_at,cycle,sample_index,market_time,symbol,price)
                    VALUES ($1,$2,$3,$4,$5,$6)
                    """);
            Future<Void> pending = Future.succeededFuture();
            for (FixtureQuote quote : batch.quotes()) {
                pending = pending.compose(ignored -> insert.execute(Tuple.of(fetchedAt.atOffset(ZoneOffset.UTC),
                        batch.cycle(), batch.sampleIndex(), batch.marketTime(), quote.symbol(), quote.price()))
                        .mapEmpty());
            }
            return pending;
        });
    }

    Future<List<QuoteObservation>> latest() {
        return reads.preparedQuery("SELECT " + COLUMNS + " FROM quote_samples WHERE id IN "
                + "(SELECT MAX(id) FROM quote_samples GROUP BY symbol) ORDER BY symbol")
                .execute().map(QuoteRepository::observations);
    }

    Future<List<QuoteObservation>> history() {
        return reads.preparedQuery("SELECT " + COLUMNS + " FROM (SELECT " + COLUMNS
                + ", ROW_NUMBER() OVER (PARTITION BY symbol ORDER BY id DESC) AS position "
                + "FROM quote_samples) recent WHERE position <= 390 ORDER BY id")
                .execute().map(QuoteRepository::observations);
    }

    private static List<QuoteObservation> observations(RowSet<Row> rows) {
        List<QuoteObservation> result = new ArrayList<>(rows.size());
        for (Row row : rows) {
            result.add(new QuoteObservation(row.getLong("id"), row.getOffsetDateTime("fetched_at").toInstant(),
                    row.getInteger("cycle"), row.getInteger("sample_index"), row.getString("market_time"),
                    row.getString("symbol"), row.getBigDecimal("price")));
        }
        return result;
    }
}
