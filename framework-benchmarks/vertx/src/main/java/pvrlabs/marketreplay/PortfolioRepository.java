package pvrlabs.marketreplay;

import io.vertx.core.Future;
import io.vertx.sqlclient.Pool;
import io.vertx.sqlclient.SqlClient;
import io.vertx.sqlclient.Tuple;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;

final class PortfolioRepository {
    private final Pool pool;
    private final SqlClient reads;

    PortfolioRepository(Pool pool, SqlClient reads) {
        this.reads = reads;
        this.pool = pool;
    }

    Future<Boolean> userExists(long id) {
        return reads.preparedQuery("SELECT id FROM users WHERE id=$1").execute(Tuple.of(id))
                .map(rows -> rows.size() != 0);
    }

    Future<List<PricedHolding>> findHoldingsWithLatestPrices(long id) {
        return reads.preparedQuery("""
                SELECT h.symbol, h.quantity, q.price FROM portfolio_holdings h
                LEFT JOIN quote_samples q ON q.id=(SELECT MAX(s.id) FROM quote_samples s WHERE s.symbol=h.symbol)
                WHERE h.user_id=$1 ORDER BY h.symbol
                """).execute(Tuple.of(id)).map(rows -> {
                    List<PricedHolding> holdings = new ArrayList<>(rows.size());
                    for (var row : rows) {
                        holdings.add(new PricedHolding(row.getString("symbol"),
                                row.getBigDecimal("quantity"), row.getBigDecimal("price")));
                    }
                    return holdings;
                });
    }

    Future<Void> setQuantity(long id, String symbol, BigDecimal quantity) {
        // Hold the user lock through commit, including edits to absent holdings.
        return pool.withTransaction(connection ->
                connection.preparedQuery("SELECT id FROM users WHERE id=$1 FOR UPDATE")
                        .execute(Tuple.of(id)).compose(users -> {
                            if (users.size() == 0) return Future.failedFuture(new UserNotFoundException());
                            if (quantity.signum() == 0) {
                                return connection.preparedQuery(
                                        "DELETE FROM portfolio_holdings WHERE user_id=$1 AND symbol=$2")
                                        .execute(Tuple.of(id, symbol)).mapEmpty();
                            }
                            var values = Tuple.of(id, symbol, quantity);
                            return connection.preparedQuery(
                                    "UPDATE portfolio_holdings SET quantity=$3 WHERE user_id=$1 AND symbol=$2")
                                    .execute(values).compose(updated -> updated.rowCount() == 0
                                            ? connection.preparedQuery("""
                                                    INSERT INTO portfolio_holdings(user_id,symbol,quantity)
                                                    VALUES ($1,$2,$3)
                                                    """).execute(values).mapEmpty()
                                            : Future.succeededFuture());
                        }));
    }
}
