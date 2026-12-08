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
    # 没配星火 broker 也照发空串，好清掉设备上的旧配置
    assert data["websocket"]["spark_broker"] == ""


def test_ota_sends_spark_broker(config, monkeypatch):
    config.spark.mqtt_url = "mqtt://192.168.1.20:1883"
    config.spark.mqtt_username = "dog"
    monkeypatch.setenv("SPARK_MQTT_PASSWORD", "secret")
    client = TestClient(create_app(make_services(config, ScriptedLLM([]))))
    ws = client.post("/xiaozhi/ota/", json={}, headers={"Host": "192.168.1.50:8000"}).json()["websocket"]
    assert (ws["spark_broker"], ws["spark_user"], ws["spark_pass"]) == ("mqtt://192.168.1.20:1883", "dog", "secret")
    # 小智把这些键存进 NVS，键名不能超过 15 个字符
    assert all(len(key) <= 15 for key in ws)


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
