"""게시 SQL과 시간 누수를 실 DB를 변경하지 않고 검증합니다."""
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch
from zoneinfo import ZoneInfo

from fastapi import HTTPException

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.main import ForecastRequest, Observation, predict
from app.publisher import make_record, publication_sql


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.target = datetime(2026, 12, 29, 18, tzinfo=ZoneInfo("Asia/Seoul"))
        self.issued = self.target - timedelta(minutes=25)
        self.history = [Observation(interval_start=self.target-timedelta(days=1),
                                   available_at=self.target-timedelta(days=1)+timedelta(hours=2),
                                   boarding=900, alighting=500)]
        self.request = ForecastRequest(target_time=self.target, issued_at=self.issued, history=self.history)

    @patch("app.publisher.model_signature", return_value="a" * 64)
    @patch("app.publisher.predict", return_value={"prediction": {"boarding": 12, "alighting": 34}})
    def test_creates_single_station_atomic_publication(self, _prediction, _hash):
        record = make_record(self.request, now=self.issued+timedelta(minutes=1))
        sql = publication_sql(record)
        for name in ("subway_private.model_versions", "subway_private.forecast_runs", "public.station_prediction", "public.station_publication"):
            self.assertIn(name, sql)
        self.assertIn("begin;", sql)
        self.assertIn("commit;", sql)
        self.assertNotIn("yeouido-9", sql)
        self.assertEqual(record["station_line_id"], "yeouido-5")
        with self.assertRaises(ValueError):
            make_record(self.request, now=self.target+timedelta(seconds=1))

    def test_rejects_lookahead_and_long_lead(self):
        with self.assertRaises(HTTPException):
            predict(self.request.model_copy(update={"issued_at":self.target-timedelta(days=11)}))
        future = Observation(interval_start=self.target-timedelta(hours=1), available_at=self.target,
                             boarding=10, alighting=10)
        with self.assertRaises(HTTPException):
            predict(self.request.model_copy(update={"history":self.history+[future]}))

    @patch("app.publisher.model_signature", return_value="a" * 64)
    @patch("app.publisher.predict", return_value={"prediction": {"boarding": 12, "alighting": 34}})
    def test_rejects_no_same_hour_history(self, _prediction, _hash):
        unrelated = self.history[0].model_copy(update={"interval_start":self.target-timedelta(days=1,hours=1)})
        with self.assertRaises(ValueError):
            make_record(self.request.model_copy(update={"history":[unrelated]}), now=self.issued)


if __name__ == "__main__":
    unittest.main()
