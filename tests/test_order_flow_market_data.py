from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
from pathlib import Path

import httpx

from cloud_strategy_platform.alpaca_market_data import AlpacaHistoricalMarketData
from cloud_strategy_platform.api import ApiApplication
from cloud_strategy_platform.contracts import (
    AccessScope,
    StrategyDefinition,
    StrategyKind,
)
from cloud_strategy_platform.feature_store import RawSipEventStore, SharedFeatureStore
from cloud_strategy_platform.market_data import SipTrade, parse_market_data_frame
from cloud_strategy_platform.platform import CloudStrategyPlatform
from cloud_strategy_platform.registry import StrategyRegistry

NOW = datetime(2026, 7, 28, 14, 0, tzinfo=UTC)


def test_live_sip_parser_and_raw_store_preserve_every_trade(tmp_path: Path) -> None:
    events = parse_market_data_frame(
        json.dumps(
            [
                {
                    "T": "t",
                    "S": "AAPL",
                    "i": 101,
                    "x": "Q",
                    "p": 211.25,
                    "s": 300,
                    "c": ["@"],
                    "t": "2026-07-28T14:00:00.123456Z",
                    "z": "C",
                },
                {
                    "T": "t",
                    "S": "AAPL",
                    "i": 102,
                    "x": "Q",
                    "p": 211.26,
                    "s": 200,
                    "c": ["@"],
                    "t": "2026-07-28T14:00:00.223456Z",
                    "z": "C",
                },
            ]
        )
    )

    assert len(events) == 2
    assert all(isinstance(event, SipTrade) for event in events)
    store = RawSipEventStore(tmp_path / "raw.sqlite3")
    for event in events:
        store.append(event)
    persisted = store.list_after(
        after_sequence=0,
        symbols=("AAPL",),
        limit=10,
    )
    assert [event.trade_id for _, event in persisted if isinstance(event, SipTrade)] == [
        101,
        102,
    ]


def test_historical_trade_adapter_normalizes_alpaca_sip_rows() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/v2/stocks/trades"
        assert request.url.params["feed"] == "sip"
        return httpx.Response(
            200,
            json={
                "trades": {
                    "AAPL": [
                        {
                            "t": "2026-07-28T14:00:00.123456Z",
                            "i": 101,
                            "x": "Q",
                            "p": 211.25,
                            "s": 300,
                            "c": ["@"],
                            "z": "C",
                        }
                    ]
                },
                "next_page_token": None,
            },
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = AlpacaHistoricalMarketData(
            api_key="test",
            api_secret="test",
            client=client,
        )
        rows = adapter.trades(
            symbols=("AAPL",),
            start_utc=NOW,
            end_utc=NOW + timedelta(minutes=1),
        )

    assert rows == (
        {
            "symbol": "AAPL",
            "ts_utc": "2026-07-28T14:00:00.123456Z",
            "trade_id": 101,
            "exchange": "Q",
            "price": 211.25,
            "size": 300,
            "conditions": ["@"],
            "tape": "C",
            "source": "cloud.alpaca.market_data",
            "feed": "sip",
        },
    )


class _Historical:
    def bars(
        self, *, symbols: tuple[str, ...], start_utc: datetime, end_utc: datetime
    ) -> tuple[dict[str, object], ...]:
        return ()

    def quotes(
        self, *, symbols: tuple[str, ...], start_utc: datetime, end_utc: datetime
    ) -> tuple[dict[str, object], ...]:
        return ()

    def trades(
        self, *, symbols: tuple[str, ...], start_utc: datetime, end_utc: datetime
    ) -> tuple[dict[str, object], ...]:
        return (
            {
                "symbol": symbols[0],
                "ts_utc": start_utc.isoformat(),
                "trade_id": 101,
                "exchange": "Q",
                "price": 211.25,
                "size": 300,
                "conditions": ["@"],
                "tape": "C",
                "source": "cloud.alpaca.market_data",
                "feed": "sip",
            },
        )

    def news(
        self, *, start_utc: datetime, end_utc: datetime
    ) -> tuple[dict[str, object], ...]:
        return ()


def test_scoped_read_token_can_fetch_trades_without_any_broker_capability(
    tmp_path: Path,
) -> None:
    registry = StrategyRegistry(tmp_path / "registry.sqlite3")
    token = registry.issue_token(
        principal_id="order-flow-research",
        scope=AccessScope.MARKET_DATA_READ,
    )
    application = ApiApplication(
        registry=registry,
        feature_store=SharedFeatureStore(tmp_path / "features.sqlite3"),
        market_data=_Historical(),
        clock=lambda: NOW,
    )

    response = application.handle(
        method="GET",
        target=(
            "/v1/market-data/trades?symbols=AAPL"
            "&start=2026-07-28T14%3A00%3A00Z"
            "&end=2026-07-28T14%3A01%3A00Z"
        ),
        headers={"authorization": f"Bearer {token}"},
    )

    assert response.status == 200
    assert len(response.body["trades"]) == 1
    assert response.body["coverage"]["kind"] == "trades"
    assert response.body["coverage"]["fallback_recommended"] is False


def test_raw_trade_ingestion_does_not_emit_a_strategy_signal(tmp_path: Path) -> None:
    registry = StrategyRegistry(tmp_path / "registry.sqlite3")
    registry.register(
        StrategyDefinition(
            strategy_id="minute-only",
            version="1.0.0",
            kind=StrategyKind.PARAMETERIZED,
            symbols=("AAPL",),
            parameters={},
            expression="last_trade_price > 0",
            created_at_utc=NOW,
            created_by="test",
        ),
        activate=True,
    )
    raw = RawSipEventStore(tmp_path / "raw.sqlite3")
    features = SharedFeatureStore(tmp_path / "features.sqlite3")
    platform = CloudStrategyPlatform(
        registry=registry,
        raw_store=raw,
        feature_store=features,
    )
    trade = SipTrade(
        symbol="AAPL",
        ts_utc=NOW,
        trade_id=101,
        exchange="Q",
        price=211.25,
        size=300,
        conditions=("@",),
        tape="C",
        provenance="alpaca.sip.websocket@test",
    )

    assert platform.process_sip_event(trade) == ()
    assert raw.count() == 1
    vector = features.latest_vector("AAPL", asof_utc=NOW)
    assert vector is not None
    assert vector.values["last_trade_price"] == 211.25
