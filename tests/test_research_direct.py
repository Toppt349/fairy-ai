import unittest
from unittest.mock import patch

import httpx

from fairy.research_direct import direct_sources, thai_tokens


class ThaiTokensTests(unittest.TestCase):
    def test_unspaced_thai_gold_query(self):
        tokens = thai_tokens("ราคาทองคำแท่งวันนี้กี่บาท")
        self.assertIn("ราคา", tokens)
        self.assertIn("ทองคำ", tokens)
        self.assertIn("แท่ง", tokens)
        self.assertNotIn("วันนี้", tokens)
        self.assertNotIn("กี่", tokens)
        self.assertTrue(all(len(t) >= 2 for t in tokens))

    def test_preserves_technical_tokens_and_numbers(self):
        self.assertEqual(thai_tokens("ราคา RTX 5070 ล่าสุด"), ["ราคา", "rtx", "5070"])
        tokens = thai_tokens("Python 3.12 และ llama.cpp กับ PySide6-Essentials")
        self.assertIn("python", tokens)
        self.assertIn("3.12", tokens)
        self.assertIn("llama.cpp", tokens)
        self.assertIn("pyside6-essentials", tokens)

    def test_preserves_city_with_stopword_substring(self):
        tokens = thai_tokens("สภาพอากาศหาดใหญ่วันนี้")
        self.assertIn("หาดใหญ่", tokens)
        self.assertNotIn("ดใหญ่", tokens)

    def test_fallback_when_icu_unavailable(self):
        with patch("fairy.thai_text.word_breaks", side_effect=lambda text: text):
            tokens = thai_tokens("ราคาทองคำแท่งวันนี้กี่บาท")
            self.assertIn("ราคา", tokens)
            self.assertIn("ทองคำ", tokens)
            self.assertIn("แท่ง", tokens)

            weather_tokens = thai_tokens("สภาพอากาศกรุงเทพวันนี้")
            self.assertIn("กรุงเทพ", weather_tokens)

    def test_no_empty_or_single_char_noise(self):
        self.assertEqual(thai_tokens(""), [])
        self.assertEqual(thai_tokens("   "), [])
        self.assertEqual(thai_tokens("a b ก 1 https://example.org/test"), [])


