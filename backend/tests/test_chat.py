"""Chat: one socket per user for global, direct and match messages, plus history."""

import asyncio
import threading
import time
import uuid
from contextlib import contextmanager

import pytest
from anyio.from_thread import start_blocking_portal

chat_ws = pytest.importorskip("backend.ws.chat_ws", reason="Chat is not merged yet")

from fastapi import WebSocketDisconnect
from sqlalchemy import select
from starlette.testclient import TestClient

from backend.main import app
from backend.models import (
    ChannelType,
    ChatMessage,
    FriendshipStatus,
    Match,
    MatchStatus,
    User,
)

ORIGIN = "http://localhost:5173"

# Presence writes running and finished (chat_ws.save_presence, counted below).
writes = {"running": 0, "done": 0}


def uid(user) -> str:  # type: ignore[no-untyped-def]
    return str(uuid.UUID(bytes=user.id))


@pytest.fixture(autouse=True)
def fresh_state(monkeypatch, session_maker):  # type: ignore[no-untyped-def]
    chat_ws.sockets.clear()
    monkeypatch.setattr(chat_ws, "async_session_maker", session_maker)
    # a lock belongs to the event loop that first uses it, and each test has its own
    monkeypatch.setattr(chat_ws, "presence_lock", asyncio.Lock())
    writes.update(running=0, done=0)
    save_presence = chat_ws.save_presence

    async def counted(user):  # type: ignore[no-untyped-def]
        writes["running"] += 1
        try:
            await save_presence(user)
        finally:
            writes["running"] -= 1
            writes["done"] += 1

    monkeypatch.setattr(chat_ws, "save_presence", counted)


@pytest.fixture
def client(monkeypatch):  # type: ignore[no-untyped-def]
    """The logged-in user is named by an x-user header holding their id."""

    async def user(ws):  # type: ignore[no-untyped-def]
        return ws.headers.get("x-user")

    async def alive(ws):  # type: ignore[no-untyped-def]
        return True  # no real session behind the header

    monkeypatch.setattr(chat_ws, "user_id_from_cookie", user)
    monkeypatch.setattr(chat_ws, "session_alive", alive)
    monkeypatch.setattr(chat_ws.settings, "CORS_ORIGINS", [ORIGIN])
    test_client = TestClient(app)
    # One event loop for every socket, as on the server; otherwise a message
    # sent to another socket doesn't wake that socket's reader.
    with start_blocking_portal() as portal:
        test_client.portal = portal
        yield test_client
        # A closed socket's handler still records the leave (shielded); closing
        # the portal now would cancel that write mid-query.
        wait_until(lambda: writes["running"] == 0)


@contextmanager
def connect(client, user):  # type: ignore[no-untyped-def]
    """A chat socket, once the server has stored that its user came online.

    The test client cancels a handler as soon as it closes its socket. Cancelled
    mid-query, SQLAlchemy terminates the aiosqlite connection, and that close
    can wait forever, hanging the portal's shutdown. So no socket closes while
    its arrival is still being written.
    """
    first_tab = uid(user) not in chat_ws.sockets
    wait_until(lambda: writes["running"] == 0)
    done = writes["done"]
    with client.websocket_connect(
        "/ws/chat", headers={"origin": ORIGIN, "x-user": uid(user)}
    ) as socket:
        if first_tab:
            wait_until(lambda: writes["done"] > done)
        yield socket


def receive(socket) -> dict:  # type: ignore[no-untyped-def]
    """The socket's next message; fails instead of hanging if none comes."""
    result: dict = {}
    reader = threading.Thread(
        target=lambda: result.setdefault("message", socket.receive_json()), daemon=True
    )
    reader.start()
    reader.join(2)
    assert "message" in result, "no message arrived"
    return result["message"]


def wait_until(condition, seconds: float = 2.0) -> None:  # type: ignore[no-untyped-def]
    deadline = time.monotonic() + seconds
    while not condition():
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.01)


def online(count: int) -> None:
    """Wait until the server has registered that many users' sockets."""
    deadline = time.monotonic() + 2
    while len(chat_ws.sockets) < count:
        assert time.monotonic() < deadline, "timed out"
        time.sleep(0.01)


