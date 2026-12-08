#!/usr/bin/env bash
# paper.sh - one command to run the paper trade (Freqtrade dry-run bots + benchmarks).
#
# Works from the Deck's own terminal (Konsole, "host") or from inside the `dev` box:
# it forwards each job to the side that can do it. See doc/step3-paper-trade.md.
#
#   scripts/paper.sh install              once: secrets, stock strategy, start-on-login services
#   scripts/paper.sh start|stop|restart [bot]   all bots, or one (e.g. neuroevo)
#   scripts/paper.sh status               is each bot up, and how is it doing
#   scripts/paper.sh logs <bot>           follow one bot's log (Ctrl+C to leave)
#   scripts/paper.sh report               write the full comparison report now (runs Mondays 08:00)
#   scripts/paper.sh summary              write the short daily summary now (runs daily 05:20)
#   scripts/paper.sh publish-setup        once: push reports and summaries to the paper-reports branch
#   scripts/paper.sh uninstall            stop everything and remove the services
#
# Words used below:
#   host      = SteamOS itself, outside the box
#   box       = the Ubuntu `dev` Distrobox, where Python and Freqtrade live
#   systemd   = the Linux service manager. "--user" services start when the deck user
#               logs in (the Deck logs in by itself at boot) and restart a bot if it crashes
#   unit      = one systemd service or timer file
#   pidfile   = file holding a running bot's process number, so it can be stopped cleanly
#   worktree  = a second checkout of the same Git repo in another folder; the reports
#               branch lives in user_data/paper/publish so the main folder stays on main
set -euo pipefail

BOTS=(neuroevo buyhold trend50 breakout sample neuroevo-slow neuroevo-reentry)
BOX=dev
PROJECT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PAPER_DIR="$PROJECT/user_data/paper"
PUBLISH_DIR="$PAPER_DIR/publish"     # worktree of the paper-reports branch
UNIT_DIR="$HOME/.config/systemd/user"

in_box() { [ -f /run/.containerenv ] || [ -f /.dockerenv ]; }
on_host() { if in_box; then distrobox-host-exec "$@"; else "$@"; fi; }
in_the_box() {
    if in_box; then "$@"; else distrobox enter -T "$BOX" -- "$@"; fi
}
units_for() {   # "all" (or nothing) -> every bot's service; else that bot's
    if [ -z "${1:-}" ] || [ "$1" = all ]; then
        printf 'paper-bot@%s.service ' "${BOTS[@]}"
    else
        printf 'paper-bot@%s.service' "$1"
    fi
}

venv() { cd "$PROJECT"; source .venv/bin/activate; }

