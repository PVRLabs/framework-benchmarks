package pvrlabs.marketreplay;

import com.fasterxml.jackson.databind.ObjectMapper;

import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

class QuoteClient {
    private final HttpRequest request;
    private final HttpClient httpClient;
    private final ObjectMapper objectMapper;

    QuoteClient(URI quotesUri, ObjectMapper objectMapper) {
        this.request = HttpRequest.newBuilder(quotesUri).timeout(Duration.ofSeconds(5)).GET().build();
        this.objectMapper = objectMapper;
        this.httpClient = HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).build();
    }

    QuoteBatch fetch() throws IOException, InterruptedException {
        HttpResponse<byte[]> response =
                httpClient.send(request, HttpResponse.BodyHandlers.ofByteArray());
        if (response.statusCode() != 200) {
            throw new IOException("fixture returned HTTP " + response.statusCode());
        }
        return objectMapper.readValue(response.body(), QuoteBatch.class);
    }
}
