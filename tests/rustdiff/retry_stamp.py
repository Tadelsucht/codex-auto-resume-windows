"""Compare clicked records with their additional schedule timestamp.
All gates, repeated reads and SQLite values still have to match exactly.
"""
from rustdiff import intended


def stamped(value, at=1700000138.0):
    stamp = f'"retry_now_at":{at}'
    return "{" + stamp + "}" if value is None else value.removesuffix("}") + "," + stamp + "}"


def actions(reference, now):
    """Predict the exact extra bytes solely from the tag's successful Retry now events at this clock."""
    for db in reference.values():
        clicked = {event[2] for event in db.get("events", []) if event[4] == "retry_now" and event[1] == now}
        for row in db.get("interruptions", []):
            if row[0] in clicked:
                row[45] = stamped(row[45], now)


def trace(test, reference, rust, gates):
    """The click and the three gate refreshes in s_retry_now_reads_usage."""
    def cell(step):
        return step["state"]["tables"]["interruptions"][0][gates]

    intended.held(test, "Retry now in a waiting turn", cell(reference[5]), cell(rust[5]))
    for step in reference[5:9]:
        value = cell(step)
        test.assertEqual(value[0], "NoneType" if value[1] is None else "str")
        value[:] = ["str", stamped(value[1], 1788628071.0)]


def answers(test, label, reference, rust):
    if label == "script":
        for index in (97, 98):
            intended.held(test, "Retry now before any gates", reference[index]["gate_eval"], rust[index]["gate_eval"])
            reference[index]["gate_eval"] = stamped(reference[index]["gate_eval"])
        rows = reference[135][5:7] + reference[136][1:3]
        for row in rows:
            row["gate_eval"] = stamped(row["gate_eval"])
    else:
        # The older reader sees the new database and the new reader sees the older database.
        for index in (3, 12):
            for old, new in zip(reference[index], rust[index], strict=True):
                if old["interruption_id"] in ("02" * 32, "03" * 32):
                    test.assertEqual(old["gate_eval"], stamped(new["gate_eval"]))
                    old["gate_eval"] = new["gate_eval"]


def file(test, table):
    key = table["columns"].index("interruption_id")
    gates = table["columns"].index("gate_eval")
    for i in (1, 2):
        row = table["rows"][i]
        test.assertEqual(row[key], ["str", f"{i + 1:02x}" * 32])
        test.assertEqual(row[gates][0], "str")
        row[gates][1] = stamped(row[gates][1])
