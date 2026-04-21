import curses
import numpy as np
import time

# On Windows, this project needs to be run with the windows-curses package installed.
# Look at all this wonderful documentation. So documented.

DIFFICULTY_SIZES = { #board size for each difficulty value, parsed from main menu.
    1: (9, 9),
    2: (16, 16),
    3: (16, 30),
}
DIFFICULTY_MINE_COUNTS = {
    1: 10,
    2: 40,
    3: 99,
}

# Colour name strings to curses colour constant mappings.
COLOUR_NAME_MAP = {
    "black":   curses.COLOR_BLACK,
    "white":   curses.COLOR_WHITE,
    "red":     curses.COLOR_RED,
    "green":   curses.COLOR_GREEN,
    "yellow":  curses.COLOR_YELLOW,
    "blue":    curses.COLOR_BLUE,
    "magenta": curses.COLOR_MAGENTA,
    "cyan":    curses.COLOR_CYAN,
    # Default colours for number cells 1–8.
    "1": curses.COLOR_CYAN,
    "2": curses.COLOR_GREEN,
    "3": curses.COLOR_RED,
    "4": curses.COLOR_BLUE,
    "5": curses.COLOR_YELLOW,
    "6": curses.COLOR_MAGENTA,
    "7": curses.COLOR_CYAN,
    "8": curses.COLOR_BLACK,
}

# Curses colour-pair indices for special cells.
COLOUR_PAIR_FLAG       = 9
COLOUR_PAIR_MINE       = 10
COLOUR_PAIR_MINE_COUNT = 11

# Cell state constants (Needed to convert from the legacy naming system, though also helps with brevity).
CELL_HIDDEN = 'x'
CELL_MINE   = 'M'
CELL_FLAG   = 'F'
CELL_EMPTY  = ' '

# Neighbour offsets for the 8 cells surrounding any given cell.
NEIGHBOUR_OFFSETS = [
    (row_offset, col_offset)
    for row_offset in [-1, 0, 1]
    for col_offset in [-1, 0, 1]
    if not (row_offset == 0 and col_offset == 0)
]

def generate_empty_boards(board_size):
    """Create a blank data board and a fully-hidden visible board."""
    rows, cols    = board_size
    data_board    = np.full((rows, cols), CELL_EMPTY,  dtype=object)
    visible_board = np.full((rows, cols), CELL_HIDDEN, dtype=object)
    return data_board, visible_board


def place_mines(data_board, mine_count, first_click_row, first_click_col):
    """
    Randomly place mines on the data board, then pre-calculate adjacent
    mine counts for every non-mine cell.

    The first-clicked cell and all its neighbours* will not contain mines.
    """
    rows, cols  = data_board.shape
    total_cells = rows * cols

    # Build the set of cells that must remain free of mines.
    safe_indices = set()
    for row_offset, col_offset in NEIGHBOUR_OFFSETS:
        neighbour_row = first_click_row + row_offset
        neighbour_col = first_click_col + col_offset
        if 0 <= neighbour_row < rows and 0 <= neighbour_col < cols:
            safe_indices.add(neighbour_row * cols + neighbour_col)
    safe_indices.add(first_click_row * cols + first_click_col)

    available_indices = [i for i in range(total_cells) if i not in safe_indices]

    # Fall back to only protecting the clicked cell if the board is too small.
    if len(available_indices) < mine_count:
        available_indices = [
            i for i in range(total_cells)
            if i != first_click_row * cols + first_click_col
        ]

    chosen_indices           = np.random.choice(available_indices, size=mine_count, replace=False)
    mine_rows, mine_cols     = np.unravel_index(chosen_indices, (rows, cols))
    data_board[mine_rows, mine_cols] = CELL_MINE

    # Pre-calculate adjacent mine counts for every non-mine cell.
    for row in range(rows):
        for col in range(cols):
            if data_board[row, col] == CELL_MINE:
                continue
            adjacent_mine_count = sum(
                1
                for row_offset, col_offset in NEIGHBOUR_OFFSETS
                if 0 <= row + row_offset < rows
                and 0 <= col + col_offset < cols
                and data_board[row + row_offset, col + col_offset] == CELL_MINE
            )
            data_board[row, col] = str(adjacent_mine_count) if adjacent_mine_count > 0 else CELL_EMPTY

    return data_board