async def add_match(session_maker, player1, player2) -> str:  # type: ignore[no-untyped-def]
    match_id = uuid.uuid4()
    async with session_maker() as db:
        db.add(
            Match(
                id=match_id.bytes,
                player1_id=player1.id,
                player2_id=player2.id,
                time_control_seconds=180,
                status=MatchStatus.ACTIVE,
            )
        )
        await db.commit()
    return str(match_id)


class TestChatSocket:
    def test_global_reaches_everyone_online(self, client, alice, bob) -> None:  # type: ignore[no-untyped-def]
        with connect(client, alice) as a, connect(client, bob) as b:
            online(2)
            a.send_json({"type": "GLOBAL", "text": "  hello all  "})

            for socket in (a, b):
                message = receive(socket)
                assert message["type"] == "CHAT_MESSAGE"
                assert message["channel"] == "GLOBAL"
                assert (message["sender_username"], message["text"]) == (
                    "alice",
                    "hello all",
                )

    def test_direct_reaches_only_the_two_players(
        self, client, alice, bob, carol
    ) -> None:  # type: ignore[no-untyped-def]
        with (
            connect(client, alice) as a,
            connect(client, bob) as b,
            connect(client, carol) as c,
        ):
            online(3)
            a.send_json({"type": "DIRECT", "to": uid(bob), "text": "hi bob"})

            assert receive(b)["receiver_id"] == uid(bob)
            assert receive(a)["text"] == "hi bob"  # the sender's other tabs see it too
            c.send_json({"type": "GLOBAL", "text": "ping"})
            assert receive(c)["text"] == "ping"  # carol got nothing before this

    def test_a_block_stops_direct_messages(
        self, client, alice, bob, make_friendship
    ) -> None:  # type: ignore[no-untyped-def]
        import asyncio

        asyncio.run(make_friendship(bob, alice, FriendshipStatus.BLOCKED))
        with connect(client, alice) as a:
            a.send_json({"type": "DIRECT", "to": uid(bob), "text": "hey"})

            assert receive(a) == {
                "type": "CHAT_REJECTED",
                "reason": "You can't message this player.",
            }

    def test_match_chat_is_for_its_players_only(
        self, client, alice, bob, carol, session_maker
    ) -> None:  # type: ignore[no-untyped-def]
        import asyncio

        match_id = asyncio.run(add_match(session_maker, alice, bob))
        with connect(client, bob) as b, connect(client, carol) as c:
            online(2)
            c.send_json({"type": "MATCH", "match_id": match_id, "text": "gg"})
            assert receive(c)["reason"] == "You're not a player in this match."

            b.send_json({"type": "MATCH", "match_id": match_id, "text": "gg"})
            message = receive(b)
            assert (message["channel"], message["match_id"]) == ("MATCH", match_id)

    def test_bad_messages_are_rejected_and_the_socket_stays_open(
        self, client, alice
    ) -> None:  # type: ignore[no-untyped-def]
        with connect(client, alice) as a:
            for bad in (
                [1, 2],
                {"type": "SHOUT", "text": "hi"},
                {"type": "GLOBAL"},
                {"type": "GLOBAL", "text": "   "},
                {"type": "GLOBAL", "text": "x" * 501},
                {"type": "DIRECT", "to": "not-an-id", "text": "hi"},
                {"type": "DIRECT", "to": uid(alice), "text": "talking to myself"},
                {"type": "MATCH", "match_id": str(uuid.uuid4()), "text": "hi"},
            ):
                a.send_json(bad)
                assert receive(a)["type"] == "CHAT_REJECTED", bad

            a.send_json({"type": "GLOBAL", "text": "still here"})
            assert receive(a)["text"] == "still here"

    def test_without_a_session_the_socket_is_refused(self, client) -> None:  # type: ignore[no-untyped-def]
        with (
            pytest.raises(WebSocketDisconnect),
            client.websocket_connect("/ws/chat", headers={"origin": ORIGIN}) as ws,
        ):
            ws.receive_json()


def presence(session_maker, user):  # type: ignore[no-untyped-def]
    """(is_online, last_seen_at) as stored for the user."""

    async def read():  # type: ignore[no-untyped-def]
        async with session_maker() as db:
            row = await db.get(User, user.id)
            return row.is_online, row.last_seen_at

    return asyncio.run(read())


