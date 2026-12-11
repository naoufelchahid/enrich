from concurrent.futures import ThreadPoolExecutor

from enrich.storage import Store


def test_concurrent_replay(storage):
    path = storage / "queue.db"
    queue = Store(path)
    with ThreadPoolExecutor(4) as pool:
        outcomes = list(pool.map(lambda _: queue.admit("ws", "a", {}, 1)[0], range(8)))
    assert sorted(outcomes) == [200] * 7 + [202]
    assert Store(path).admit("ws", "b", {}, 2)[1]["rank"] == 2
    first = queue.reserve(5, 300)
    assert (first["campaign_id"], first["start_deadline"]) == ("a", 305)
    assert Store(path).reserve(7, 300) == first