def reveal_tile(data_board, visible_board, row, col):
    """
    Reveal a single tile. If it is empty, recursively reveal all connected
    empty and numbered neighbours (flood-fill).

    NOTE: Uses recursion. Safe for the current board sizes (max 480 cells,
    well within Python's default recursion limit of 1000). If a larger board
    is ever added, this should be converted to an iterative stack approach to
    avoid hitting the recursion limit.
    """
    if visible_board[row, col] != CELL_HIDDEN:
        return
    visible_board[row, col] = data_board[row, col]
    if data_board[row, col] == CELL_EMPTY:
        board_rows, board_cols = data_board.shape
        for row_offset, col_offset in NEIGHBOUR_OFFSETS:
            neighbour_row = row + row_offset
            neighbour_col = col + col_offset
            if 0 <= neighbour_row < board_rows and 0 <= neighbour_col < board_cols:
                reveal_tile(data_board, visible_board, neighbour_row, neighbour_col)


def reveal_all_mines(data_board, visible_board):
    """Expose every mine on the visible board (called on game over)."""
    mine_rows, mine_cols = np.where(data_board == CELL_MINE)
    visible_board[mine_rows, mine_cols] = CELL_MINE


def check_win_condition(visible_board, total_mines):
    """Return True if only mined cells remain hidden or flagged."""
    hidden_or_flagged = (
        np.count_nonzero(visible_board == CELL_HIDDEN)
        + np.count_nonzero(visible_board == CELL_FLAG)
    )
    return hidden_or_flagged == total_mines


def handle_reveal(data_board, visible_board, cursor_row, cursor_col,
                  total_mines, start_time):
    """
    Process a reveal action on the given cell.

    Returns (game_over: bool, elapsed: float, message: str).
    The caller is responsible for updating mines_placed and start_time.
    """
    cell_state = visible_board[cursor_row, cursor_col]

    # Reveal a hidden cell.
    if cell_state == CELL_HIDDEN:
        if data_board[cursor_row, cursor_col] == CELL_MINE:
            reveal_all_mines(data_board, visible_board)
            elapsed = time.time() - start_time
            return True, elapsed, " Game Over! You hit a mine. Press any key to exit. "

        reveal_tile(data_board, visible_board, cursor_row, cursor_col)
        if check_win_condition(visible_board, total_mines):
            elapsed = time.time() - start_time
            return True, elapsed, f" You Win! All mines cleared in {int(elapsed)}s. Press any key to exit. "

    # Chord-reveal on a numbered cell.
    elif cell_state.isdigit():
        adjacent_flag_count = sum(
            1
            for row_offset, col_offset in NEIGHBOUR_OFFSETS
            if 0 <= cursor_row + row_offset < data_board.shape[0]
            and 0 <= cursor_col + col_offset < data_board.shape[1]
            and visible_board[cursor_row + row_offset, cursor_col + col_offset] == CELL_FLAG
        )

        if adjacent_flag_count == int(cell_state):
            board_rows, board_cols = data_board.shape
            for row_offset, col_offset in NEIGHBOUR_OFFSETS:
                neighbour_row = cursor_row + row_offset
                neighbour_col = cursor_col + col_offset
                if not (0 <= neighbour_row < board_rows and 0 <= neighbour_col < board_cols):
                    continue
                if visible_board[neighbour_row, neighbour_col] != CELL_HIDDEN:
                    continue
                if data_board[neighbour_row, neighbour_col] == CELL_MINE:
                    reveal_all_mines(data_board, visible_board)
                    elapsed = time.time() - start_time
                    return True, elapsed, " Game Over! Press any key to exit. "
                reveal_tile(data_board, visible_board, neighbour_row, neighbour_col)

            if check_win_condition(visible_board, total_mines):
                elapsed = time.time() - start_time
                return True, elapsed, f" You Win! All mines cleared in {int(elapsed)}s. Press any key to exit. "

    return False, 0, ""


