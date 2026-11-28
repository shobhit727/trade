# 15. Design Patterns

> **Last Updated**: 2026-07-31 (audit v2)
> **Confidence**: High.

## Singleton

- `kestrel.core.state.state_manager` (class-level `_instance` + `threading.Lock`).
- `kestrel.core.bus.get_event_bus()` / `init_event_bus()` (module-level `_bus`).
- `kestrel.core.clock.get_clock()` / `set_clock()` (module-level `_clock`).
- `kestrel.core.portfolio.get_portfolio_manager()` (module-level `_portfolio_manager`).
- `kestrel.risk.manager.get_risk_manager()` (module-level `_risk_manager`).
- `kestrel.execution.engine.get_execution_engine()` (module-level `_execution_engine`).
- `kestrel.strategies.base.registry = StrategyRegistry()` (creates singleton on import).
- `kestrel.backtest.engine.create_backtest_engine()` (factory).
- `kestrel.data.storage.get_storage()` / `init_storage()`.
- `kestrel.monitoring.alerting.get_alert_manager()` / `init_alerting()`.
- `kestrel.monitoring.health.get_health_monitor()` / `init_health_monitor()`.
- `kestrel.monitoring.metrics.get_metrics_collector()`.
- `kestrel.data.ingestion.get_ingestion_manager()`.
- `kestrel.config.settings` (cached via `lru_cache`).

## Factory

- `kestrel.core.clock.ClockFactory.create(...)` / `create_for_backtest` / `create_for_paper` / `create_for_live`.
- `kestrel.backtest.simulator.FillSimulatorFactory.create_for_backtest` / `create_for_paper` / `create_for_live`.
- `kestrel.execution.venue.base.Venue` (abstract) + `SimulatedVenue` (concrete) + `BinanceVenue` (ccxt).
- `kestrel.execution.engine.build_venue(mode)` selects by `settings.execution.mode`.
- `kestrel.execution.algorithms.slicer_for(name)` (TWAP/VWAP/POV/IS/Iceberg/arrival/etc).
- `kestrel.strategies.registry.load_strategies_from_config` instantiates enabled strategies from YAML.

## Strategy

- `kestrel.strategies.base.BaseStrategy` ABC with 6 concrete subclasses (mean_reversion, trend_following, stat_arb, funding_arb, market_making, ml_strategy).

## Observer / Pub-Sub

- `kestrel.core.bus.EventBus` with sync/async callbacks, wildcard, filter, history, replay, atomic `publish_batch`.

## Registry

- `kestrel.strategies.base.StrategyRegistry`.
- `kestrel.strategies.registry._STRATEGY_REGISTRY_MAP` — name → `(class, config_class)`.
- `kestrel.execution.venue.base.Venue` registry via `build_venue`.

## Decorator

- `kestrel.utils.decorators.retry` (jitter clamped to ≥0), `timeout_decorator`, `circuit_breaker` (raises in running loop).

## Dataclass + Pydantic boundary

- Pydantic (`config.py`) for external config (Settings groups).
- `dataclass` for internal state, events, metrics, strategy configs.

## Pipeline

- `kestrel.backtest.engine.BacktestEngine.run(stream)` consumes `AsyncIterator[Event]`.

## Anti-patterns observed (resolved)

- ~~Global singletons everywhere; no DI container.~~  (still an architectural choice; consider `dependency-injector` later.)
- ~~`print(...)` mixed with structlog~~ — removed from `core/clock.py`, `backtest/engine.py`, `strategies/base.py` (B046/B049 and follow-ups).
- ~~`Counter` used for PnL~~ — replaced with `Gauge` (B025/B037).
- ~~`Settings(extra="ignore")` swallows YAML mismatch~~ — `_flatten_yaml` + `from_yaml_safe` translates nested YAML (B050).
- ~~`market_data.manager.BinanceWSClient` prints status messages~~ — fallback to `default_symbol` + `["1m"]` instead of warning (B044).
- ~~`StrategyRegistry.__new__` prints on import~~ — removed (B049).

## Anti-patterns still observed

- ~~`monitoring/__init__.py` eagerly re-exports `kestrel.monitoring.metrics` (Prometheus dep at import time)~~ — **B051 resolved 2026-07-31**: `metrics.py` exposes `PROMETHEUS_AVAILABLE` + `_NoOpMetric` stub; `alerting.py` defers `import aiohttp` to per-channel `_send`; `monitoring/__init__.py` lazy via `__getattr__`. Covered by `tests/unit/test_monitoring_lazy_imports.py`.
- 6 dead empty dirs under `src/kestrel/` — left in tree.

## Confidence

- High.
