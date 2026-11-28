//! Kestrel Python Bindings (PyO3)
//!
//! Top-level Python module that exposes Rust crates as submodules:
//! - kestrel_rs.features: feature engineering (returns, volatility, RSI, MACD, etc.)
//! - kestrel_rs.risk: risk math (Kelly, position sizing, correlation)
//! - kestrel_rs.orderbook: order book operations, VPIN
//! - kestrel_rs.backtest: performance metrics, fill simulator
//!
//! Build with: maturin develop --release

use pyo3::prelude::*;

mod backtest;
/// Re-export submodule bindings
mod features;
mod orderbook;
mod risk;

#[pymodule]
fn kestrel_rs(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("__version__", env!("CARGO_PKG_VERSION"))?;
    m.add("__all__", vec!["features", "risk", "orderbook", "backtest"])?;

    let features = PyModule::new(m.py(), "features")?;
    features::kestrel_features(&features)?;
    m.add_submodule(&features)?;

    let risk = PyModule::new(m.py(), "risk")?;
    risk::kestrel_risk(&risk)?;
    m.add_submodule(&risk)?;

    let orderbook = PyModule::new(m.py(), "orderbook")?;
    orderbook::kestrel_orderbook(&orderbook)?;
    m.add_submodule(&orderbook)?;

    let backtest = PyModule::new(m.py(), "backtest")?;
    backtest::kestrel_backtest(&backtest)?;
    m.add_submodule(&backtest)?;
    Ok(())
}
