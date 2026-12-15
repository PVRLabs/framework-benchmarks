package pvrlabs.marketreplay;

import io.helidon.data.jdbc.JdbcClient;
import io.helidon.transaction.Tx;

import java.io.IOException;
import java.math.BigDecimal;
import java.nio.charset.StandardCharsets;
import java.util.List;

final class PortfolioInitializer {
    static void initialize(JdbcClient jdbc, PortfolioRepository portfolios, int users) throws IOException {
        if (users < 1 || users > 1000000) {
            throw new IllegalArgumentException("seed-users must be 1..1000000");
        }
        // The fixed schema contains only plain DDL with semicolon terminators.
        try (var input = PortfolioInitializer.class.getResourceAsStream("/schema-postgres.sql")) {
            String schema = new String(input.readAllBytes(), StandardCharsets.UTF_8);
            for (String statement : schema.split(";")) {
                if (!statement.isBlank()) jdbc.create(statement).execute();
            }
        }
        Tx.transaction(() -> {
            var prior = portfolios.findSeedUserCount();
            if (prior.isPresent()) {
                if (prior.get() != users) {
                    throw new IllegalStateException("Seed count changed; reset database explicitly");
                }
                return null;
            }
            jdbc.create("INSERT INTO portfolio_seed VALUES (1,?)").bind(1, users).execute();
            for (long id = 1; id <= users; id++) {
                jdbc.create("INSERT INTO users VALUES (?,?)").bind(1, id).bind(2, "User " + id).execute();
                int ordinal = 0;
                for (String symbol : List.of("AAPL", "GOOG", "NVDA")) {
                    portfolios.insertHolding(id, symbol,
                            BigDecimal.valueOf(1 + (id * 7 + ordinal++ * 11) % 100));
                }
            }
            return null;
        });
    }
}
