"""Stand-in for the withheld per-game pause policy: our practice games need none."""


def without_pause(reader):
    return reader


def pause_input_script(game_id):
    return None
