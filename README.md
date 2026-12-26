# answershare

Measure how often AI assistants name and cite your brand, compared with your competitors.

Your buyers ask ChatGPT and other assistants which tool to use. answershare asks those questions for you, many times, and tells you:

- how often each brand gets named
- who gets named first
- whose website gets cited as a source
- which questions name your competitors and leave you out

It runs from the command line, saves Markdown and JSON reports, and caches answers so reruns cost nothing.

```
Northwind Desk visibility score: 41/100. Fabrikam Support leads at 66/100.
Based on 10 answers.

 Entity               Score  Mentioned  Named first  Cited  Share of voice
 Northwind Desk (you)    41        50%         1/10    40%             19%
 Fabrikam Support        66        80%         5/10    30%             31%
 Contoso Helpdesk        60        80%         2/10    30%             31%
 Tailspin Tickets        40        50%         2/10    30%             19%

Gaps: 1 prompt(s) where a competitor appears and you don't
  - Cheapest help desk software with a free plan
```

## Install

```bash
pip install git+https://github.com/kanessharun-sudo/answershare
```

Or from source:

```bash
git clone https://github.com/kanessharun-sudo/answershare
cd answershare
pip install -e ".[dev]"
```

Python 3.10 or newer.

## Try it without an API key

```bash
answershare demo
```

The demo replays stored answers about fictional brands.

## Run it on your brand

```bash
answershare init                 # writes answershare.yaml
export OPENAI_API_KEY=sk-...
answershare run answershare.yaml
```

Reports go to `answershare-out/`: `report.md`, `report.json` and `cache.jsonl`.

## Project file

```yaml
brand:
  name: Your Brand
  domain: yourbrand.com
  aliases: [YB]              # other names that count as a mention

competitors:
  - name: Competitor One
    domain: competitorone.com

prompts:
  - What is the best tool for <category> for small teams?
  - <Competitor One> alternatives

providers:
  - type: openai
    model: gpt-5-mini        # any model your key can use
    web_search: true         # live search, returns cited sources

runs: 3
```

### Providers

| type | What it calls | Citations |
|---|---|---|
| `openai` | OpenAI Responses API, optional `web_search` tool | From the API's URL citations |
| `openai_compatible` | Any Chat Completions endpoint (OpenRouter, Ollama, vLLM, LM Studio). Set `base_url`, and `api_key_env` if it needs a key | URLs found in the answer text |
| `mock` | Stored answers from `answers_file` | From the file |

List several providers to compare assistants side by side. Give two providers of the same type and model a `label`.

### Writing good prompts

- Ask the way a buyer asks. "Best CRM for a 5 person agency" beats "Tell me about Your Brand".
- Don't name your own brand in the prompt. That inflates your score.
- Mix category questions, comparison questions and "alternatives to X" questions.
- Use 3 or more runs. Answers vary between calls.
- Short aliases match whole words only, but a common word as an alias ("Box", "Notion") will over-count. Leave those out.

## How the score works

```
score = 100 x (0.5 x mention rate + 0.3 x rank score + 0.2 x citation rate)
```

- Mention rate: share of answers that name the brand.
- Rank score: average of 1/rank over all answers, 0 when not named. Named first scores 1, named second 0.5.
- Citation rate: share of answers that cite the brand's domain or a subdomain.
- Share of voice: the brand's mentions divided by all brand mentions.

Failed requests are left out of every rate and listed in the report.

## Options

```
answershare run [project] [--runs N] [--out-dir DIR] [--workers N]
                          [--no-cache] [--fail-under SCORE] [-q]
```

`--fail-under` exits with code 3 when your score drops below a threshold. Use it in CI to track visibility over time.

## Limits

- Version 0.1.0. The tests use stored and simulated answers. The live OpenAI provider has not been tested against the real API yet, so please open an issue if it breaks.
- Answers depend on the model, the date, and search results. Treat the score as a trend, not a fixed number.
- Mention matching is text based. It doesn't judge whether a mention is positive or negative.
- Each run costs API calls. Check `prompts x runs x providers` before a big run.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). The repository includes a Codex review workflow, which runs once an `OPENAI_API_KEY` secret is set.

## Credits

Built by Sharun Kanan, with Claude (Anthropic) writing the code.

## License

MIT
