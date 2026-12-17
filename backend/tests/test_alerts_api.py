from tests.helpers import verified_user


def create(client, **kw):
    body = {"name": "Python in Berlin", "query": {"q": "python", "country": "DE"}}
    body.update(kw)
    return client.post("/api/candidate/alerts", json=body)


def test_create_list_update_delete(client, outbox):
    verified_user(client, outbox)
    r = create(client)
    assert r.status_code == 201, r.text
    alert = r.json()
    assert alert["frequency"] == "daily"  # from the default preference
    assert alert["query"] == {"q": "python", "country": "DE"}
    assert [a["id"] for a in client.get("/api/candidate/alerts").json()["items"]] == [alert["id"]]
    patched = client.patch(
        f"/api/candidate/alerts/{alert['id']}", json={"frequency": "instant", "min_match": 70}
    )
    assert patched.json()["frequency"] == "instant" and patched.json()["min_match"] == 70
    assert client.delete(f"/api/candidate/alerts/{alert['id']}").status_code == 204
    assert client.get("/api/candidate/alerts").json()["items"] == []


def test_query_is_validated_and_paging_dropped(client, outbox):
    verified_user(client, outbox)
    assert create(client, query={"posted_within": 3}).status_code == 422
    assert create(client, query={"unknown": "x"}).status_code == 422
    assert create(client, min_match=101).status_code == 422
    assert create(client, name="").status_code == 422
    assert create(client, frequency="hourly").status_code == 422
    r = create(client, query={"q": "go", "page": 4, "sort": "salary", "page_size": 50})
    assert r.json()["query"] == {"q": "go"}


def test_at_most_ten_alerts(client, outbox):
    verified_user(client, outbox)
    for i in range(10):
        assert create(client, name=f"Alert {i}").status_code == 201
    r = create(client, name="Eleventh")
    assert r.status_code == 409 and r.json()["detail"]["code"] == "alert_limit"


def test_default_frequency_follows_preferences(client, outbox):
    verified_user(client, outbox)
    client.put("/api/candidate/notifications", json={"alert_default": "weekly"})
    assert create(client).json()["frequency"] == "weekly"


def test_other_users_alerts_are_404(client, outbox):
    verified_user(client, outbox)
    aid = create(client).json()["id"]
    client.post("/api/auth/logout")
    verified_user(client, outbox, email="other@example.com")
    assert (
        client.patch(f"/api/candidate/alerts/{aid}", json={"frequency": "off"}).status_code == 404
    )
    assert client.delete(f"/api/candidate/alerts/{aid}").status_code == 404


def test_preferences_default_opt_in_and_update(client, outbox):
    verified_user(client, outbox)
    assert client.get("/api/candidate/notifications").json() == {
        "digest": "off",
        "reminders": False,
        "alert_default": "daily",
    }
    r = client.put("/api/candidate/notifications", json={"digest": "weekly", "reminders": True})
    assert r.json()["digest"] == "weekly" and r.json()["reminders"] is True
    assert client.put("/api/candidate/notifications", json={"digest": "hourly"}).status_code == 422


def test_alert_names_refuse_line_breaks(client, outbox):
    verified_user(client, outbox)
    assert create(client, name="Jobs\nNow").status_code == 422
    assert create(client, name="Bad\x00").status_code == 422
