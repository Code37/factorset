"""Unit tests for YahooProvider, FREDProvider, and BLSProvider (fully offline)."""

from __future__ import annotations

from unittest.mock import MagicMock

import numpy as np
import pandas as pd
import pytest

from factorset.providers import BLSProvider, FREDProvider, ProviderError, YahooProvider


def _mock_response(*, text: str = "", json_data: dict | None = None, status_code: int = 200):
    resp = MagicMock()
    resp.status_code = status_code
    resp.text = text
    resp.json.return_value = json_data if json_data is not None else {}
    resp.raise_for_status.return_value = None
    return resp


def test_fred_provider_csv_mode_and_cache(tmp_path):
    csv_body = "observation_date,T10Y2Y\n2024-01-02,-0.38\n2024-01-03,.\n2024-01-04,-0.35\n"
    session = MagicMock()
    session.headers = {}
    session.get.return_value = _mock_response(text=csv_body)

    fred = FREDProvider(api_key="", cache_dir=tmp_path, session=session)
    s1 = fred.get_series("T10Y2Y", start="2024-01-01", end="2024-01-10")
    assert list(s1.index) == [pd.Timestamp("2024-01-02"), pd.Timestamp("2024-01-04")]
    assert s1.iloc[0] == pytest.approx(-0.38)
    assert s1.iloc[1] == pytest.approx(-0.35)
    assert session.get.call_count == 1

    # Second call should hit local disk cache
    s2 = fred.get_series("T10Y2Y", start="2024-01-01", end="2024-01-10")
    assert session.get.call_count == 1
    pd.testing.assert_series_equal(s1, s2)


def test_fred_provider_api_json_mode():
    payload = {
        "observations": [
            {"date": "2024-05-01", "value": "2.10"},
            {"date": "2024-05-02", "value": "."},
            {"date": "2024-05-03", "value": "2.15"},
        ]
    }
    session = MagicMock()
    session.headers = {}
    session.get.return_value = _mock_response(json_data=payload)

    fred = FREDProvider(api_key="demo-key", session=session)
    s = fred.get_series("DFII10", start="2024-05-01", end="2024-05-05")
    assert len(s) == 2
    assert s.iloc[-1] == pytest.approx(2.15)
    call_kwargs = session.get.call_args.kwargs
    assert call_kwargs["params"]["api_key"] == "demo-key"


def test_bls_provider_v1_chunking_and_period_parsing():
    def fake_post(url, json, headers, timeout):
        assert "v1" in url
        start_y = int(json["startyear"])
        end_y = int(json["endyear"])
        assert end_y - start_y < 10
        data = [
            {"year": str(start_y), "period": "M01", "value": "250.0"},
            {"year": str(start_y), "period": "M13", "value": "999.0"},  # annual avg skipped
            {"year": str(end_y), "period": "M12", "value": "310.5"},
        ]
        return _mock_response(
            json_data={
                "status": "REQUEST_SUCCEEDED",
                "Results": {"series": [{"seriesID": "CUSR0000SA0", "data": data}]},
            }
        )

    session = MagicMock()
    session.headers = {}
    session.post.side_effect = fake_post

    bls = BLSProvider(api_key="", session=session)
    # 2010 to 2024 spans 15 years -> must be chunked into 2 requests in v1 (10-yr max)
    s = bls.get_series("CUSR0000SA0", start="2010-01-01", end="2024-12-31")
    assert session.post.call_count == 2
    assert pd.Timestamp("2010-01-31") in s.index
    assert pd.Timestamp("2024-12-31") in s.index
    assert 999.0 not in set(s.values)


def test_bls_provider_error_status():
    session = MagicMock()
    session.headers = {}
    session.post.return_value = _mock_response(
        json_data={"status": "REQUEST_NOT_PROCESSED", "message": ["Daily threshold reached"]}
    )

    bls = BLSProvider(api_key="", session=session)
    with pytest.raises(ProviderError, match="Daily threshold reached"):
        bls.get_series("CUSR0000SA0", start="2023-01-01", end="2024-01-01")


def test_yahoo_provider_multiindex_and_returns(monkeypatch, tmp_path):
    idx = pd.bdate_range("2024-01-02", periods=5, tz="UTC")
    cols = pd.MultiIndex.from_tuples(
        [("Close", "SPY"), ("Close", "TLT"), ("Open", "SPY"), ("Open", "TLT")]
    )
    raw = pd.DataFrame(
        [
            [100.0, 90.0, 99.0, 89.0],
            [102.0, 90.9, 100.0, 90.0],
            [101.0, 91.8, 102.0, 91.0],
            [103.0, 90.0, 101.0, 91.5],
            [105.0, 89.1, 103.0, 90.0],
        ],
        index=idx,
        columns=cols,
    )

    download_mock = MagicMock(return_value=raw)
    monkeypatch.setattr("factorset.providers.yahoo.yf.download", download_mock)

    yahoo = YahooProvider(cache_dir=tmp_path)
    prices = yahoo.get_prices(["SPY", "TLT"], start="2024-01-02", end="2024-01-08")
    assert list(prices.columns) == ["SPY", "TLT"]
    assert prices.index.tz is None
    assert prices["SPY"].iloc[0] == pytest.approx(100.0)
    assert download_mock.call_count == 1

    # Returns call hits cache (no second yf.download)
    rets = yahoo.get_returns(["SPY", "TLT"], start="2024-01-02", end="2024-01-08")
    assert download_mock.call_count == 1
    assert np.isclose(rets["SPY"].iloc[0], 0.02)
