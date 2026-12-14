# Automatic Master Strategy Performance Collector

## What is automatic

1. The signal journal stores qualified 1-minute strategy recommendations.
2. The connected Quotex client's existing `order_opened` callback records the
   broker order and links it only when there is one exact asset/direction/entry
   window/expiry match.
3. The `order_closed` callback records the broker settlement.
4. The performance collector atomically rebuilds
   `market_analyzer/master_strategy_performance.json` from both journals.
5. A restart rebuilds the summary, so the summary file is recoverable from the
   persistent journals. Duplicate close notifications do not inflate counts.

## JSON structure

- `broker_observed.strategies`: verified observed correlations aggregated by
  strategy.
- `broker_observed.strategy_pairs`: the same data by strategy and OTC pair.
- `results`: offline walk-forward evidence, preserved separately for the
  Master Engine's adaptive bonus reader.

## Integrity boundaries

- Only Quotex `order_closed` events with recognized WIN/LOSS/DRAW status count
  as broker-verified settlements.
- A linked order is still an automatic correlation. It does not prove that the
  user intended to follow that signal.
- Paper outcomes, unmatched orders, unknown settlements, and signals without a
  linked order are excluded from broker-observed totals.
- Live correlated settlements are not out-of-sample test evidence. They never
  set `eligible_for_adaptive_bonus` and cannot turn on the OOS bonus.
- A true OOS report still requires a validated chronological walk-forward
  test on genuine 1-minute OTC candle data. The collector does not fabricate
  this evidence from live account orders.

## Operational requirement

The app must be connected to the Quotex session and receive both open and close
order events. If the session is offline or Quotex does not emit these events,
no new verified observations can be collected. Existing history remains in
`signal_journal.json` and `broker_order_journal.json` and is used to rebuild the
summary at next startup.
