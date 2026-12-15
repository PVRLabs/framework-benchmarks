package pvrlabs.marketreplay;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.SerializationFeature;
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;
import io.helidon.config.Config;
import io.helidon.config.ConfigSources;
import io.helidon.data.jdbc.JdbcClient;
import io.helidon.http.HeaderNames;
import io.helidon.metrics.api.MeterRegistry;
import io.helidon.service.registry.Services;
import io.helidon.webserver.WebServer;
import io.helidon.webserver.http.HttpRouting;
import io.helidon.webserver.http.ServerResponse;
import io.micrometer.core.instrument.composite.CompositeMeterRegistry;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import io.opentelemetry.api.OpenTelemetry;
import io.opentelemetry.exporter.prometheus.PrometheusMetricReader;
import io.opentelemetry.sdk.OpenTelemetrySdk;
import io.opentelemetry.sdk.metrics.SdkMeterProvider;

import java.io.IOException;
import java.io.UncheckedIOException;
import java.math.BigDecimal;
import java.net.URI;
import java.util.Map;

public final class PortfolioApplication {
    private static final ObjectMapper JSON = new ObjectMapper().registerModule(new JavaTimeModule())
            .disable(SerializationFeature.WRITE_DATES_AS_TIMESTAMPS);

    static String env(String name, String fallback) {
        return System.getenv().getOrDefault(name, fallback);
    }

    public static void main(String[] args) throws IOException {
        String pool = "data.sources.sql.0.provider.hikari.";
        Config config = Config.create(
                ConfigSources.create(Map.of(
                        pool + "url", env("MARKET_DB_URL", "jdbc:postgresql://127.0.0.1:15432/fb_baseline"),
                        pool + "username", env("MARKET_DB_USER", "fb_baseline"),
                        pool + "password", env("MARKET_DB_PASSWORD", "fb_baseline"))),
                ConfigSources.classpath("application.properties"));
        Services.set(Config.class, config);
        var jdbc = Services.get(JdbcClient.class);
        var repository = new PortfolioRepository(jdbc);
        PortfolioInitializer.initialize(jdbc, repository, Integer.parseInt(env("PORTFOLIO_SEED_USERS", "1000")));
        var portfolios = new PortfolioService(repository);
        var quotes = new QuoteRepository(jdbc);
        var readiness = new ReadinessService(repository, quotes);
        var scheduler = new QuotePollScheduler(
                new QuoteSyncService(new QuoteClient(
                        URI.create(env("MARKET_FIXTURE_URL", "http://127.0.0.1:8090/quotes")), JSON), quotes),
                Boolean.parseBoolean(env("MARKET_POLL_ENABLED", "true")),
                Long.parseLong(env("MARKET_POLL_INTERVAL_MS", "60000")),
                Long.parseLong(env("MARKET_POLL_INITIAL_DELAY_MS", "0")));

        var routing = HttpRouting.builder()
                .get("/readyz", (req, res) -> health(res, readiness.isReady()))
                .get("/healthz", (req, res) -> health(res, databaseUp(jdbc)))
                .get("/users/{id}/portfolio", (req, res) ->
                        json(res, 200, portfolios.portfolio(Long.parseLong(req.path().pathParameters().get("id")))))
                .get("/users/{id}/valuation", (req, res) -> {
                    long id = Long.parseLong(req.path().pathParameters().get("id"));
                    json(res, 200, new Valuation(id, portfolios.portfolio(id).totalValue()));
                })
                .put("/users/{id}/holdings/{symbol}", (req, res) -> {
                    QuantityRequest input;
                    try {
                        input = JSON.readValue(req.content().as(byte[].class), QuantityRequest.class);
                    } catch (IOException failure) {
                        throw new InvalidHoldingException();
                    }
                    portfolios.setQuantity(Long.parseLong(req.path().pathParameters().get("id")),
                            req.path().pathParameters().get("symbol"), input == null ? null : input.quantity());
                    res.status(204).send();
                })
                .get("/api/quotes/latest", (req, res) -> json(res, 200, quotes.latest()))
                .get("/api/quotes/history", (req, res) -> json(res, 200, quotes.history()))
                .error(InvalidHoldingException.class, (req, res, e) -> error(res, 400, "invalid_holding"))
                .error(UserNotFoundException.class, (req, res, e) -> error(res, 404, "user_not_found"))
                .error(MarketPricesUnavailableException.class, (req, res, e) ->
                        error(res, 503, "market_prices_unavailable"))
                .error(NumberFormatException.class, (req, res, e) -> error(res, 400, "invalid_user_id"));
        var telemetry = configureHttpMetrics();
        var server = WebServer.builder().host("127.0.0.1").port(Integer.parseInt(env("SERVER_PORT", "8080")))
                .addRouting(routing).build().start();
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            scheduler.stop();
            server.stop();
            telemetry.close();
        }, "portfolio-shutdown"));
        scheduler.start();
    }

    private static OpenTelemetrySdk configureHttpMetrics() {
        // Helidon records the standard HTTP duration histogram through OpenTelemetry.
        // The official pull reader exposes it through the existing Helidon scrape.
        var prometheus = Services.get(MeterRegistry.class)
                .unwrap(CompositeMeterRegistry.class)
                .getRegistries().stream()
                .filter(PrometheusMeterRegistry.class::isInstance)
                .map(PrometheusMeterRegistry.class::cast)
                .findFirst().orElseThrow();
        var reader = PrometheusMetricReader.create();
        var telemetry = OpenTelemetrySdk.builder()
                .setMeterProvider(SdkMeterProvider.builder().registerMetricReader(reader).build())
                .build();
        prometheus.getPrometheusRegistry().register(reader);
        Services.set(OpenTelemetry.class, telemetry);
        return telemetry;
    }

    public record QuantityRequest(BigDecimal quantity) {}

    private static boolean databaseUp(JdbcClient jdbc) {
        try {
            return jdbc.create("SELECT 1").map(Integer.class).one() == 1;
        } catch (RuntimeException failure) {
            return false;
        }
    }

    private static void health(ServerResponse response, boolean up) {
        json(response, up ? 200 : 503, Map.of("status", up ? "UP" : "DOWN"));
    }

    private static void error(ServerResponse response, int status, String code) {
        json(response, status, Map.of("error", code));
    }

    private static void json(ServerResponse response, int status, Object value) {
        try {
            byte[] body = JSON.writeValueAsBytes(value);
            response.status(status).header(HeaderNames.CONTENT_TYPE, "application/json").send(body);
        } catch (JsonProcessingException failure) {
            throw new UncheckedIOException(failure);
        }
    }
}
