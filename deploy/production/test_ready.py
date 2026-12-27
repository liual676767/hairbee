from unittest import TestCase, main
from ready import validate


class ProbeTests(TestCase):
    def setUp(self):
        self.health = {"status": "ok", "checks": {k: {"ok": True} for k in ("database", "pgvector", "redis")}}
        self.meta = {"data": {"mode": "production", "app_env": "production", "version": "expected"}}

    def test_healthy(self):
        validate(self.health, self.meta, "expected")

    def test_http_200_degraded(self):
        self.health["status"] = "degraded"
        with self.assertRaises(RuntimeError):
            validate(self.health, self.meta, "expected")

    def test_unhealthy_dependency(self):
        for key in self.health["checks"]:
            with self.subTest(key=key), self.assertRaises(RuntimeError):
                validate({"status": "ok", "checks": {**self.health["checks"], key: {"ok": False}}}, self.meta, "expected")

    def test_wrong_release(self):
        with self.assertRaises(RuntimeError):
            validate(self.health, self.meta, "previous")

    def test_mock_enabled(self):
        self.meta["data"]["mode"] = "demo"
        with self.assertRaises(RuntimeError):
            validate(self.health, self.meta, "expected")


if __name__ == "__main__":
    main()