def handle_flag(visible_board, cursor_row, cursor_col, current_flags, total_mines):
    """Toggle a flag on the current hidden cell."""
    cell_state = visible_board[cursor_row, cursor_col]
    if cell_state == CELL_HIDDEN and current_flags < total_mines:
        visible_board[cursor_row, cursor_col] = CELL_FLAG
    elif cell_state == CELL_FLAG:
        visible_board[cursor_row, cursor_col] = CELL_HIDDEN


# =============================================================================
# Display
# =============================================================================

def draw_board(stdscr, visible_board, cursor_pos, flags_placed, time_elapsed,
               total_mines, settings):
    """Render the full game board, header, and HUD to the terminal."""
    stdscr.clear()
    rows, cols                      = visible_board.shape
    terminal_height, terminal_width = stdscr.getmaxyx()

    hud_text  = f" Flags: {flags_placed}/{total_mines} | Time: {int(time_elapsed)}s"
    help_text = " Arrows: Move | Enter: Reveal | F: Flag | Q: Quit"
    col_header = "   " + " ".join(f"{col_index:2}" for col_index in range(cols))
    separator  = "   " + "---" * cols

    # Header row (column indices)
    if terminal_height > 0:
        stdscr.addstr(0, 0, col_header[:terminal_width - 1])

    # Separator row
    if terminal_height > 1:
        stdscr.addstr(1, 0, separator[:terminal_width - 1])

    # HUD (flags / timer) — top right
    if terminal_height > 0:
        hud_attr  = curses.color_pair(COLOUR_PAIR_MINE_COUNT)
        hud_x_pos = terminal_width - len(hud_text) - 1 if terminal_width > len(hud_text) else 0
        stdscr.addstr(0, hud_x_pos, hud_text, hud_attr)

    # Help text — either beside the separator or below the board
    if terminal_width > len(help_text) + len(separator):
        stdscr.addstr(1, terminal_width - len(help_text) - 1, help_text)
    elif terminal_height > rows + 2:
        stdscr.addstr(rows + 2, 0, help_text[:terminal_width - 1])

    # Board cells
    for row in range(rows):
        screen_row = row + 2
        if screen_row >= terminal_height:
            break

        stdscr.addstr(screen_row, 0, f"{row:2} |"[:terminal_width - 1])

        for col in range(cols):
            screen_col = 4 + col * 3
            cell_value = visible_board[row, col]

            if cell_value == CELL_FLAG:
                display_char = settings["flag_symbol"]
            elif cell_value == CELL_MINE:
                display_char = settings["mine symbol"]
            else:
                display_char = cell_value

            cell_text = f"{display_char:2}"

            if screen_col + len(cell_text) >= terminal_width:
                break

            if cell_value == CELL_FLAG:
                cell_attr = curses.color_pair(COLOUR_PAIR_FLAG)
            elif cell_value == CELL_MINE:
                cell_attr = curses.color_pair(COLOUR_PAIR_MINE)
            elif cell_value in '12345678':
                cell_attr = curses.color_pair(int(cell_value))
            else:
                cell_attr = curses.A_NORMAL

            if (row, col) == cursor_pos:
                cell_attr |= curses.A_REVERSE

            stdscr.addstr(screen_row, screen_col, cell_text, cell_attr)

    stdscr.refresh()


# =============================================================================
# Entry point (for main.py)
# =============================================================================