class TestOnlineStatus:
    def test_online_while_any_tab_is_open(self, client, alice, session_maker) -> None:  # type: ignore[no-untyped-def]
        with connect(client, alice):
            online(1)
            wait_until(lambda: presence(session_maker, alice)[0])
            tabs = lambda: len(chat_ws.sockets.get(uid(alice), ()))  # noqa: E731
            with connect(client, alice):  # a second tab
                wait_until(lambda: tabs() == 2)
            wait_until(lambda: tabs() == 1)  # the server handled the close
            assert presence(session_maker, alice) == (True, None)  # one tab still open

        wait_until(lambda: not presence(session_maker, alice)[0])
        assert presence(session_maker, alice)[1] is not None  # last seen just now

    def test_friends_see_who_is_online(
        self, client, alice, bob, make_friendship, alice_client, session_maker
    ) -> None:  # type: ignore[no-untyped-def]
        asyncio.run(make_friendship(alice, bob, FriendshipStatus.ACCEPTED))
        with connect(client, bob):
            wait_until(lambda: presence(session_maker, bob)[0])

            friends = asyncio.run(alice_client.get("/friends")).json()["items"]

        assert [(f["username"], f["is_online"]) for f in friends] == [("bob", True)]

    async def test_a_restart_sets_everyone_offline(self, alice, session_maker) -> None:
        async with session_maker() as db:
            (await db.get(User, alice.id)).is_online = True
            await db.commit()

        await chat_ws.reset_online_status()

        async with session_maker() as db:
            row = await db.get(User, alice.id)
        assert (row.is_online, row.last_seen_at is not None) == (False, True)


async def add_messages(session_maker, *messages) -> None:  # type: ignore[no-untyped-def]
    async with session_maker() as db:
        db.add_all(messages)
        await db.commit()


class TestChatHistory:
    async def test_direct_history_is_both_ways_newest_first(
        self, alice_client, alice, bob, carol, session_maker
    ) -> None:
        await add_messages(
            session_maker,
            ChatMessage(
                sender_id=alice.id,
                receiver_id=bob.id,
                channel_type=ChannelType.DIRECT,
                message_content="one",
            ),
            ChatMessage(
                sender_id=bob.id,
                receiver_id=alice.id,
                channel_type=ChannelType.DIRECT,
                message_content="two",
            ),
            ChatMessage(
                sender_id=carol.id,
                receiver_id=alice.id,
                channel_type=ChannelType.DIRECT,
                message_content="other chat",
            ),
        )

        page = (await alice_client.get(f"/chat/direct/{uid(bob)}?size=1")).json()
        second = (
            await alice_client.get(f"/chat/direct/{uid(bob)}?size=1&page=2")
        ).json()

        assert (page["total"], page["pages"]) == (2, 2)
        assert [page["items"][0]["text"], second["items"][0]["text"]] == ["two", "one"]
        assert page["items"][0]["sender_username"] == "bob"

    async def test_global_history(self, alice_client, bob, session_maker) -> None:
        await add_messages(
            session_maker,
            ChatMessage(
                sender_id=bob.id,
                channel_type=ChannelType.GLOBAL,
                message_content="hello",
            ),
        )

        page = (await alice_client.get("/chat/global")).json()

        assert [(m["sender_username"], m["text"]) for m in page["items"]] == [
            ("bob", "hello")
        ]

    async def test_match_history_is_for_its_players_only(
        self, alice_client, carol_client, alice, bob, session_maker
    ) -> None:
        match_id = await add_match(session_maker, alice, bob)
        await add_messages(
            session_maker,
            ChatMessage(
                sender_id=bob.id,
                channel_type=ChannelType.MATCH,
                match_id=uuid.UUID(match_id).bytes,
                message_content="gg",
            ),
        )

        mine = await alice_client.get(f"/chat/matches/{match_id}")
        theirs = await carol_client.get(f"/chat/matches/{match_id}")

        assert [m["text"] for m in mine.json()["items"]] == ["gg"]
        assert theirs.status_code == 403
        assert (
            await alice_client.get(f"/chat/matches/{uuid.uuid4()}")
        ).status_code == 404


def dm(sender, receiver, text):  # type: ignore[no-untyped-def]
    return ChatMessage(
        sender_id=sender.id,
        receiver_id=receiver.id,
        channel_type=ChannelType.DIRECT,
        message_content=text,
    )