class DirectSourcesTests(unittest.IsolatedAsyncioTestCase):
    def _client(self, handler):
        return httpx.AsyncClient(
            transport=httpx.MockTransport(handler),
            follow_redirects=False,
        )

    async def test_weather_thai_cities_and_english_city(self):
        cases = (
            ("สภาพอากาศกรุงเทพ", "Bangkok", "Bangkok", "Thailand"),
            ("อากาศเชียงใหม่วันนี้", "Chiang Mai", "Chiang Mai", "Thailand"),
            ("พยากรณ์อากาศโคราช", "Nakhon Ratchasima", "Nakhon Ratchasima", "Thailand"),
            ("อากาศหาดใหญ่", "Hat Yai", "Hat Yai", "Thailand"),
            ("weather in Tokyo", "Tokyo", "Tokyo", "Japan"),
        )
        for prompt, expected_query, city_name, country in cases:
            with self.subTest(prompt=prompt):
                seen_hosts = []

                def handler(request, eq=expected_query, cn=city_name, co=country):
                    seen_hosts.append(request.url.host)
                    if request.url.host == "geocoding-api.open-meteo.com":
                        self.assertEqual(request.url.params["name"], eq)
                        return httpx.Response(
                            200,
                            json={
                                "results": [
                                    {
                                        "name": cn,
                                        "country": co,
                                        "latitude": 13.7563,
                                        "longitude": 100.5018,
                                    }
                                ]
                            },
                        )
                    if request.url.host == "api.open-meteo.com":
                        return httpx.Response(
                            200,
                            json={
                                "current": {
                                    "time": "2026-04-16T14:00",
                                    "temperature_2m": 34.5,
                                    "apparent_temperature": 38.2,
                                    "relative_humidity_2m": 62,
                                    "wind_speed_10m": 12.4,
                                    "weather_code": 2,
                                },
                                "daily": {
                                    "time": ["2026-04-16", "2026-04-17"],
                                    "temperature_2m_min": [27.0, 26.5],
                                    "temperature_2m_max": [36.0, 35.5],
                                    "precipitation_probability_max": [40, 20],
                                },
                            },
                        )
                    raise AssertionError(f"Unexpected URL: {request.url}")

                async with self._client(handler) as client:
                    sources = await direct_sources(client, prompt)

                self.assertEqual(len(sources), 1)
                src = sources[0]
                self.assertEqual(src.date, "2026-04-16")
                self.assertEqual(src.date_kind, "published")
                self.assertIn(city_name, src.title)
                self.assertIn("34.5°C", src.text)
                self.assertIn("62%", src.text)
                self.assertIn("12.4 km/h", src.text)
                self.assertIn("27.0°C to 36.0°C", src.text)
                self.assertIn("40%", src.text)
                self.assertEqual(
                    seen_hosts,
                    ["geocoding-api.open-meteo.com", "api.open-meteo.com"],
                )

    async def test_weather_false_positive_makes_no_request(self):
        called = False

        def handler(request):
            nonlocal called
            called = True
            return httpx.Response(500)

        async with self._client(handler) as client:
            sources = await direct_sources(client, "เครื่องฟอกอากาศรุ่นไหนดี")
        self.assertEqual(sources, [])
        self.assertFalse(called)

    async def test_exchange_rates_thai_and_english(self):
        cases = (
            ("1 ดอลลาร์ กี่บาท", "USD", "THB", 34.5, "1 USD = 34.5000 THB"),
            ("100 เยน กี่บาท", "JPY", "THB", 0.225, "100 JPY = 22.50 THB"),
            ("อัตราแลกเปลี่ยน USD THB", "USD", "THB", 34.5, "1 USD = 34.5000 THB"),
            ("EUR to THB", "EUR", "THB", 37.8, "1 EUR = 37.8000 THB"),
            ("10 ดอลลาร์สิงคโปร์ กี่บาท", "SGD", "THB", 25.6, "10 SGD = 256.00 THB"),
        )
        for prompt, expected_from, expected_to, rate, expected_snippet in cases:
            with self.subTest(prompt=prompt):
                def handler(request, ef=expected_from, et=expected_to, r=rate):
                    self.assertEqual(request.url.host, "api.frankfurter.dev")
                    self.assertEqual(request.url.path, "/v1/latest")
                    self.assertEqual(request.url.params["base"], ef)
                    self.assertEqual(request.url.params["symbols"], et)
                    return httpx.Response(
                        200,
                        json={
                            "amount": 1.0,
                            "base": ef,
                            "date": "2026-04-15",
                            "rates": {et: r},
                        },
                    )

                async with self._client(handler) as client:
                    sources = await direct_sources(client, prompt)

                self.assertEqual(len(sources), 1)
                src = sources[0]
                self.assertEqual(src.date, "2026-04-15")
                self.assertEqual(src.date_kind, "published")
                self.assertIn(f"{expected_from}/{expected_to}", src.title)
                self.assertIn(expected_snippet, src.text)

    async def test_gold_price_does_not_trigger_exchange_rate(self):
        called = False

        def handler(request):
            nonlocal called
            called = True
            return httpx.Response(500)

        async with self._client(handler) as client:
            sources = await direct_sources(client, "ราคาทองคำแท่งวันนี้กี่บาท")
        self.assertEqual(sources, [])
        self.assertFalse(called)

    async def test_pypi_and_npm_package_versions(self):
        def pypi_handler(request):
            self.assertEqual(request.url.host, "pypi.org")
            pkg = request.url.path.split("/")[2]
            return httpx.Response(
                200,
                json={
                    "info": {
                        "name": pkg,
                        "version": "0.28.1" if pkg == "httpx" else "6.9.0",
                        "summary": "A modern package",
                    },
                    "urls": [{"upload_time_iso_8601": "2026-03-20T10:00:00Z"}],
                },
            )

        for prompt, expected_pkg, expected_ver in (
            ("PySide6-Essentials เวอร์ชันล่าสุด", "PySide6-Essentials", "6.9.0"),
            ("latest version of httpx", "httpx", "0.28.1"),
            ("ช่วยบอกเวอร์ชันล่าสุดของ httpx", "httpx", "0.28.1"),
        ):
            with self.subTest(prompt=prompt):
                async with self._client(pypi_handler) as client:
                    sources = await direct_sources(client, prompt)
                self.assertEqual(len(sources), 1)
                src = sources[0]
                self.assertEqual(src.date_kind, "release")
                self.assertEqual(src.date, "2026-03-20")
                self.assertEqual(src.url, f"https://pypi.org/project/{expected_pkg}/")
                self.assertIn(expected_ver, src.text)

        def npm_handler(request):
            self.assertEqual(request.url.host, "registry.npmjs.org")
            self.assertEqual(request.url.path, "/react/latest")
            return httpx.Response(
                200,
                json={
                    "name": "react",
                    "version": "19.1.0",
                    "description": "React is a JavaScript library for building user interfaces.",
                },
            )

        async with self._client(npm_handler) as client:
            sources = await direct_sources(client, "npm react latest version")
        self.assertEqual(len(sources), 1)
        src = sources[0]
        self.assertEqual(src.date_kind, "release")
        self.assertEqual(src.url, "https://www.npmjs.com/package/react")
        self.assertIn("19.1.0", src.text)

    async def test_excluded_github_repos_not_queried(self):
        called = False

        def handler(request):
            nonlocal called
            called = True
            return httpx.Response(500)

        for prompt in (
            "ollama latest version",
            "llama.cpp เวอร์ชันล่าสุด",
            "Python latest version",
        ):
            with self.subTest(prompt=prompt):
                async with self._client(handler) as client:
                    self.assertEqual(await direct_sources(client, prompt), [])
        self.assertFalse(called)

    async def test_invalid_package_names_rejected_without_network(self):
        called = False

        def handler(request):
            nonlocal called
            called = True
            return httpx.Response(200, json={})

        bad_prompts = (
            "latest version of ../etc/passwd",
            "latest version of foo/bar",
            "latest version of .hidden",
            "latest version of -flag",
            "npm @scope/pkg latest version",
            "latest version of pkg?a=1",
            "latest version of " + "a" * 65,
        )
        for prompt in bad_prompts:
            with self.subTest(prompt=prompt):
                async with self._client(handler) as client:
                    self.assertEqual(await direct_sources(client, prompt), [])
        self.assertFalse(called)

    async def test_redirects_timeouts_and_http_errors_return_empty(self):
        # 1. Redirect must not be followed
        def redirect_handler(request):
            return httpx.Response(
                302,
                headers={"Location": "https://evil.example/steal"},
            )

        async with self._client(redirect_handler) as client:
            self.assertEqual(await direct_sources(client, "EUR to THB"), [])

        # 2. Timeout never raises
        def timeout_handler(request):
            raise httpx.ReadTimeout("timed out", request=request)

        async with self._client(timeout_handler) as client:
            self.assertEqual(await direct_sources(client, "weather in Tokyo"), [])

        # 3. HTTP 500 and malformed JSON never raise
        def error_handler(request):
            return httpx.Response(500, text="internal secret error body")

        async with self._client(error_handler) as client:
            self.assertEqual(await direct_sources(client, "latest version of httpx"), [])

        def bad_json_handler(request):
            return httpx.Response(
                200,
                headers={"Content-Type": "application/json"},
                text="{not valid json",
            )

        async with self._client(bad_json_handler) as client:
            self.assertEqual(await direct_sources(client, "EUR to THB"), [])


if __name__ == "__main__":
    unittest.main()
