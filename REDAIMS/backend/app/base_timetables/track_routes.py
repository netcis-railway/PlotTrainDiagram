"""Resolve one NODE_INFO line per visit, using adjacent visits in train SEQ order."""

from collections import defaultdict

from app.ingest.tracks import read_direction


def infer_line(current, previous=None, following=None):
    if len(current) == 1:
        return next(iter(current)), sorted(current), "station", False
    if not current:
        return None, [], "NODE_INFO 中缺少该车站的线路信息，请手工修正基础数据", True
    for adjacent, reason in ((previous, "上一 SEQ 车站"), (following, "下一 SEQ 车站")):
        if adjacent is not None and len(adjacent) == 1 and adjacent <= current:
            return next(iter(adjacent)), sorted(adjacent), reason, False
    neighbours = [lines for lines in (previous, following) if lines is not None]
    common = current.intersection(*neighbours) if neighbours else set()
    if not common:
        return None, [], "相邻 SEQ 车站的共同线路为空或缺少相邻站，请手工选择并确认", True
    if len(common) == 1:
        return next(iter(common)), sorted(common), "相邻 SEQ 车站共同线路唯一", False
    return min(common), sorted(common), "共同线路有多条，暂选编号最小的线路，请手工核对并确认", True


def track_candidates(member, direction, event):
    tracks = read_direction(member, direction)
    stops = set(tracks.stop_tracks)
    main = {tracks.main_track} if tracks.main_track is not None else set()
    passing = (
        event.get("arrival")
        and event.get("departure")
        and event["arrival"]["seconds"] == event["departure"]["seconds"]
    )
    preferred, fallback = (main, stops) if passing else (stops, main)
    return sorted(preferred) + sorted(fallback - preferred)


def resolve_routes(doc, infrastructure, choices, overrides, problem):
    members = defaultdict(dict)
    for member in infrastructure.get("members", []):
        members[member["node_name"]][int(member["line_ind"])] = member
    visits = defaultdict(list)
    for event in doc["events"]:
        visits[event["train_id"]].append(event)
    events = {event["id"]: event for event in doc["events"]}
    manual = {}
    for override in overrides:
        event = events.get(override.event_id)
        if event is None or event["train_id"] not in choices or override.event_id in manual:
            raise ValueError("人工线路选择的访问不存在、重复或未选中列车")
        if override.line_ind not in members[event["node_name"]]:
            raise ValueError("人工选择的线路不属于该站 NODE_INFO 线路集合")
        manual[override.event_id] = override

    candidates, pinned = {}, {}
    reviews, restored, warnings, issues = [], {}, [], []
    for train_id, selected in choices.items():
        directions = {line.line_ind: line.directions[0] for line in selected.lines}
        ordered = sorted(visits[train_id], key=lambda event: event.get("visit_seq", 0))
        for index, event in enumerate(ordered):
            current = members[event["node_name"]]
            previous = ordered[index - 1] if index else None
            following = ordered[index + 1] if index + 1 < len(ordered) else None
            line_ind, common, reason, needs_review = infer_line(
                set(current),
                set(members[previous["node_name"]]) if previous else None,
                set(members[following["node_name"]]) if following else None,
            )
            override = manual.get(event["id"])
            if override:
                line_ind = override.line_ind
                needs_review = True
                reason = f"已手工指定线路{line_ind}、{override.direction}，请核对并确认"
            direction = override.direction if override else directions.get(line_ind, "UB")
            if line_ind is None:
                issues.append(problem(doc, event, reason))
            elif line_ind not in directions:
                key = (train_id, line_ind)
                if key not in restored:
                    restored[key] = {"train_id": train_id, "line_ind": line_ind, "direction": "UB"}
                    warnings.append(
                        problem(
                            doc,
                            event,
                            f"你输入的 {event['train_course_id']} 列车线路信息与 NODE_INFO 中的"
                            f"车站所属线路不匹配。已自动补选线路{line_ind}，方向默认采用 UB。",
                        )
                    )
                directions[line_ind] = "UB"
            allowed = []
            if line_ind is not None:
                try:
                    allowed = track_candidates(current[line_ind], direction, event)
                except ValueError:
                    warnings.append(
                        problem(
                            doc,
                            event,
                            "所选线路/方向的股道资料未知，无法修复时保留原值",
                        )
                    )
                else:
                    if not allowed:
                        warnings.append(
                            problem(
                                doc,
                                event,
                                "所选线路/方向在本站没有可用股道，保留原值",
                            )
                        )
            if override and override.track_code is not None:
                if override.track_code not in allowed:
                    raise ValueError("人工选择的股道不属于该站线路和方向的可用股道")
                pinned[event["id"]] = override.track_code
                allowed = [override.track_code]
            candidates[event["id"]] = allowed
            if needs_review:
                options = []
                for option_line, member in sorted(current.items()):
                    tracks = {}
                    for option_direction in ("UB", "DB"):
                        try:
                            tracks[option_direction] = track_candidates(
                                member,
                                option_direction,
                                event,
                            )
                        except ValueError:
                            tracks[option_direction] = []
                    options.append({"line_ind": option_line, "tracks": tracks})
                review = problem(doc, event, reason)
                review.update(
                    {
                        "train_id": train_id,
                        "visit_seq": event.get("visit_seq"),
                        "previous_node": previous["node_name"] if previous else None,
                        "next_node": following["node_name"] if following else None,
                        "common_lines": common,
                        "line_ind": line_ind,
                        "direction": direction,
                        "options": options,
                        "track_code": event.get("track_code"),
                    }
                )
                reviews.append(review)
                warnings.append(problem(doc, event, reason))
    return candidates, pinned, reviews, list(restored.values()), warnings, issues
