"""No provider calls; deterministic synthetic close observations."""
from datetime import date
import unittest
import pandas as pd

from app.stock_forecast import forecast_stock


class StockForecastOffline(unittest.TestCase):
    def setUp(self):
        self.frame = pd.DataFrame({'Close':[100 + i*.25 for i in range(100)]},
                                  index=pd.date_range('2026-06-01', periods=100, freq='B'))
        self.as_of = date(2026, 12, 1)

    def test_short_missing_and_invalid_data(self):
        for frame in [self.frame.iloc[:59], pd.DataFrame(), self.frame.assign(Close=0.)]:
            self.assertIsNone(forecast_stock(frame, 'TEST', self.as_of))

    def test_time_order_and_determinism(self):
        expected = forecast_stock(self.frame, 'TEST', self.as_of, 7)
        self.assertEqual(expected, forecast_stock(self.frame.iloc[::-1], 'TEST', self.as_of, 7))
        self.assertEqual(expected, forecast_stock(self.frame, 'TEST', self.as_of, 7))

    def test_steps_and_empirical_bounds(self):
        for horizon in (1, 7):
            result = forecast_stock(self.frame, 'TEST', self.as_of, horizon)
            self.assertEqual(len(result['forecast']), horizon)
            self.assertEqual(result['predicted_price'], result['forecast'][-1]['predicted'])
            self.assertIsNone(result['confidence'])
            self.assertEqual(result['signals'], {})
            self.assertIn('not calibrated probability',result['interval_method'])
            for p in result['forecast']:
                self.assertLessEqual(p['lower'], p['predicted'])
                self.assertLessEqual(p['predicted'], p['upper'])
            self.assertTrue(all(m['samples']==30 for m in result['validation']['metrics']))

    def test_naive_baseline_constant(self):
        result = forecast_stock(self.frame.assign(Close=100.), 'TEST', self.as_of, 7)
        for m in result['validation']['metrics']:
            self.assertEqual(m['naive_mae'], 0)
            self.assertEqual(m['model_mae'], 0)

    def test_naive_baseline_linear(self):
        result = forecast_stock(self.frame, 'TEST', self.as_of, 7)
        for m in result['validation']['metrics']:
            self.assertAlmostEqual(m['naive_mae'], .25*m['horizon_bars'], places=4)

    def test_current_day_and_future_not_used(self):
        expected = forecast_stock(self.frame, 'TEST',self.as_of, 7)
        extended = pd.concat([self.frame,pd.DataFrame({'Close':[9999.,9999.]},index=pd.to_datetime(['2026-12-01','2026-12-02']))])
        self.assertEqual(expected,forecast_stock(extended,'TEST',self.as_of,7))

    def test_stale_and_data_as_of(self):
        result = forecast_stock(self.frame, 'TEST', self.as_of)
        self.assertEqual(result['source_as_of'], self.frame.index[-1].date().isoformat())
        self.assertTrue(result['source_stale'])
        self.assertEqual(result['source_age_calendar_days'], (self.as_of - self.frame.index[-1].date()).days)

    def test_duplicate_and_non_finite_history_fail_closed(self):
        self.assertIsNone(forecast_stock(pd.concat([self.frame,self.frame.tail(1)]),'TEST',self.as_of))
        bad=self.frame.copy();bad.iloc[0,0]=float('nan')
        self.assertIsNone(forecast_stock(bad,'TEST',self.as_of))

if __name__ == '__main__':
    unittest.main()
