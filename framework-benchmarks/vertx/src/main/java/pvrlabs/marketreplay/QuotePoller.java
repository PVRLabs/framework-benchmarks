package pvrlabs.marketreplay;

import io.vertx.core.Future;
import io.vertx.core.Vertx;
import io.vertx.core.http.HttpClient;
import io.vertx.core.http.HttpClientOptions;
import io.vertx.core.http.HttpMethod;
import io.vertx.core.http.RequestOptions;

import java.io.IOException;
import java.time.Instant;

final class QuotePoller {
    private static final System.Logger LOG = System.getLogger(QuotePoller.class.getName());
    private final Vertx vertx;
    private final QuoteRepository quotes;
    private final String url;
    private final long interval;
    private final long initialDelay;
    private final HttpClient client;

    QuotePoller(Vertx vertx, QuoteRepository quotes, String url, long interval, long initialDelay, boolean enabled) {
        if (enabled && (interval <= 0 || initialDelay < 0)) {
            throw new IllegalArgumentException("invalid poll timing");
        }
        this.vertx = vertx;
        this.quotes = quotes;
        this.url = url;
        this.interval = interval;
        this.initialDelay = initialDelay;
        this.client = enabled ? vertx.createHttpClient(new HttpClientOptions().setConnectTimeout(3000)) : null;
    }

    void start() {
        if (client != null) vertx.setTimer(Math.max(1, initialDelay), ignored -> poll());
    }

    private void poll() {
        client.request(new RequestOptions().setMethod(HttpMethod.GET).setAbsoluteURI(url).setTimeout(5000))
                .compose(request -> request.send())
                .compose(response -> response.body().compose(body -> {
                    if (response.statusCode() != 200) {
                        return Future.failedFuture("fixture returned HTTP " + response.statusCode());
                    }
                    try {
                        QuoteBatch batch = PortfolioApplication.JSON.readValue(body.getBytes(), QuoteBatch.class);
                        QuoteValidation.validate(batch);
                        return quotes.insert(Instant.now(), batch);
                    } catch (IOException failure) {
                        return Future.failedFuture(failure);
                    }
                })).onComplete(result -> {
                    if (result.succeeded()) {
                        LOG.log(System.Logger.Level.INFO, "Synchronized three market quotes");
                    } else {
                        LOG.log(System.Logger.Level.WARNING,
                                "Market quote poll failed; the next scheduled poll will retry", result.cause());
                    }
                    // Fixed delay from completion prevents overlapping fetches and transactions.
                    vertx.setTimer(interval, ignored -> poll());
                });
    }
}
