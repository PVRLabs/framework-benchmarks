package pvrlabs.marketreplay;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import io.vertx.core.Future;
import io.vertx.core.Vertx;
import io.vertx.core.buffer.Buffer;
import io.vertx.ext.web.Router;
import io.vertx.ext.web.RoutingContext;
import io.vertx.ext.web.handler.BodyHandler;
import io.vertx.pgclient.PgBuilder;
import io.vertx.pgclient.PgConnectOptions;
import io.vertx.sqlclient.Pool;
import io.vertx.sqlclient.PoolOptions;

import java.io.IOException;
import java.math.BigDecimal;
import java.util.Map;

public final class PortfolioApplication {
    static final ObjectMapper JSON = new ObjectMapper().registerModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);
    private static final System.Logger LOG = System.getLogger(PortfolioApplication.class.getName());

    public static void main(String[] args) throws IOException {
        String url = env("MARKET_DB_URL", "jdbc:postgresql://127.0.0.1:15432/fb_baseline");
        var connect = PgConnectOptions.fromUri(url.startsWith("jdbc:") ? url.substring(5) : url)
                .setUser(env("MARKET_DB_USER", "fb_baseline"))
                .setPassword(env("MARKET_DB_PASSWORD", "fb_baseline"))
                .setCachePreparedStatements(true);
        int port = Integer.parseInt(env("SERVER_PORT", "8080"));
        int users = Integer.parseInt(env("PORTFOLIO_SEED_USERS", "1000"));
        int poolSize = Integer.parseInt(env("POOL_MAX_SIZE", "4"));
        if (poolSize < 3) throw new IllegalArgumentException("Three database connections required");
        var vertx = Vertx.vertx(new io.vertx.core.VertxOptions().setEventLoopPoolSize(1));
        try {
            var pool = PgBuilder.pool().using(vertx).connectingTo(connect)
                    .with(new PoolOptions().setMaxSize(2)).build();
            var reads = PgBuilder.client().using(vertx).connectingTo(connect)
                    .with(new PoolOptions().setMaxSize(1)).build();
            var quotes = new QuoteRepository(pool, reads);
            var poller = new QuotePoller(vertx, quotes, env("MARKET_FIXTURE_URL", "http://127.0.0.1:8090/quotes"),
                    Long.parseLong(env("MARKET_POLL_INTERVAL_MS", "60000")),
                    Long.parseLong(env("MARKET_POLL_INITIAL_DELAY_MS", "0")),
                    Boolean.parseBoolean(env("MARKET_POLL_ENABLED", "true")));
            var router = routes(vertx, pool, new PortfolioService(new PortfolioRepository(pool, reads)), quotes);
            // Only the launcher waits. Schema creation and all serving use asynchronous I/O.
            PortfolioInitializer.initialize(pool, users)
                    .compose(ignored -> vertx.createHttpServer().requestHandler(router).listen(port, "127.0.0.1"))
                    .toCompletionStage().toCompletableFuture().join();
            Runtime.getRuntime().addShutdownHook(new Thread(
                    () -> vertx.close().toCompletionStage().toCompletableFuture().join(), "portfolio-shutdown"));
            poller.start();
        } catch (IOException | RuntimeException failure) {
            vertx.close().toCompletionStage().toCompletableFuture().join();
            throw failure;
        }
    }

    private static Router routes(Vertx vertx, Pool pool, PortfolioService portfolios, QuoteRepository quotes) {
        var router = Router.router(vertx);
        Monitoring.install(router);
        router.get("/healthz").handler(ctx -> health(ctx, pool.query("SELECT 1").execute().map(true)));
        router.get("/readyz").handler(ctx -> health(ctx, pool.query("""
                SELECT EXISTS (SELECT 1 FROM portfolio_seed WHERE id=1)
                   AND (SELECT COUNT(DISTINCT symbol) FROM quote_samples
                        WHERE symbol IN ('AAPL','GOOG','NVDA')) = 3
                """).execute().map(rows -> rows.iterator().next().getBoolean(0))));
        router.get("/users/:id/portfolio").handler(ctx -> respond(ctx, portfolios.portfolio(userId(ctx))));
        router.get("/users/:id/valuation").handler(ctx -> {
            long id = userId(ctx);
            respond(ctx, portfolios.portfolio(id).map(portfolio -> new Valuation(id, portfolio.totalValue())));
        });
        router.put("/users/:id/holdings/:symbol").handler(BodyHandler.create().setHandleFileUploads(false))
                .handler(ctx -> {
                    QuantityRequest input;
                    try {
                        var body = ctx.body().buffer();
                        input = body == null ? null : JSON.readValue(body.getBytes(), QuantityRequest.class);
                    } catch (IOException failure) {
                        throw new InvalidHoldingException();
                    }
                    portfolios.setQuantity(userId(ctx), ctx.pathParam("symbol"),
                                    input == null ? null : input.quantity())
                            .onSuccess(ignored -> ctx.response().setStatusCode(204).end()).onFailure(ctx::fail);
                });
        router.get("/api/quotes/latest").handler(ctx -> respond(ctx, quotes.latest()));
        router.get("/api/quotes/history").handler(ctx -> respond(ctx, quotes.history()));
        router.route().failureHandler(PortfolioApplication::failure);
        return router;
    }

    private static long userId(RoutingContext ctx) {
        return Long.parseLong(ctx.pathParam("id"));
    }

    private static void respond(RoutingContext ctx, Future<?> result) {
        result.onSuccess(value -> json(ctx, 200, value)).onFailure(ctx::fail);
    }

    private static void health(RoutingContext ctx, Future<Boolean> result) {
        result.otherwise(false).onSuccess(up ->
                json(ctx, up ? 200 : 503, Map.of("status", up ? "UP" : "DOWN")));
    }

    private static void failure(RoutingContext ctx) {
        Throwable failure = ctx.failure();
        switch (failure) {
            case InvalidHoldingException ignored -> json(ctx, 400, Map.of("error", "invalid_holding"));
            case UserNotFoundException ignored -> json(ctx, 404, Map.of("error", "user_not_found"));
            case MarketPricesUnavailableException ignored -> json(ctx, 503, Map.of("error", "market_prices_unavailable"));
            case NumberFormatException ignored -> json(ctx, 400, Map.of("error", "invalid_user_id"));
            case null -> ctx.response().setStatusCode(ctx.statusCode()).end();
            default -> {
                LOG.log(System.Logger.Level.ERROR, "Portfolio request failed", failure);
                ctx.response().setStatusCode(500).end();
            }
        }
    }

    private static void json(RoutingContext ctx, int status, Object value) {
        try {
            var body = Buffer.buffer(JSON.writeValueAsBytes(value));
            ctx.response().setStatusCode(status).putHeader("content-type", "application/json").end(body);
        } catch (JsonProcessingException failure) {
            ctx.fail(failure);
        }
    }

    private static String env(String name, String fallback) {
        return System.getenv().getOrDefault(name, fallback);
    }

    public record QuantityRequest(BigDecimal quantity) {}
}