class TestConversations:
    async def test_one_entry_per_player_latest_message_first(
        self, alice_client, alice, bob, carol, make_user, session_maker
    ) -> None:
        dave = await make_user(username="dave", email="dave@example.com")
        await add_messages(
            session_maker,
            dm(alice, bob, "hi bob"),
            dm(carol, alice, "hi alice"),
            dm(bob, alice, "hi back"),  # the newest: bob's chat goes first
            dm(bob, carol, "not alice's"),
            dm(dave, carol, "not alice's either"),
            ChatMessage(
                sender_id=dave.id,
                channel_type=ChannelType.GLOBAL,
                message_content="global",
            ),
        )

        body = (await alice_client.get("/chat/conversations")).json()

        assert (body["total"], body["pages"]) == (2, 1)
        assert [
            (c["user"]["username"], c["last_message"]["text"]) for c in body["items"]
        ] == [("bob", "hi back"), ("carol", "hi alice")]
        first = body["items"][0]
        assert first["user"] == {
            "id": uid(bob),
            "username": "bob",
            "avatar_url": None,
            "is_online": None,  # not a friend: hidden
            "last_seen_at": None,
        }
        assert first["last_message"]["sender_username"] == "bob"

    async def test_own_last_message_names_the_other_player(
        self, alice_client, alice, bob, session_maker
    ) -> None:
        await add_messages(session_maker, dm(bob, alice, "hi"), dm(alice, bob, "yo"))

        [only] = (await alice_client.get("/chat/conversations")).json()["items"]

        assert (only["user"]["username"], only["last_message"]["text"]) == (
            "bob",
            "yo",
        )

    @pytest.mark.parametrize(
        ("status", "sees"),
        [
            (FriendshipStatus.ACCEPTED, True),
            (FriendshipStatus.PENDING, False),
            (FriendshipStatus.BLOCKED, False),
        ],
    )
    async def test_only_friends_show_whether_they_are_online(
        self, alice_client, alice, bob, make_friendship, session_maker, status, sees
    ) -> None:
        await make_friendship(alice, bob, status)
        async with session_maker() as db:
            row = await db.get(User, bob.id)
            row.is_online = True
            await db.commit()
        await add_messages(session_maker, dm(bob, alice, "hi"))

        [only] = (await alice_client.get("/chat/conversations")).json()["items"]

        assert only["user"]["is_online"] is (True if sees else None)

    async def test_pages(self, alice_client, alice, bob, carol, session_maker) -> None:
        await add_messages(session_maker, dm(bob, alice, "1"), dm(carol, alice, "2"))

        second = (await alice_client.get("/chat/conversations?size=1&page=2")).json()

        assert (second["total"], second["pages"]) == (2, 2)
        assert [c["user"]["username"] for c in second["items"]] == ["bob"]

    async def test_none_yet(self, alice_client) -> None:
        body = (await alice_client.get("/chat/conversations")).json()
        assert (body["items"], body["total"]) == ([], 0)

    async def test_needs_a_session(self, make_client) -> None:
        anonymous = make_client()  # this file's client fixture is a socket client
        assert (await anonymous.get("/chat/conversations")).status_code == 401


def no_message(socket, seconds: float = 0.3) -> bool:  # type: ignore[no-untyped-def]
    """True if nothing arrives on the socket for a short while."""
    result: dict = {}
    reader = threading.Thread(
        target=lambda: result.setdefault("message", socket.receive_json()), daemon=True
    )
    reader.start()
    reader.join(seconds)
    return "message" not in result


