package pvrlabs.marketreplay;

import static org.springframework.http.MediaType.APPLICATION_JSON_VALUE;

import java.util.List;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/quotes")
class QuoteController {
    private final QuoteRepository repository;

    QuoteController(QuoteRepository repository) {
        this.repository = repository;
    }

    @GetMapping(value = "/latest", produces = APPLICATION_JSON_VALUE)
    List<QuoteObservation> latest() {
        return repository.latest();
    }

    @GetMapping(value = "/history", produces = APPLICATION_JSON_VALUE)
    List<QuoteObservation> history() {
        return repository.history();
    }
}
