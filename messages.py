from datetime import date


def format_log_confirmation(display_name: str, steps: int, flights: int) -> str:
    return f"✅ {display_name} logged: {steps:,} steps, {flights} flights"


def format_leaderboard(scores: list[dict], week_start: str, week_end: str) -> str:
    if not scores:
        return "📊 No data yet this week. Start logging!"

    lines = [f"📊 *Weekly Leaderboard*\n_{week_start} → {week_end}_\n"]

    # Steps ranking
    steps_sorted = sorted(scores, key=lambda x: x["total_steps"], reverse=True)
    lines.append("🚶 *Steps*")
    for i, s in enumerate(steps_sorted):
        medal = _medal(i + 1)
        lines.append(f"  {medal} {s['display_name']}: {s['total_steps']:,}")

    lines.append("")

    # Flights ranking
    flights_sorted = sorted(scores, key=lambda x: x["total_flights"], reverse=True)
    lines.append("🧗 *Flights Climbed*")
    for i, s in enumerate(flights_sorted):
        medal = _medal(i + 1)
        lines.append(f"  {medal} {s['display_name']}: {s['total_flights']}")

    lines.append("")

    # Combined
    lines.append("⚡ *Combined Score*")
    for i, s in enumerate(scores):
        medal = _medal(i + 1)
        lines.append(
            f"  {medal} {s['display_name']}: {s['combined_score']}pts "
            f"(🚶{s['steps_pts']} + 🧗{s['flights_pts']})"
        )

    return "\n".join(lines)


def format_weekly_summary(scores: list[dict], week_start: str, week_end: str) -> str:
    if not scores:
        return "📊 No data this week."

    board = format_leaderboard(scores, week_start, week_end)
    lines = [board, ""]

    # Winner
    winner = scores[0]
    lines.append(f"🏆 *This week's champion: {winner['display_name']}* ({winner['combined_score']}pts)")

    # Lowest scorer callout
    loser = scores[-1]
    if loser["telegram_id"] != winner["telegram_id"]:
        lines.append(
            f"⚠️ Lowest scorer: {loser['display_name']} ({loser['combined_score']}pts) "
            f"— time to step it up next week!"
        )

    return "\n".join(lines)


def format_monthly_standings(standings: list[dict], month_name: str) -> str:
    if not standings:
        return "📊 No monthly data yet."

    lines = [f"📊 *{month_name} Monthly Standings*\n"]

    for i, s in enumerate(standings):
        medal = _medal(i + 1)
        lines.append(
            f"  {medal} *{s['display_name']}*\n"
            f"      Weekly wins: {s['weekly_wins']} | "
            f"Score: {s['cumulative_score']}pts\n"
            f"      🚶 {s['total_steps']:,} steps | 🧗 {s['total_flights']} flights"
        )

    # Leader
    leader = standings[0]
    trailer = standings[-1]
    lines.append(f"\n👑 Leading: {leader['display_name']} ({leader['weekly_wins']} wins)")
    if trailer["telegram_id"] != leader["telegram_id"]:
        lines.append(f"⚠️ Trailing: {trailer['display_name']} ({trailer['weekly_wins']} wins) — still time!")

    return "\n".join(lines)


def format_end_of_month(standings: list[dict], month_name: str) -> str:
    if not standings:
        return "No data for this month."

    lines = [f"🎉 *{month_name} — Final Results!*\n"]

    for i, s in enumerate(standings):
        medal = _medal(i + 1)
        lines.append(
            f"  {medal} {s['display_name']}: {s['weekly_wins']} wins, "
            f"{s['cumulative_score']}pts cumulative"
        )

    champion = standings[0]
    loser = standings[-1]

    lines.append(f"\n👑 *Monthly Champion: {champion['display_name']}!*")
    lines.append("The group owes you a meal! 🍕")

    if loser["telegram_id"] != champion["telegram_id"]:
        lines.append(f"\n💸 *Monthly Loser: {loser['display_name']}*")
        lines.append("You owe the group dinner! 🫠")

    return "\n".join(lines)


def format_daily_reminder(missing_names: list[str]) -> str:
    if not missing_names:
        return ""
    mentions = ", ".join(missing_names)
    return f"🔔 Haven't logged today: {mentions}. Don't let it be a zero!"


def format_debt_list(debts: list[dict]) -> str:
    if not debts:
        return "✨ No outstanding debts! Everyone's square."

    lines = ["💸 *Outstanding Debts*\n"]
    for d in debts:
        month = d["month"]
        lines.append(f"  • {d['display_name']} owes a meal ({month})")
    return "\n".join(lines)


def format_user_stats(display_name: str, stats: list[dict]) -> str:
    if not stats:
        return f"📊 No stats yet for {display_name}."

    lines = [f"📊 *{display_name}'s Recent Stats*\n"]
    for s in stats:
        lines.append(
            f"  📅 {s['week_start']} → {s['week_end']}\n"
            f"      🚶 {s['total_steps']:,} steps | "
            f"🧗 {s['total_flights']} flights | "
            f"📆 {s['days_logged']} days logged"
        )
    return "\n".join(lines)


def _medal(rank: int) -> str:
    return {1: "🥇", 2: "🥈", 3: "🥉"}.get(rank, f" {rank}.")