case "${1:-help}" in
  run)        # used by systemd, inside the box: run one bot in the foreground
    bot="$2"; venv; mkdir -p "$PAPER_DIR" user_data/logs
    # Start the bots 10 s apart so they don't all ask Kraken for history at once
    for i in "${!BOTS[@]}"; do [ "${BOTS[$i]}" = "$bot" ] && sleep $(( i * 10 )); done
    echo $$ > "$PAPER_DIR/$bot.pid"   # exec keeps this process number for freqtrade
    exec freqtrade trade \
        -c config/config.example.json -c config/paper/common.json \
        -c "config/paper/$bot.json" -c config/paper/api-server.json -c "$PAPER_DIR/api.json" \
        --logfile "user_data/logs/paper-$bot.log"
    ;;
  kill)       # used by systemd on stop, inside the box: ask one bot to shut down cleanly
    pidfile="$PAPER_DIR/$2.pid"
    if [ -f "$pidfile" ]; then
        pid="$(cat "$pidfile")"
        kill -TERM "$pid" 2>/dev/null || true
        for _ in $(seq 30); do kill -0 "$pid" 2>/dev/null || break; sleep 1; done
        rm -f "$pidfile"
    fi
    ;;
  snapshot) in_the_box bash -c "cd '$PROJECT' && .venv/bin/python scripts/paper_snapshot.py" ;;
  report|summary)
    flag=""; [ "$1" = summary ] && flag="--summary"
    in_the_box bash -c "cd '$PROJECT' && .venv/bin/python scripts/paper_report.py $flag"
    if [ -d "$PUBLISH_DIR" ]; then "$0" publish "$1"; fi
    ;;
  publish)    # copy the newest report (or summary) into the paper-reports branch and push
    kind="${2:-report}"
    if [ "$kind" = summary ]; then pattern='summary-*.md'; else pattern='[0-9]*.md'; fi
    # shellcheck disable=SC2086  # the pattern must expand here
    newest="$(ls -1 "$PAPER_DIR"/reports/$pattern | sort | tail -n 1)"
    mkdir -p "$PUBLISH_DIR/reports"
    cp "$newest" "$PUBLISH_DIR/reports/"
    cp "$newest" "$PUBLISH_DIR/latest-$kind.md"
    cd "$PUBLISH_DIR"
    git add -A
    # Commit only if something changed (a rerun on the same day may change nothing)
    git diff --cached --quiet || git commit -q -m "Paper trade $kind $(basename "$newest" .md)"
    # A failed push (offline) is retried with the next report: commits pile up locally
    git push -q origin paper-reports || echo "Push failed; will retry with the next report"
    ;;
  publish-setup)
    cd "$PROJECT"
    if [ ! -d "$PUBLISH_DIR" ]; then
        if git ls-remote --exit-code --heads origin paper-reports >/dev/null; then
            git fetch -q origin paper-reports
            git worktree add "$PUBLISH_DIR" paper-reports
        else   # first time: a branch with no history, holding only reports
            git worktree add --orphan -b paper-reports "$PUBLISH_DIR"
        fi
    fi
    echo "Publishing on. Reports go to the paper-reports branch from the next 'report'."
    ;;
  status)   in_the_box bash -c "cd '$PROJECT' && .venv/bin/python scripts/paper_snapshot.py --print-only" ;;
  logs)     tail -n 50 -F "$PROJECT/user_data/logs/paper-$2.log" ;;
  install)
    mkdir -p "$PAPER_DIR/reports"
    if [ ! -f "$PAPER_DIR/api.json" ]; then
        # Password for the bots' local web API (used by the report and later the
        # Cardputer). Random, kept only on the Deck, never in Git.
        rnd() { head -c 24 /dev/urandom | base64 | tr -d '/+='; }
        cat > "$PAPER_DIR/api.json" <<JSON
{"api_server": {"username": "paper", "password": "$(rnd)",
                "jwt_secret_key": "$(rnd)", "ws_token": "$(rnd)"}}
JSON
        chmod 600 "$PAPER_DIR/api.json"
    fi
    # Freqtrade's stock strategy is GPL-3 licensed, so it is not copied into this MIT
    # repo: Freqtrade writes its own copy (sample_strategy.py) here.
    in_the_box bash -c "cd '$PROJECT' && .venv/bin/freqtrade create-userdir --userdir user_data >/dev/null"
    # Save Kraken's last 30 days of candles now, so the weekly backtest has history
    # from before the paper trade started (Kraken's API only goes back 720 candles).
    in_the_box bash -c "cd '$PROJECT' && .venv/bin/python scripts/paper_gap.py --update-only"
    distrobox_bin="$(on_host bash -lc 'command -v distrobox')"
    on_host mkdir -p "$UNIT_DIR"
    for f in "$PROJECT"/scripts/systemd/*; do
        sed -e "s|@DISTROBOX@|$distrobox_bin|g" -e "s|@PROJECT@|$PROJECT|g" -e "s|@BOX@|$BOX|g" \
            "$f" > "$UNIT_DIR/$(basename "$f")"
    done
    on_host systemctl --user daemon-reload
    on_host systemctl --user enable $(units_for all) paper-snapshot.timer paper-report.timer paper-summary.timer
    on_host systemctl --user start paper-snapshot.timer paper-report.timer paper-summary.timer
    echo "Installed. Start the bots with: scripts/paper.sh start"
    ;;
  start|stop|restart)
    # shellcheck disable=SC2046  # several unit names on purpose
    on_host systemctl --user "$1" $(units_for "${2:-all}")
    ;;
  uninstall)
    on_host systemctl --user disable --now $(units_for all) paper-snapshot.timer paper-report.timer paper-summary.timer || true
    for f in "$PROJECT"/scripts/systemd/*; do on_host rm -f "$UNIT_DIR/$(basename "$f")"; done
    on_host systemctl --user daemon-reload
    echo "Services removed. Trades, snapshots and reports stay in user_data/paper/."
    ;;
  *) sed -n '2,16p' "$0" | sed 's/^# \{0,1\}//' ;;
esac
