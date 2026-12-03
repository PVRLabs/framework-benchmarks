package pvrlabs.marketreplay;

import io.helidon.data.jdbc.JdbcClient;

import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;

final class PortfolioRepository {
    private final JdbcClient jdbc;

    PortfolioRepository(JdbcClient jdbc) {
        this.jdbc = jdbc;
    }

    boolean userExists(long userId) {
        return jdbc.create("SELECT id FROM users WHERE id=?")
                .bind(1, userId).map(Long.class).optional().isPresent();
    }

    boolean lockUser(long userId) {
        return jdbc.create("SELECT id FROM users WHERE id=? FOR UPDATE")
                .bind(1, userId).map(Long.class).optional().isPresent();
    }

    List<PricedHolding> findHoldingsWithLatestPrices(long userId) {
        return jdbc.create("""
                SELECT h.symbol, h.quantity, q.price FROM portfolio_holdings h
                LEFT JOIN quote_samples q ON q.id=(SELECT MAX(s.id) FROM quote_samples s WHERE s.symbol=h.symbol)
                WHERE h.user_id=? ORDER BY h.symbol
                """)
                .bind(1, userId)
                .map(row -> new PricedHolding(row.get("symbol", String.class),
                        row.get("quantity", BigDecimal.class),
                        row.optional("price", BigDecimal.class).orElse(null)))
                .list();
    }

    void saveHolding(long userId, String symbol, BigDecimal quantity) {
        long updated = jdbc.create("UPDATE portfolio_holdings SET quantity=? WHERE user_id=? AND symbol=?")
                .bind(1, quantity).bind(2, userId).bind(3, symbol).execute();
        if (updated == 0) insertHolding(userId, symbol, quantity);
    }

    void deleteHolding(long userId, String symbol) {
        jdbc.create("DELETE FROM portfolio_holdings WHERE user_id=? AND symbol=?")
                .bind(1, userId).bind(2, symbol).execute();
    }

    void insertHolding(long userId, String symbol, BigDecimal quantity) {
        jdbc.create("INSERT INTO portfolio_holdings(user_id,symbol,quantity) VALUES (?,?,?)")
                .bind(1, userId).bind(2, symbol).bind(3, quantity).execute();
    }

    Optional<Integer> findSeedUserCount() {
        return jdbc.create("SELECT user_count FROM portfolio_seed WHERE id=1")
                .map(Integer.class).optional();
    }
}
