from fastapi.testclient import TestClient

from main import create_app
from tests.conftest import ScriptedLLM, make_services


def test_ota_returns_websocket_without_mqtt_or_activation(config):
    client = TestClient(create_app(make_services(config, ScriptedLLM([]))))
    r = client.post("/xiaozhi/ota/", json={"application": {"version": "2.6.0", "elf_sha256": "ab"}},
                    headers={"Device-Id": "02:00:00:00:00:01", "Host": "192.168.1.50:8000"})
    data = r.json()
    assert data["websocket"]["url"] == "ws://192.168.1.50:8000/xiaozhi/v1/"
    assert "mqtt" not in data and "activation" not in data
    assert data["firmware"] == {"version": "2.6.0", "url": ""}


def test_ota_offers_firmware_when_sha_differs(config):
    fw = config.path(config.firmware.dir)
    fw.mkdir(parents=True)
    (fw / "xiaozhi.bin").write_bytes(b"\xe9fake image")
    (fw / "xiaozhi.elf.sha256").write_text("NEWSHA  build/xiaozhi.elf\n")
    client = TestClient(create_app(make_services(config, ScriptedLLM([]))))

    def query(sha):
        return client.post("/xiaozhi/ota/", json={"application": {"version": "2.6.0", "elf_sha256": sha}},
                           headers={"Host": "10.0.0.2:8000"}).json()["firmware"]

    assert query("oldsha") == {"version": "2.6.0", "url": "http://10.0.0.2:8000/firmware/xiaozhi.bin", "force": 1}
    assert query("newsha")["url"] == ""  # 已经是这份固件，不会反复升级
    assert client.get("/firmware/xiaozhi.bin").content == b"\xe9fake image"
    assert client.get("/firmware/other.bin").status_code == 404
