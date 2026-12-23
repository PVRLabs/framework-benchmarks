package pvrlabs.marketreplay;

import io.vertx.core.Future;

import java.math.BigDecimal;
import java.util.List;
import java.util.Set;

class PortfolioService {
    private static final Set<String> SUPPORTED_SYMBOLS = Set.of("AAPL", "GOOG", "NVDA");
    private static final BigDecimal QUANTITY_LIMIT = new BigDecimal("10000000000000");
    private final PortfolioRepository repository;

    PortfolioService(PortfolioRepository repository) {
        this.repository = repository;
    }

    Future<Portfolio> portfolio(long userId) {
        var exists = repository.userExists(userId);
        var prices = repository.findHoldingsWithLatestPrices(userId);
        return exists.compose(found -> {
            if (!found) return Future.failedFuture(new UserNotFoundException());
            return prices.map(priced -> {
                List<Holding> holdings = priced.stream().map(this::valueHolding).toList();
                BigDecimal total =
                        holdings.stream().map(Holding::value).reduce(BigDecimal.ZERO, BigDecimal::add);
                return new Portfolio(userId, holdings, total);
            });
        });
    }

    Future<Void> setQuantity(long userId, String symbol, BigDecimal quantity) {
        validateHolding(symbol, quantity);
        return repository.setQuantity(userId, symbol, quantity);
    }

    private void validateHolding(String symbol, BigDecimal quantity) {
        if (symbol == null
                || !SUPPORTED_SYMBOLS.contains(symbol)
                || quantity == null
                || quantity.signum() < 0
                || quantity.stripTrailingZeros().scale() > 6
                || quantity.compareTo(QUANTITY_LIMIT) >= 0) {
            throw new InvalidHoldingException();
        }
    }

    private Holding valueHolding(PricedHolding holding) {
        if (holding.price() == null) {
            throw new MarketPricesUnavailableException();
        }
        return new Holding(
                holding.symbol(),
                holding.quantity(),
                holding.price(),
                holding.quantity().multiply(holding.price()));
    }
}
