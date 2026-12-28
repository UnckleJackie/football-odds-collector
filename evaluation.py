"""Сравнение прогнозов со счётом (эвристика и структурированное)."""


def evaluate_prediction(prediction_text, home_goals, away_goals):
    """Сравнить текст прогноза со счётом. Вернуть 'win'/'lose'/'unknown'."""
    text = prediction_text.lower().strip()
    total = home_goals + away_goals

    if any(k in text for k in ["п1", "home", "победа хозяев"]) or text == "1":
        return "win" if home_goals > away_goals else "lose"
    if any(k in text for k in ["п2", "away", "победа гостей"]) or text == "2":
        return "win" if away_goals > home_goals else "lose"
    if text in ("x", "х") or "draw" in text or "ничья" in text:
        return "win" if home_goals == away_goals else "lose"
    if any(k in text for k in ["over 2.5", "тб 2.5", "тотал больше 2.5"]):
        return "win" if total > 2.5 else "lose"
    if any(k in text for k in ["under 2.5", "тм 2.5", "тотал меньше 2.5"]):
        return "win" if total < 2.5 else "lose"
    return "unknown"


def evaluate_structured(market, value_name, home_goals, away_goals):
    """Структурированное сравнение прогноза со счётом.

    Returns:
        'win', 'lose', 'void' или 'unknown'.
    """
    total = home_goals + away_goals

    if market == "Match Winner":
        if value_name == "Home":
            return "win" if home_goals > away_goals else "lose"
        if value_name == "Draw":
            return "win" if home_goals == away_goals else "lose"
        if value_name == "Away":
            return "win" if away_goals > home_goals else "lose"

    elif market == "Double Chance":
        if value_name in ("Home/Draw", "1X"):
            return "win" if home_goals >= away_goals else "lose"
        if value_name in ("Draw/Away", "X2"):
            return "win" if away_goals >= home_goals else "lose"
        if value_name in ("Home/Away", "12"):
            return "win" if home_goals != away_goals else "lose"

    elif market == "Goals Over/Under":
        try:
            if value_name.startswith("Over "):
                line = float(value_name.split()[1])
                return "win" if total > line else "lose"
            if value_name.startswith("Under "):
                line = float(value_name.split()[1])
                return "win" if total < line else "lose"
        except (ValueError, IndexError):
            return "unknown"

    elif market == "Asian Handicap":
        parts = value_name.split()
        if len(parts) != 2:
            return "unknown"
        team, handicap_str = parts
        try:
            handicap = float(handicap_str)
        except ValueError:
            return "unknown"
        if abs(handicap * 2 - round(handicap * 2)) > 1e-6:
            return "unknown"
        if team == "Home":
            ours, theirs = home_goals + handicap, away_goals
        elif team == "Away":
            ours, theirs = away_goals + handicap, home_goals
        else:
            return "unknown"
        if ours > theirs:
            return "win"
        elif ours < theirs:
            return "lose"
        else:
            return "void"

    return "unknown"