def run(difficulty, settings, colours):

    def game_loop(stdscr):
        curses.curs_set(0)
        stdscr.keypad(True)
        stdscr.nodelay(True)
        curses.start_color()

        # Initialise colour pairs for numbered cells (1–8)
        background_colour = COLOUR_NAME_MAP.get(colours.get("background", "black"), curses.COLOR_BLACK)
        for number in range(1, 9):
            foreground_colour = COLOUR_NAME_MAP.get(colours.get(str(number), "white"), curses.COLOR_WHITE)
            curses.init_pair(number, foreground_colour, background_colour)

        # Initialise colour pairs for flags, mines, and the HUD counter
        curses.init_pair(
            COLOUR_PAIR_FLAG,
            COLOUR_NAME_MAP.get(colours.get("flag", "red"), curses.COLOR_RED),
            background_colour,
        )
        curses.init_pair(
            COLOUR_PAIR_MINE,
            COLOUR_NAME_MAP.get(colours.get("mine", "green"), curses.COLOR_GREEN),
            background_colour,
        )
        curses.init_pair(
            COLOUR_PAIR_MINE_COUNT,
            COLOUR_NAME_MAP.get(colours.get("mine_count", "blue"), curses.COLOR_BLUE),
            background_colour,
        )

        # Game state
        total_mines                   = DIFFICULTY_MINE_COUNTS[difficulty]
        data_board, visible_board     = generate_empty_boards(DIFFICULTY_SIZES[difficulty])
        cursor_pos                    = (0, 0)
        game_over                     = False
        mines_placed                  = False
        start_time                    = None
        final_time                    = 0
        message                       = ""

        # Main loop
        while True:
            time_elapsed = time.time() - start_time if start_time else final_time
            flags_placed = np.count_nonzero(visible_board == CELL_FLAG)
            draw_board(stdscr, visible_board, cursor_pos, flags_placed,
                       time_elapsed, total_mines, settings)

            if message:
                stdscr.addstr(data_board.shape[0] + 3, 0, message)
                stdscr.refresh()

            if game_over:
                draw_board(stdscr, visible_board, cursor_pos, flags_placed,
                           final_time, total_mines, settings)
                terminal_height, terminal_width = stdscr.getmaxyx()
                popup_window = curses.newwin(
                    5,
                    len(message) + 4,
                    terminal_height // 2 - 2,
                    (terminal_width - len(message) - 4) // 2,
                )
                popup_window.box()
                popup_window.addstr(2, 2, message)
                popup_window.refresh()
                stdscr.nodelay(False)
                stdscr.getch()
                break

            key = stdscr.getch()
            if key == -1:
                time.sleep(0.05)
                continue

            cursor_row, cursor_col = cursor_pos
            board_rows, board_cols = data_board.shape

            if key == curses.KEY_UP and cursor_row > 0:
                cursor_pos = (cursor_row - 1, cursor_col)
            elif key == curses.KEY_DOWN and cursor_row < board_rows - 1:
                cursor_pos = (cursor_row + 1, cursor_col)
            elif key == curses.KEY_LEFT and cursor_col > 0:
                cursor_pos = (cursor_row, cursor_col - 1)
            elif key == curses.KEY_RIGHT and cursor_col < board_cols - 1:
                cursor_pos = (cursor_row, cursor_col + 1)
            elif key in (curses.KEY_ENTER, 10, 13):
                if not mines_placed:
                    place_mines(data_board, total_mines, cursor_row, cursor_col)
                    mines_placed = True
                    start_time   = time.time()
                game_over, final_time, message = handle_reveal(
                    data_board, visible_board, cursor_row, cursor_col,
                    total_mines, start_time,
                )
            elif key == ord('f'):
                if mines_placed:  # Flags aren't allowed before the first reveal
                    handle_flag(visible_board, cursor_row, cursor_col,
                                flags_placed, total_mines)
            elif key == ord('q'):
                break

    curses.wrapper(game_loop)