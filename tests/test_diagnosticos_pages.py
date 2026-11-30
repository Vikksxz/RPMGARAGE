from fastapi.testclient import TestClient


def test_diagnosticos_page(client: TestClient) -> None:
    response = client.get("/diagnosticos")
    assert response.status_code == 200
    assert "Diagnóstico" in response.text
