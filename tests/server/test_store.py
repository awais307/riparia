from riparia.server.store import Store


def test_store_roundtrip_room_participant_run_event(tmp_path):
    s = Store(str(tmp_path / "x.db"))
    s.create_room("RIP-1234", "generic", "tok", "consent text", "v1")
    room = s.get_room("RIP-1234")
    assert room["scenario"] == "generic" and room["open_period"] == 0 and room["debrief_unlocked"] is False
    s.update_room("RIP-1234", open_period=2, debrief_unlocked=True)
    assert s.get_room("RIP-1234")["open_period"] == 2
    s.save_run("run1", "RIP-1234", "pair", {"A": "p1", "B": None}, {"mode": "pair", "human_sides": ["A", "B"], "actions": []})
    s.add_participant("p1", "RIP-1234", "heron", "pair", "A", "run1", True, "v1")
    assert s.get_participant("p1")["consent"] is True
    assert s.load_runs("RIP-1234")[0]["seats"] == {"A": "p1", "B": None}
    s.append_event("RIP-1234", "run1", "p1", "offer", {"x": 1})
    assert s.list_events("RIP-1234")[0]["payload"] == {"x": 1}
    s.save_quiz("p1", "pre", [1, 0], 0.4)
    assert s.list_quiz("RIP-1234")[0]["score"] == 0.4
    assert s.get_room("RIP-0000") is None
