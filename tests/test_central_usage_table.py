from pathlib import Path
import sys
import unittest


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.centralqa.usage_table import ESTIMATE_LABEL, render


class UsageTableTests(unittest.TestCase):
    def setUp(self):
        self.event = dict(
            project="fixture", role="MAIN", provider="openai", model="fixture-model", effort="high",
            started_at="2026-12-29T14:59:45Z", ended_at="2026-12-29T15:00:15Z",
            tokens=dict(input=100, output=20, cache_read=60, cache_write=10),
        )

    def test_central_estimate_is_last_and_anomaly_is_visible(self):
        report = render(self.event, dict(
            expected_consumption_pp=0.4, prior_samples=5, observed_account_end_used_percent=39,
            observed_account_consumption_pp=3, error_pp=2.6, anomaly=True,
        ))
        self.assertEqual(report.splitlines()[-1], f"| {ESTIMATE_LABEL} | 약 0.4%p · 이전 유효 표본 5건 |")
        self.assertIn("| 판정 | **높은 한도 소모 이상치** |", report)
        self.assertIn("| 실측 변화 − 예상 | +2.600 %p |", report)

    def test_kst_rollover_and_openai_cache_already_included(self):
        report = render(self.event, None)
        self.assertIn("2026-12-29 23:59:45–2026-12-30 00:00:15 KST", report)
        self.assertIn("| 입력 토큰 | 100 |", report)
        self.assertIn("| ↳ 이미 처리한 입력을 다시 사용한 토큰 (입력에 포함) | 60 |", report)
        self.assertIn("| 총 토큰 | 120 |", report)
        self.assertEqual(report.splitlines()[-1], f"| {ESTIMATE_LABEL} | 회신 대기 |")

    def test_anthropic_components_and_observed_zero(self):
        report = render(dict(self.event, provider="anthropic"), dict(
            expected_consumption_pp=None, prior_samples=0, observed_account_consumption_pp=0,
            reason="zero-delta",
        ))
        self.assertIn("Claude (Anthropic)", report)
        self.assertIn("| 입력 토큰 | 170 |", report)
        self.assertIn("| 총 토큰 | 190 |", report)
        self.assertIn("| 이번 구간의 계정 사용률 변화 | 0 %p |", report)
        self.assertIn("| 최근 계정 주간 사용률 | 미관측 |", report)
        self.assertEqual(report.splitlines()[-1], f"| {ESTIMATE_LABEL} | 추정 보류 · 이전 유효 표본 0건 |")


if __name__ == "__main__":
    unittest.main()
