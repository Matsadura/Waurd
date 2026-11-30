"""Saved notifications: friend requests and acceptances, for players who were away."""

import uuid

import pytest

pytest.importorskip(
    "backend.models.notification", reason="Notifications are not merged yet"
)


def uid(user) -> str:  # type: ignore[no-untyped-def]
    return str(uuid.UUID(bytes=user.id))


async def send_request(sender_client, to: str) -> int:  # type: ignore[no-untyped-def]
    response = await sender_client.post("/friends/requests", json={"username": to})
    assert response.status_code == 201, response.text
    return response.json()["id"]


async def notifications(user_client) -> dict:  # type: ignore[no-untyped-def]
    response = await user_client.get("/notifications")
    assert response.status_code == 200, response.text
    return response.json()


class TestFriendRequests:
    async def test_the_recipient_finds_the_request(
        self, alice_client, bob_client, alice
    ) -> None:
        request_id = await send_request(alice_client, "bob")

        body = await notifications(bob_client)

        [note] = body["items"]
        assert (note["kind"], note["request_id"], note["is_read"]) == (
            "FRIEND_REQUEST",
            request_id,
            False,
        )
        assert (note["user"]["id"], note["user"]["username"]) == (uid(alice), "alice")
        assert (body["total"], body["unread"]) == (1, 1)
        assert (await notifications(alice_client))["items"] == []

    async def test_accepting_tells_the_sender_and_reads_the_request(
        self, alice_client, bob_client
    ) -> None:
        request_id = await send_request(alice_client, "bob")

        await bob_client.patch(
            f"/friends/requests/{request_id}", json={"action": "ACCEPTED"}
        )

        [accepted] = (await notifications(alice_client))["items"]
        assert (accepted["kind"], accepted["user"]["username"]) == (
            "FRIEND_ACCEPTED",
            "bob",
        )
        bobs = await notifications(bob_client)
        assert (bobs["items"][0]["is_read"], bobs["unread"]) == (True, 0)

    @pytest.mark.parametrize("how", ["decline", "withdraw", "block"])
    async def test_a_request_that_is_gone_takes_its_notification(
        self, alice_client, bob_client, alice, how
    ) -> None:
        request_id = await send_request(alice_client, "bob")

        if how == "decline":
            await bob_client.patch(
                f"/friends/requests/{request_id}", json={"action": "DECLINED"}
            )
        elif how == "withdraw":
            await alice_client.delete(f"/friends/requests/{request_id}")
        else:
            await bob_client.post(f"/friends/block/{uid(alice)}")

        body = await notifications(bob_client)
        assert (body["items"], body["unread"]) == ([], 0)

    async def test_unfriending_removes_the_acceptance(
        self, alice_client, bob_client, bob
    ) -> None:
        request_id = await send_request(alice_client, "bob")
        await bob_client.patch(
            f"/friends/requests/{request_id}", json={"action": "ACCEPTED"}
        )

        await alice_client.delete(f"/friends/{uid(bob)}")

        assert (await notifications(alice_client))["items"] == []


class TestPresence:
    async def test_shown_only_for_friends(
        self, alice_client, bob_client, alice, bob, session_maker
    ) -> None:
        from backend.models import User

        async with session_maker() as db:
            for user in (alice, bob):
                (await db.get(User, user.id)).is_online = True
            await db.commit()
        request_id = await send_request(alice_client, "bob")

        [request] = (await notifications(bob_client))["items"]
        await bob_client.patch(
            f"/friends/requests/{request_id}", json={"action": "ACCEPTED"}
        )
        [accepted] = (await notifications(alice_client))["items"]
        [now_friends] = (await notifications(bob_client))["items"]

        assert request["user"]["is_online"] is None  # a stranger, then
        assert accepted["user"]["is_online"] is True
        assert now_friends["user"]["is_online"] is True


class TestReadingThem:
    async def test_newest_first_in_pages(
        self, alice_client, bob_client, carol_client
    ) -> None:
        await send_request(bob_client, "alice")
        await send_request(carol_client, "alice")

        first = (await alice_client.get("/notifications?size=1")).json()
        second = (await alice_client.get("/notifications?size=1&page=2")).json()

        assert [first["items"][0]["user"]["username"]] == ["carol"]
        assert [second["items"][0]["user"]["username"]] == ["bob"]
        assert (first["total"], first["pages"], first["unread"]) == (2, 2, 2)

    async def test_mark_read_up_to_an_id(
        self, alice_client, bob_client, carol_client
    ) -> None:
        await send_request(bob_client, "alice")
        await send_request(carol_client, "alice")
        older, newer = reversed((await notifications(alice_client))["items"])

        response = await alice_client.post(
            "/notifications/read", json={"up_to": older["id"]}
        )

        assert response.json() == {"unread": 1}
        by_id = {
            n["id"]: n["is_read"] for n in (await notifications(alice_client))["items"]
        }
        assert by_id == {older["id"]: True, newer["id"]: False}

    async def test_mark_read_leaves_other_players_alone(
        self, alice_client, bob_client, carol_client
    ) -> None:
        await send_request(alice_client, "bob")
        bobs = (await notifications(bob_client))["items"][0]["id"]

        await carol_client.post("/notifications/read", json={"up_to": bobs})

        assert (await notifications(bob_client))["unread"] == 1

    async def test_rejects_a_bad_id(self, alice_client) -> None:
        response = await alice_client.post("/notifications/read", json={"up_to": 0})
        assert response.status_code == 422

    async def test_needs_a_session_and_csrf(
        self, client, anon_with_csrf, alice_client
    ) -> None:
        assert (await client.get("/notifications")).status_code == 401
        assert (
            await anon_with_csrf.post("/notifications/read", json={"up_to": 1})
        ).status_code == 401
        alice_client.headers.pop("X-CSRF-Token")
        assert (
            await alice_client.post("/notifications/read", json={"up_to": 1})
        ).status_code == 403


async def test_a_deleted_player_takes_their_notifications(
    alice_client, bob_client, bob, session_maker
) -> None:
    from backend.models import User

    await send_request(bob_client, "alice")
    async with session_maker() as db:
        await db.delete(await db.get(User, bob.id))
        await db.commit()

    assert (await notifications(alice_client))["items"] == []
