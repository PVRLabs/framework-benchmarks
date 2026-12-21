package pvrlabs.marketreplay;

import io.micrometer.core.instrument.Timer;
import io.micrometer.core.instrument.binder.jvm.JvmMemoryMetrics;
import io.micrometer.core.instrument.binder.system.ProcessorMetrics;
import io.micrometer.core.instrument.binder.system.UptimeMetrics;
import io.micrometer.prometheusmetrics.PrometheusConfig;
import io.micrometer.prometheusmetrics.PrometheusMeterRegistry;
import io.vertx.ext.web.Router;

final class Monitoring {
    static void install(Router router) {
        var registry = new PrometheusMeterRegistry(PrometheusConfig.DEFAULT);
        new JvmMemoryMetrics().bindTo(registry);
        new ProcessorMetrics().bindTo(registry);
        new UptimeMetrics().bindTo(registry);

        router.get("/metrics").blockingHandler(ctx -> ctx.response()
                .putHeader("content-type", "text/plain; version=0.0.4; charset=utf-8")
                .end(registry.scrape()));
        router.route().handler(ctx -> {
            var sample = Timer.start(registry);
            ctx.addEndHandler(result -> {
                var route = ctx.currentRoute();
                String path = route == null ? null : route.getPath();
                sample.stop(registry.timer("http.server.requests",
                        "method", ctx.request().method().name(),
                        "status", Integer.toString(ctx.response().getStatusCode()),
                        "uri", path == null ? "UNKNOWN" : path));
            });
            ctx.next();
        });
    }
}
