package pvrlabs.marketreplay;

import io.vertx.core.Future;
import io.vertx.sqlclient.Pool;
import io.vertx.sqlclient.Tuple;

import java.io.IOException;
import java.nio.charset.StandardCharsets;

final class PortfolioInitializer {
    static Future<Void> initialize(Pool pool, int users) throws IOException {
        if (users < 1 || users > 1000000) {
            throw new IllegalArgumentException("seed-users must be 1..1000000");
        }
        String schema;
        try (var input = PortfolioInitializer.class.getResourceAsStream("/schema-postgres.sql")) {
            schema = new String(input.readAllBytes(), StandardCharsets.UTF_8);
        }
        return pool.query(schema).execute().compose(ignored -> pool.withTransaction(connection ->
                connection.preparedQuery("SELECT user_count FROM portfolio_seed WHERE id=1")
                        .execute().compose(prior -> {
                            if (prior.size() != 0) {
                                if (prior.iterator().next().getInteger(0) != users) {
                                    return Future.failedFuture("Seed count changed; reset database explicitly");
                                }
                                return Future.succeededFuture();
                            }
                            var count = Tuple.of(users);
                            return connection.preparedQuery("INSERT INTO portfolio_seed VALUES (1,$1)")
                                    .execute(count)
                                    .compose(result -> connection.preparedQuery("""
                                            INSERT INTO users
                                            SELECT id, 'User ' || id FROM generate_series(1,$1::integer) AS seed(id)
                                            """).execute(count))
                                    .compose(result -> connection.preparedQuery("""
                                            INSERT INTO portfolio_holdings(user_id,symbol,quantity)
                                            SELECT id, symbol, 1 + (id * 7 + ordinal * 11) % 100
                                            FROM generate_series(1,$1::integer) AS seed(id)
                                            CROSS JOIN (VALUES ('AAPL',0),('GOOG',1),('NVDA',2)) AS symbols(symbol,ordinal)
                                            """).execute(count)).mapEmpty();
                        })));
    }
}