def log_in(client, user) -> dict:  # type: ignore[no-untyped-def]
    """Log the test client in (same event loop as the sockets); returns the CSRF header."""
    from conftest import PASSWORD

    response = client.post(
        "/api/v1/auth/login", json={"email": user.email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return {"X-CSRF-Token": client.cookies["csrf_token"]}


class TestNotifications:
    def test_the_recipient_hears_about_a_new_friend_request(
        self, client, alice, bob
    ) -> None:  # type: ignore[no-untyped-def]
        csrf = log_in(client, alice)
        with connect(client, bob) as bob_ws:
            online(1)

            sent = client.post(
                "/api/v1/friends/requests", json={"username": "bob"}, headers=csrf
            ).json()

            message = receive(bob_ws)
            assert isinstance(message.pop("notification_id"), int)
            assert message == {
                "type": "SOCIAL_NOTIFICATION",
                "kind": "FRIEND_REQUEST",
                "request_id": sent["id"],
                "user": {"id": uid(alice), "username": "alice", "avatar_url": None},
            }

    def test_the_sender_hears_when_it_is_accepted(
        self, client, alice, bob, make_friendship
    ) -> None:  # type: ignore[no-untyped-def]
        request = asyncio.run(make_friendship(alice, bob, FriendshipStatus.PENDING))
        csrf = log_in(client, bob)
        with connect(client, alice) as alice_ws:
            online(1)

            client.patch(
                f"/api/v1/friends/requests/{request.id}",
                json={"action": "ACCEPTED"},
                headers=csrf,
            )

            message = receive(alice_ws)
        assert (
            message["kind"],
            message["request_id"],
            message["user"]["username"],
        ) == (
            "FRIEND_ACCEPTED",
            request.id,
            "bob",
        )

    def test_a_declined_request_sends_nothing(
        self, client, alice, bob, make_friendship
    ) -> None:  # type: ignore[no-untyped-def]
        request = asyncio.run(make_friendship(alice, bob, FriendshipStatus.PENDING))
        csrf = log_in(client, bob)
        with connect(client, alice) as alice_ws:
            online(1)

            client.patch(
                f"/api/v1/friends/requests/{request.id}",
                json={"action": "DECLINED"},
                headers=csrf,
            )

            assert no_message(alice_ws)

    def test_friends_hear_when_you_come_online_and_leave(
        self, client, alice, bob, make_friendship
    ) -> None:  # type: ignore[no-untyped-def]
        asyncio.run(make_friendship(alice, bob, FriendshipStatus.ACCEPTED))
        with connect(client, alice) as alice_ws:
            online(1)
            with connect(client, bob):
                came = receive(alice_ws)
            left = receive(alice_ws)

        assert came == {
            "type": "PRESENCE_UPDATE",
            "user_id": uid(bob),
            "is_online": True,
            "last_seen_at": None,
        }
        assert (left["user_id"], left["is_online"]) == (uid(bob), False)
        assert left["last_seen_at"] is not None

    def test_only_friends_hear_it(
        self, client, alice, bob, carol, make_friendship
    ) -> None:  # type: ignore[no-untyped-def]
        asyncio.run(make_friendship(alice, bob, FriendshipStatus.PENDING))
        with connect(client, alice) as alice_ws, connect(client, carol) as carol_ws:
            online(2)
            with connect(client, bob):
                online(3)
                assert no_message(alice_ws)  # only a pending request
                assert no_message(carol_ws)  # a stranger

    def test_a_second_tab_does_not_announce_again(
        self, client, alice, bob, make_friendship
    ) -> None:  # type: ignore[no-untyped-def]
        asyncio.run(make_friendship(alice, bob, FriendshipStatus.ACCEPTED))
        with connect(client, alice) as alice_ws, connect(client, bob):
            online(2)
            assert receive(alice_ws)["is_online"] is True
            with connect(client, bob):  # bob opens another tab
                wait_until(lambda: len(chat_ws.sockets[uid(bob)]) == 2)
                assert no_message(alice_ws)


async def test_accepted_friend_ids_cover_both_directions(
    session_maker, alice, bob, carol, make_user, make_friendship
) -> None:
    from backend.repositories.friendship import FriendshipRepository

    dave = await make_user(username="dave")
    await make_friendship(alice, bob, FriendshipStatus.ACCEPTED)
    await make_friendship(carol, alice, FriendshipStatus.ACCEPTED)
    await make_friendship(alice, dave, FriendshipStatus.PENDING)

    async with session_maker() as db:
        ids = await FriendshipRepository(db).accepted_friend_ids(alice.id)

    assert set(ids) == {bob.id, carol.id}


@pytest.fixture
def real_sessions(client, monkeypatch):  # type: ignore[no-untyped-def]
    """Sockets authenticate with the session cookie, as in production."""
    from backend.ws import match_ws

    monkeypatch.setattr(chat_ws, "user_id_from_cookie", match_ws.user_id_from_cookie)
    monkeypatch.setattr(chat_ws, "session_alive", session_alive)


session_alive = chat_ws.session_alive  # before any fixture replaces it


def close_code(socket) -> int | None:  # type: ignore[no-untyped-def]
    """The code the server closes the socket with; None if it stays open."""
    result: dict = {}

    def read() -> None:
        try:
            socket.receive_json()
        except WebSocketDisconnect as closed:
            result["code"] = closed.code

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    reader.join(2)
    return result.get("code")


class TestSignedOutSockets:
    def test_logout_closes_that_sessions_socket(
        self, client, real_sessions, alice
    ) -> None:  # type: ignore[no-untyped-def]
        csrf = log_in(client, alice)
        with connect(client, alice) as socket:
            online(1)

            client.post("/api/v1/auth/logout", headers=csrf)

            assert close_code(socket) == chat_ws.SIGNED_OUT

    def test_another_sessions_logout_leaves_it_open(
        self, client, real_sessions, alice
    ) -> None:  # type: ignore[no-untyped-def]
        log_in(client, alice)
        with connect(client, alice) as socket:
            online(1)

            client.portal.call(chat_ws.disconnect, alice.id, "another-session")

            socket.send_json({"type": "GLOBAL", "text": "still here"})
            assert receive(socket)["text"] == "still here"

    def test_a_message_after_the_session_ends_is_refused(
        self, client, real_sessions, alice, redis, session_maker
    ) -> None:  # type: ignore[no-untyped-def]
        log_in(client, alice)
        with connect(client, alice) as socket:
            online(1)
            # expired or revoked without closing the socket
            client.portal.call(redis.flushall)

            socket.send_json({"type": "GLOBAL", "text": "too late"})

            assert close_code(socket) == chat_ws.SIGNED_OUT

        async def count() -> int:
            async with session_maker() as db:
                return len((await db.execute(select(ChatMessage))).all())

        assert asyncio.run(count()) == 0

    def test_an_idle_socket_whose_session_expired_gets_nothing(
        self, client, real_sessions, alice, bob, redis, monkeypatch
    ) -> None:  # type: ignore[no-untyped-def]
        log_in(client, alice)
        with connect(client, alice) as listening:
            online(1)
            client.portal.call(redis.flushall)  # alice's session expired
            monkeypatch.setattr(chat_ws, "RECHECK_SECONDS", 0)

            client.portal.call(
                chat_ws.push, [uid(alice)], {"type": "CHAT_MESSAGE", "text": "psst"}
            )

            assert close_code(listening) == chat_ws.SIGNED_OUT

    def test_listening_is_checked_once_a_minute_at_most(
        self, client, real_sessions, alice, redis
    ) -> None:  # type: ignore[no-untyped-def]
        log_in(client, alice)
        with connect(client, alice) as listening:
            online(1)
            client.portal.call(redis.flushall)

            client.portal.call(
                chat_ws.push, [uid(alice)], {"type": "CHAT_MESSAGE", "text": "hi"}
            )

            # checked when it connected: not again yet
            assert receive(listening)["text"] == "hi"


async def test_checking_a_session_does_not_extend_it(redis) -> None:
    from backend.core.session_store import RedisSessionStore

    store = RedisSessionStore(redis, ttl_seconds=100)
    session_id = await store.create_session(uuid.uuid4().bytes)
    await redis.expire(f"session:{session_id}", 5)

    assert await store.session_exists(session_id)
    assert await redis.ttl(f"session:{session_id}") <= 5
    assert not await store.session_exists("gone")


async def test_a_check_still_running_does_not_count_as_passed(monkeypatch) -> None:
    """Two pushes at once to a socket whose session expired: neither gets through."""
    from types import SimpleNamespace

    from backend.core.session_store import RedisSessionStore

    async def slow_and_expired(self, session_id):  # type: ignore[no-untyped-def]
        await asyncio.sleep(0.01)
        return False

    monkeypatch.setattr(RedisSessionStore, "session_exists", slow_and_expired)
    ws = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(redis=None)),
        state=SimpleNamespace(session_id="expired", checked_at=0.0),
    )

    results = await asyncio.gather(
        chat_ws.still_signed_in(ws), chat_ws.still_signed_in(ws)
    )

    assert results == [False, False]
