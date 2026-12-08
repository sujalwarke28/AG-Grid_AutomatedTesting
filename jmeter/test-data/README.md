# Test data

`query-mix.csv` drives the JMeter load plan. Each thread reads one row per
iteration and uses it to build a different `/api/rows` query, so the server is
asked to sort, filter and page in varying ways rather than being handed the
same request a thousand times.

That matters for the measurement itself: a single repeated query would be
served largely from the operating system's and the interpreter's warm paths,
and the response times would describe a cache rather than the work the
endpoint actually does.

Columns

| Column   | Meaning                                    |
|----------|--------------------------------------------|
| sortBy   | the field the API sorts by                 |
| sortDir  | `asc` or `desc`                            |
| pageSize | rows requested per page (25-200)           |
| country  | value for the `country` filter             |
