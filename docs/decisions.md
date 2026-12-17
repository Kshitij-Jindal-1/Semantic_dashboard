# Decisions

## Data

The warehouse is synthetic and rebuilt from seed 699. Today is fixed at 2026-12-01, so every result stops at November 2026. A month is closed: requests use `YYYY-MM`, and a partial month is refused.

Three stories are planted with fixed counts, then checked with SQL that does not use the compiler. West SLA rates inside each priority are the same in August and October 2026; October simply has more high and urgent tickets. East CSAT keeps 40 responses in each segment, and only the enterprise scores get worse. Starter customers lose half their contracts in June, and growth revenue per customer steps up in July. About 3% of surveys have no score on purpose, and the dashboard says so.

## Semantic layer

`model.yaml` names metrics, facts, and allowed dimensions. It does not contain SQL. The compiler is the only SQL writer. Filter values are bound parameters. One widget asks for one metric, so a ticket rate is never joined to revenue.

Golden SQL in `tests/golden_sql` is written against the raw tables in a different shape from the compiler. The tests also check a few totals by hand. If those disagree, the compiler changes, or the prose definition changes and this file says which.

Churn over a range, with no month split, is one cohort: customers active at the start of the first month, and customers lost before the end of the last month. With a month dimension, each month has its own start and its own losses.

## Access

The page reads the Django session. Query endpoints do not take a user id. A role has an allow-list of metrics, and a regional role also gets `customers.region = ?` ANDed onto every query. A filter that asks for another region, or uses `not_in` on region, is refused out loud. An empty result would look like "nothing happened," which is the wrong message. Finance has no region predicate. The catalog omits metrics the role cannot query.

## Why a number moved

For a rate, segment share of the denominator is the weight. The rate effect uses the later weight, so the interaction sits in the rate effect. The mix effect uses the earlier rate. New segments borrow the overall earlier rate. Segments that disappear are kept, with a later weight of zero. The two effects add up to the change. Totals are just later value minus earlier value.

The sentence is a template. It says "contributed" and does not say "caused." Small segments stay in the arithmetic and are grouped as "other" in the sentence. The same function runs on the planted stories: the West SLA rise is mix, the enterprise CSAT drop is rate, and the MRR move is a total.

## Dashboard

Saved specs store the question, not the rows and not the user's region. Every load compiles and runs the spec again. A widget that the role cannot see renders the refusal, not a number. Patches are validated before they replace the spec. The previous spec is kept for undo.

The chat agent calls the same compiler. Offline, a script chooses the tool and the reply copies the tool result, so a few set questions work with no key. If `LLM_API_KEY` is set, that script is replaced by a live model at `LLM_BASE_URL` (OpenAI-compatible). The key is a header, not part of the prompt. Either way the reply is rejected when it contains a number the tools did not return. A hosted demo is still later.
