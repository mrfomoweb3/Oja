# Eval results (full)

| lang | kind | commodity_id | quantity | unit | money |
|---|---|---|---|---|---|
| yo | 88% (7/8) | 100% (3/3) | 100% (3/3) | 100% (4/4) | 83% (5/6) |
| ha | 100% (3/3) | 100% (2/2) | 100% (2/2) | 100% (3/3) | 100% (3/3) |
| ig | — | — | — | — | — |
| pcm | 100% (1/1) | — | — | 100% (1/1) | 100% (1/1) |
| en | — | — | — | — | — |
| **all** | **92%** | **100%** | **100%** | **100%** | **90%** |

Targets: money ≥ 90%, commodity_id ≥ 95%, kind ≥ 90% (money target applies after read-back).
LLM cost: $0.0139

## Kind confusion (expected → got)

- counter_offer → offer: 1

## Failures

- `{"id": "yo-04", "failed": ["kind"], "got": {"kind": "offer", "quantity": 1.0, "unit": "bag_100kg", "price": {"amount_ngn": 32000, "per_unit": "bag_100kg", "evidence": "Ẹgbẹ̀rún méjìlélọ́gbọ̀n", "confidence": 0.96}}, "readback": false}`
- `{"id": "yo-08", "failed": ["money"], "got": {"kind": "accept"}, "readback": false}`
- `{"id": "ha-04", "error": "llm_unavailable"}`
- `{"id": "ha-05", "error": "llm_unavailable"}`
- `{"id": "ha-06", "error": "llm_unavailable"}`
- `{"id": "ha-07", "error": "llm_unavailable"}`
- `{"id": "ha-08", "error": "llm_unavailable"}`
- `{"id": "ig-01", "error": "llm_unavailable"}`
- `{"id": "ig-02", "error": "llm_unavailable"}`
- `{"id": "ig-03", "error": "llm_unavailable"}`
- `{"id": "ig-04", "error": "llm_unavailable"}`
- `{"id": "ig-05", "error": "llm_unavailable"}`
- `{"id": "ig-06", "error": "llm_unavailable"}`
- `{"id": "ig-07", "error": "llm_unavailable"}`
- `{"id": "ig-08", "error": "llm_unavailable"}`
- `{"id": "pcm-01", "error": "llm_unavailable"}`
- `{"id": "pcm-03", "error": "llm_unavailable"}`
- `{"id": "pcm-04", "error": "llm_unavailable"}`
- `{"id": "pcm-05", "error": "llm_unavailable"}`
- `{"id": "pcm-06", "error": "llm_unavailable"}`
- `{"id": "pcm-07", "error": "llm_unavailable"}`
- `{"id": "pcm-08", "error": "llm_unavailable"}`
- `{"id": "en-01", "error": "llm_unavailable"}`
- `{"id": "en-02", "error": "llm_unavailable"}`
- `{"id": "en-03", "error": "llm_unavailable"}`
- `{"id": "en-04", "error": "llm_unavailable"}`
- `{"id": "en-05", "error": "llm_unavailable"}`
- `{"id": "en-06", "error": "llm_unavailable"}`
- `{"id": "en-07", "error": "llm_unavailable"}`
- `{"id": "en-08", "error": "llm_unavailable"}`