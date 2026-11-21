## NEW REQUIREMENT: GLOBAL REAL-TIME MARKET MONITORING

### 1. Objective

Finny must not only monitor the user's virtual investment portfolio. It must also provide continuous monitoring of the global financial markets, independently of the assets held in the virtual portfolio.

The objective is to make Finny behave like a professional financial market intelligence platform.

### 2. Global Market Monitor

Create a dedicated Global Market Monitor module in the dashboard.

It must monitor available financial instruments and markets, including:

- Major stock market indices: S&P 500, Nasdaq Composite, Dow Jones, and other supported indices.
- Individual stocks: NVIDIA, Apple, Microsoft, Tesla, Amazon, and other searchable listed companies.
- Market sectors: Technology, Energy, Healthcare, Financials, Industrials, etc.
- Foreign exchange pairs, commodities and other supported instruments, depending on API availability and subscription permissions.
- International markets whenever supported by the connected providers.

The module must include:

- Current or latest available prices.
- Price variations and percentage changes.
- Intraday and historical charts.
- Top gainers and losers when reliable data is available.
- Market trends and unusual price movements.
- Market opening status and trading sessions where available.
- A customizable Market Watchlist.
- A global Market Overview independent of the user's virtual portfolio.

### 3. Real-Time Market Data Engine

Develop a centralized Market Data Engine responsible for collecting, validating, normalizing, caching and distributing financial market data.

Use:
- Twelve Data as the primary source for market prices, historical data, indices and supported financial instruments.
- Finnhub for financial news, company information, fundamentals and relevant market events.
- FRED for macroeconomic indicators and economic context.

Real-time requirements:

- Implement WebSocket streaming whenever supported by the provider and the user's subscription.
- Otherwise, use controlled periodic polling based on API limits.
- Update dashboard market information automatically.
- Avoid unnecessary API calls and respect provider rate limits.
- Handle reconnections, API failures, missing values and stale data.
- Store historical observations when appropriate.
- Never fabricate market prices or silently replace unavailable data with generated values.

Every displayed data point should retain its provider, retrieval timestamp, market timestamp when available, instrument and freshness status.

Clearly distinguish:
- Real-time data.
- Delayed data.
- Historical data.
- Unavailable or stale data.

Never label delayed data as real-time.

### 4. Market Intelligence and Event Detection

Finny must continuously analyze available market information and identify:

- Significant price increases and decreases.
- Unusual market movements.
- Changes in volatility.
- Important company announcements.
- Relevant financial and economic news.
- Potential market risks and opportunities.

The AI Analyst must explain possible reasons behind market movements using verifiable information.

It must distinguish facts, interpretations, assumptions and forecasts. It must not claim that a news event caused a price movement without supporting evidence.

Provide configurable market alerts and notifications.

### 5. Investment Simulator Integration

Keep the Investment Simulator independent from the Global Market Monitor, but connect both modules through the Market Data Engine.

The simulator must use authentic market prices from the connected providers.

It must support:
- Manual Simulation.
- AI-Assisted Simulation with explicit user confirmation.
- Virtual Market and Limit Orders.
- Stop Loss and Take Profit.
- Virtual transaction fees, spread and slippage assumptions.
- Realistic order validation and execution rules.
- Continuous virtual portfolio valuation based on updated market prices.
- Realized and unrealized profit/loss calculations.
- Multiple independent virtual portfolios.

The simulator must never execute real financial transactions.

Important: an order must not be filled arbitrarily. Limit orders must remain pending until the available observed market data satisfies the execution condition. Market orders must use a clearly documented execution-price assumption.

### 6. Historical Backtesting

Plan a separate Historical Backtesting feature.

It should allow users to:
- Select a financial instrument.
- Select a historical period.
- Define an investment strategy.
- Simulate the strategy against historical market data.
- Evaluate returns, losses, drawdown and other performance metrics.
- Compare results against a relevant benchmark such as the S&P 500.

Use authentic historical data and clearly disclose limitations, fees and execution assumptions. Avoid look-ahead bias and other forms of data leakage.

### 7. Dashboard Organization

Organize the dashboard around these main sections:

1. Global Market Monitor.
2. Market Intelligence & AI Analyst.
3. Financial News & Economic Monitor.
4. Investment Simulator.
5. Virtual Portfolio Manager.
6. Historical Backtesting.
7. Financial Learning Assistant.
8. Daily Financial Reports.
9. Voice & Conversational Assistant.

The Market Monitor must be accessible even when the user has no virtual investments.

### 8. Development and Validation Instructions

Do not rebuild the entire application unnecessarily.

First audit the existing codebase and identify which components need modification or extension.

Preserve existing working functionality.

Develop incrementally:
1. Validate API access and actual data availability.
2. Implement the centralized Market Data Engine.
3. Build and test the Global Market Monitor.
4. Implement Market Intelligence and event detection.
5. Integrate the Investment Simulator with real market data.
6. Add historical backtesting.
7. Connect alerts, reporting and voice features.

Before implementation, verify the current documentation, supported endpoints, real-time access conditions, WebSocket availability, pricing and API rate limits for each provider.

Do not assume that a free API plan provides real-time data or access to every financial instrument.

Do not invent endpoints, capabilities, API responses or data.

Keep all API keys in backend environment variables. Never expose them in frontend code or GitHub.