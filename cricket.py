"""Scoring rules for the two-innings T20 simulator.

All state is JSON-compatible. The caller owns persistence, sequence allocation
and the transition between innings. Pass a copy to advance to retain snapshots.
"""

MAX_BALLS = 20 * 6
teams = ["Chennai", "Mumbai"]
players = [
    "Arun Ravi Dev Jai Rishi Sam Hari Yusuf Ajay Raj Bala".split(),
    "Aman Karan Vir Ishan Rahul Shiv Nikhil Om Arjun Aadi Avi".split(),
]
buckets = ["0-5", "6-10", "11+"]
_phrases = {
    "Wd": "a wide",
    "W": "out!",
    "0": "a dot ball",
    "1": "a single",
    "2": "two runs",
    "3": "three runs",
    "4": "FOUR!",
    "6": "SIX!",
}


def bucket(n):
    return buckets[int(n > 5) + int(n > 10)]


def _bowler(innings, legal):
    # Cycle through five bowlers, at most four overs each.
    return players[2 - innings][-1 - ((legal // 6) % 5)]


def fresh(game=1, innings=1, target=None):
    opening = players[innings - 1][:2]
    return dict(
        game=game, innings=innings, team=teams[innings - 1], target=target,
        runs=0, wickets=0, legal=0, overs="0.0", rate=0, extras=0,
        pair=[0, 1], crease=opening, partnership=[0, 0], fall=[],
        bat={name: [0, 0, 0, 0] for name in opening}, bowl={},
        over=1, overRuns=0, overTotals=[], started=False, recent=[],
        nextBowler=_bowler(innings, 0), remaining=MAX_BALLS, need=target,
        requiredRate=round(target * 6 / MAX_BALLS, 2) if target else None,
        done=False, resultText=None,
    )


def _result(s):
    if not s["done"] or s["target"] is None:
        return None
    if s["need"] == 0:
        margin = 10 - s["wickets"]
        return f"{s['team']} won by {margin} wicket{'s' if margin != 1 else ''}"
    margin = s["need"] - 1
    if not margin:
        return "Match tied"
    return f"{teams[0]} won by {margin} run{'s' if margin != 1 else ''}"


def advance(s, result):
    """Apply one delivery to the supplied state and return that state.

    Wd awards one extra. All W events are legal, scoreless bowler wickets.
    Batting rows hold runs, balls, fours and sixes. Bowling rows hold legal
    balls, runs conceded, wickets and dots (including scoreless wickets).
    """
    if s["done"]:
        raise ValueError("Innings already complete")
    if result not in _phrases:
        raise ValueError("Unknown delivery")

    lineup = players[s["innings"] - 1]
    batter = lineup[s["pair"][0]]
    bowler = _bowler(s["innings"], s["legal"])
    wide = result == "Wd"
    wicket = result == "W"
    runs = 1 if wide else 0 if wicket else int(result)

    # The first *delivery*, even a wide, starts the over and locks picks.
    if not s["started"]:
        s.update(started=True, over=s["legal"] // 6 + 1, recent=[], overRuns=0)
        s["overTotals"].append(0)
    s["recent"].append(result)
    s["overRuns"] += runs
    s["overTotals"][-1] = s["overRuns"]
    s["runs"] += runs
    s["extras"] += wide
    s["legal"] += not wide
    overs, balls = divmod(s["legal"], 6)
    s["overs"] = f"{overs}.{balls}"
    s["rate"] = round(6 * s["runs"] / s["legal"], 2) if s["legal"] else 0

    bat = s["bat"][batter]
    if not wide:
        bat[0] += runs
        bat[1] += 1
        bat[2] += result == "4"
        bat[3] += result == "6"
    bowl = s["bowl"].setdefault(bowler, [0, 0, 0, 0])
    bowl[0] += not wide
    bowl[1] += runs
    bowl[2] += wicket
    bowl[3] += runs == 0

    s["wickets"] += wicket
    s["remaining"] = MAX_BALLS - s["legal"]
    if s["target"] is not None:
        s["need"] = max(0, s["target"] - s["runs"])
    s["done"] = s["remaining"] == 0 or s["wickets"] == 10 or s["need"] == 0
    s["requiredRate"] = (
        round(s["need"] * 6 / s["remaining"], 2)
        if s["need"] is not None and not s["done"] else None
    )
    s["resultText"] = _result(s)

    if wicket:
        s["fall"].append([s["runs"], s["overs"], batter])
        s["partnership"] = [0, 0]
        if not s["done"]:
            incoming = s["wickets"] + 1
            s["pair"][0] = incoming
            s["bat"][lineup[incoming]] = [0, 0, 0, 0]
    else:
        s["partnership"][0] += runs
        s["partnership"][1] += not wide
        if not wide and runs % 2:
            s["pair"].reverse()
    if not wide and balls == 0:
        s["started"] = False
        s["pair"].reverse()
    s["crease"] = [] if s["done"] else [lineup[i] for i in s["pair"]]
    s["nextBowler"] = None if s["done"] else _bowler(s["innings"], s["legal"])
    s.update(batter=batter, bowler=bowler, result=result,
             commentary=f"{bowler} to {batter}, {_phrases[result]}")
    return s


def hydrate(history):
    """Enrich a legacy snapshot from ordered rows including the whole innings.

    Preserve metadata such as the last commentary, sequence and timestamp.
    Reject incomplete history rather than quietly altering a persisted score.
    """
    state = {}
    for row in history:
        if not state or (state["game"], state["innings"]) != (row["game"], row["innings"]):
            state = fresh(row["game"], row["innings"], row.get("target"))
        advance(state, row["result"])
    if not state:
        return {}
    if any(state[k] != row[k] for k in ("runs", "wickets", "legal")):
        raise ValueError("Cannot reconstruct innings from incomplete history")
    return {**row, **state, "commentary": row.get("commentary", state["commentary"])}
