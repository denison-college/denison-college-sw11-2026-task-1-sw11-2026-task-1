"""
Unit tests for minesweeper game logic.

Run with:  pytest tests.py -v
"""

import sys
import unittest.mock as mock

# Curses requires a real terminal. Patch it before importing game so the
# module-level COLOUR_NAME_MAP assignment doesn't raise in a headless environment.
sys.modules["curses"] = mock.MagicMock()

import numpy as np
import pytest
import game


# Aliases for brevity
CELL_HIDDEN       = game.CELL_HIDDEN
CELL_MINE         = game.CELL_MINE
CELL_FLAG         = game.CELL_FLAG
CELL_EMPTY        = game.CELL_EMPTY
NEIGHBOUR_OFFSETS = game.NEIGHBOUR_OFFSETS


# =============================================================================
# generate_empty_boards
# =============================================================================

class TestGenerateEmptyBoards:
    def test_data_board_all_empty(self):
        data_board, _ = game.generate_empty_boards((9, 9))
        assert np.all(data_board == CELL_EMPTY)

    def test_visible_board_all_hidden(self):
        _, visible_board = game.generate_empty_boards((9, 9))
        assert np.all(visible_board == CELL_HIDDEN)

    def test_correct_shape_easy(self):
        data_board, visible_board = game.generate_empty_boards((9, 9))
        assert data_board.shape    == (9, 9)
        assert visible_board.shape == (9, 9)

    def test_correct_shape_hard(self):
        data_board, visible_board = game.generate_empty_boards((16, 30))
        assert data_board.shape    == (16, 30)
        assert visible_board.shape == (16, 30)

    def test_boards_are_independent(self):
        """Modifying the data board must not affect the visible board."""
        data_board, visible_board = game.generate_empty_boards((5, 5))
        data_board[0, 0] = CELL_MINE
        assert visible_board[0, 0] == CELL_HIDDEN


# =============================================================================
# place_mines
# =============================================================================

class TestPlaceMines:
    def setup_method(self):
        self.data_board, _ = game.generate_empty_boards((9, 9))

    def test_correct_mine_count(self):
        game.place_mines(self.data_board, 10, 4, 4)
        assert np.count_nonzero(self.data_board == CELL_MINE) == 10

    def test_first_click_is_safe(self):
        game.place_mines(self.data_board, 10, 0, 0)
        assert self.data_board[0, 0] != CELL_MINE

    def test_first_click_neighbours_are_safe(self):
        game.place_mines(self.data_board, 10, 4, 4)
        for row_offset, col_offset in NEIGHBOUR_OFFSETS:
            neighbour_row = 4 + row_offset
            neighbour_col = 4 + col_offset
            if 0 <= neighbour_row < 9 and 0 <= neighbour_col < 9:
                assert self.data_board[neighbour_row, neighbour_col] != CELL_MINE, \
                    f"Neighbour ({neighbour_row},{neighbour_col}) of first click should not be a mine"

    def test_adjacent_counts_are_correct(self):
        """Every non-mine cell must report the exact number of surrounding mines."""
        game.place_mines(self.data_board, 10, 0, 0)
        rows, cols = self.data_board.shape
        for row in range(rows):
            for col in range(cols):
                if self.data_board[row, col] == CELL_MINE:
                    continue
                real_count = sum(
                    1
                    for row_offset, col_offset in NEIGHBOUR_OFFSETS
                    if 0 <= row + row_offset < rows
                    and 0 <= col + col_offset < cols
                    and self.data_board[row + row_offset, col + col_offset] == CELL_MINE
                )
                expected = str(real_count) if real_count > 0 else CELL_EMPTY
                assert self.data_board[row, col] == expected, \
                    f"Cell ({row},{col}): expected '{expected}', got '{self.data_board[row, col]}'"

    def test_zero_mine_cells_use_cell_empty_not_string_zero(self):
        """Cells with no adjacent mines must be CELL_EMPTY, not '0'."""
        game.place_mines(self.data_board, 10, 4, 4)
        rows, cols = self.data_board.shape
        for row in range(rows):
            for col in range(cols):
                assert self.data_board[row, col] != '0', \
                    f"Cell ({row},{col}) contains '0' instead of CELL_EMPTY"

    def test_crowded_board_fallback(self):
        """When the board is too small to honour the full safety zone, only the
        clicked cell itself is protected."""
        small_board, _ = game.generate_empty_boards((3, 3))
        game.place_mines(small_board, 8, 1, 1)
        assert np.count_nonzero(small_board == CELL_MINE) == 8
        assert small_board[1, 1] != CELL_MINE

    @pytest.mark.parametrize("difficulty,expected_mines", [
        (1, 10),
        (2, 40),
        (3, 99),
    ])
    def test_mine_counts_match_difficulty(self, difficulty, expected_mines):
        rows, cols = game.DIFFICULTY_SIZES[difficulty]
        board, _   = game.generate_empty_boards((rows, cols))
        game.place_mines(board, expected_mines, 0, 0)
        assert np.count_nonzero(board == CELL_MINE) == expected_mines

    def test_mine_placement_is_random(self):
        """Two independent placements should (almost certainly) differ."""
        board_a, _ = game.generate_empty_boards((9, 9))
        board_b, _ = game.generate_empty_boards((9, 9))
        game.place_mines(board_a, 10, 4, 4)
        game.place_mines(board_b, 10, 4, 4)
        assert not np.array_equal(board_a == CELL_MINE, board_b == CELL_MINE)


# =============================================================================
# reveal_tile
# =============================================================================

class TestRevealTile:
    def _board_with_single_mine(self):
        """5×5 board with a mine at (2,2); surrounding ring is '1', rest is ' '."""
        data_board, visible_board = game.generate_empty_boards((5, 5))
        data_board[2, 2] = CELL_MINE
        for row in range(5):
            for col in range(5):
                if data_board[row, col] == CELL_MINE:
                    continue
                count = sum(
                    1 for row_offset, col_offset in NEIGHBOUR_OFFSETS
                    if 0 <= row + row_offset < 5
                    and 0 <= col + col_offset < 5
                    and data_board[row + row_offset, col + col_offset] == CELL_MINE
                )
                data_board[row, col] = str(count) if count > 0 else CELL_EMPTY
        return data_board, visible_board

    def test_numbered_tile_is_revealed(self):
        data_board, visible_board = self._board_with_single_mine()
        game.reveal_tile(data_board, visible_board, 1, 1)
        assert visible_board[1, 1] == '1'

    def test_numbered_tile_does_not_flood_fill(self):
        """Revealing a numbered cell must not cascade to its neighbours."""
        data_board, visible_board = self._board_with_single_mine()
        game.reveal_tile(data_board, visible_board, 1, 1)
        assert np.count_nonzero(visible_board != CELL_HIDDEN) == 1

    def test_empty_tile_flood_fills(self):
        """Revealing an empty cell must cascade through all connected empty cells."""
        data_board, visible_board = self._board_with_single_mine()
        game.reveal_tile(data_board, visible_board, 0, 0)
        # Mine stays hidden; the clicked empty cell is now revealed
        assert visible_board[2, 2] == CELL_HIDDEN
        assert visible_board[0, 0] != CELL_HIDDEN

    def test_already_revealed_tile_is_not_re_revealed(self):
        data_board, visible_board = self._board_with_single_mine()
        visible_board[1, 1] = '1'
        game.reveal_tile(data_board, visible_board, 1, 1)
        assert visible_board[1, 1] == '1'

    def test_flagged_tile_is_not_revealed(self):
        data_board, visible_board = self._board_with_single_mine()
        visible_board[1, 1] = CELL_FLAG
        game.reveal_tile(data_board, visible_board, 1, 1)
        assert visible_board[1, 1] == CELL_FLAG

    def test_fully_empty_board_reveals_everything(self):
        data_board    = np.full((5, 5), CELL_EMPTY,  dtype=object)
        visible_board = np.full((5, 5), CELL_HIDDEN, dtype=object)
        game.reveal_tile(data_board, visible_board, 0, 0)
        assert np.all(visible_board != CELL_HIDDEN)


# =============================================================================
# reveal_all_mines
# =============================================================================

class TestRevealAllMines:
    def test_all_mines_become_visible(self):
        data_board, visible_board = game.generate_empty_boards((5, 5))
        data_board[0, 0] = CELL_MINE
        data_board[4, 4] = CELL_MINE
        game.reveal_all_mines(data_board, visible_board)
        assert visible_board[0, 0] == CELL_MINE
        assert visible_board[4, 4] == CELL_MINE

    def test_non_mine_cells_stay_hidden(self):
        data_board, visible_board = game.generate_empty_boards((3, 3))
        data_board[1, 1] = CELL_MINE
        game.reveal_all_mines(data_board, visible_board)
        # Every cell except (1,1) should still be hidden
        for row in range(3):
            for col in range(3):
                if (row, col) != (1, 1):
                    assert visible_board[row, col] == CELL_HIDDEN


# =============================================================================
# check_win_condition
# =============================================================================

class TestCheckWinCondition:
    def test_win_when_only_mine_cells_remain_hidden(self):
        visible_board = np.array([
            ['1', '1', CELL_HIDDEN],
            ['1', '1', CELL_HIDDEN],
        ], dtype=object)
        assert game.check_win_condition(visible_board, total_mines=2)

    def test_win_when_mines_are_flagged(self):
        visible_board = np.array([
            ['1', '1', CELL_FLAG],
            ['1', '1', CELL_FLAG],
        ], dtype=object)
        assert game.check_win_condition(visible_board, total_mines=2)

    def test_no_win_when_safe_cells_still_hidden(self):
        visible_board = np.array([
            ['1', CELL_HIDDEN, CELL_HIDDEN],
            ['1', '1',         CELL_HIDDEN],
        ], dtype=object)
        assert not game.check_win_condition(visible_board, total_mines=1)

    def test_no_win_on_fresh_board(self):
        _, visible_board = game.generate_empty_boards((9, 9))
        assert not game.check_win_condition(visible_board, total_mines=10)


# =============================================================================
# handle_flag
# =============================================================================

class TestHandleFlag:
    def test_flag_placed_on_hidden_cell(self):
        _, visible_board = game.generate_empty_boards((5, 5))
        game.handle_flag(visible_board, 0, 0, current_flags=0, total_mines=5)
        assert visible_board[0, 0] == CELL_FLAG

    def test_flag_removed_on_second_press(self):
        _, visible_board = game.generate_empty_boards((5, 5))
        visible_board[0, 0] = CELL_FLAG
        game.handle_flag(visible_board, 0, 0, current_flags=1, total_mines=5)
        assert visible_board[0, 0] == CELL_HIDDEN

    def test_flag_not_placed_when_limit_reached(self):
        _, visible_board = game.generate_empty_boards((5, 5))
        game.handle_flag(visible_board, 0, 0, current_flags=5, total_mines=5)
        assert visible_board[0, 0] == CELL_HIDDEN

    def test_flag_not_placed_on_revealed_cell(self):
        _, visible_board = game.generate_empty_boards((5, 5))
        visible_board[0, 0] = '2'
        game.handle_flag(visible_board, 0, 0, current_flags=0, total_mines=5)
        assert visible_board[0, 0] == '2'


# =============================================================================
# handle_reveal
# =============================================================================

class TestHandleReveal:
    def _make_boards(self, mine_pos=(0, 0)):
        """3×3 board with a single mine at mine_pos and correct adjacent counts."""
        data_board, visible_board = game.generate_empty_boards((3, 3))
        data_board[mine_pos] = CELL_MINE
        for row in range(3):
            for col in range(3):
                if data_board[row, col] == CELL_MINE:
                    continue
                count = sum(
                    1 for ro, co in NEIGHBOUR_OFFSETS
                    if 0 <= row+ro < 3 and 0 <= col+co < 3
                    and data_board[row+ro, col+co] == CELL_MINE
                )
                data_board[row, col] = str(count) if count > 0 else CELL_EMPTY
        return data_board, visible_board

    def test_hitting_a_mine_returns_game_over(self):
        data_board, visible_board = self._make_boards(mine_pos=(0, 0))
        game_over, _, message = game.handle_reveal(
            data_board, visible_board, 0, 0, total_mines=1, start_time=0
        )
        assert game_over
        assert "Game Over" in message

    def test_hitting_a_mine_reveals_all_mines(self):
        data_board, visible_board = self._make_boards(mine_pos=(0, 0))
        game.handle_reveal(data_board, visible_board, 0, 0, total_mines=1, start_time=0)
        assert visible_board[0, 0] == CELL_MINE

    def test_safe_reveal_returns_no_game_over(self):
        """Revealing a numbered (non-flood-filling) safe cell while other safe
        cells remain hidden should not end the game."""
        # Place mines at two corners so (1,1) is a '2' — it won't flood-fill,
        # and many safe cells remain hidden after revealing it.
        data_board, visible_board = game.generate_empty_boards((3, 3))
        data_board[0, 0] = game.CELL_MINE
        data_board[0, 2] = game.CELL_MINE
        for row in range(3):
            for col in range(3):
                if data_board[row, col] == game.CELL_MINE:
                    continue
                count = sum(
                    1 for ro, co in game.NEIGHBOUR_OFFSETS
                    if 0 <= row+ro < 3 and 0 <= col+co < 3
                    and data_board[row+ro, col+co] == game.CELL_MINE
                )
                data_board[row, col] = str(count) if count > 0 else game.CELL_EMPTY
        # (1,1) is adjacent to both mines → value '2', no flood-fill
        assert data_board[1, 1] == '2'
        game_over, _, _ = game.handle_reveal(
            data_board, visible_board, 1, 1, total_mines=2, start_time=0
        )
        assert not game_over

    def test_win_detected_when_last_safe_cell_revealed(self):
        """Single-mine 2×2 board; reveal the one non-mine cell that triggers a win."""
        data_board, visible_board = game.generate_empty_boards((2, 2))
        data_board[0, 0] = CELL_MINE
        data_board[0, 1] = '1'
        data_board[1, 0] = '1'
        data_board[1, 1] = '1'
        # Pre-reveal two of the three safe cells
        visible_board[0, 1] = '1'
        visible_board[1, 0] = '1'
        game_over, _, message = game.handle_reveal(
            data_board, visible_board, 1, 1, total_mines=1, start_time=0
        )
        assert game_over
        assert "Win" in message

    def test_already_revealed_cell_does_nothing(self):
        data_board, visible_board = self._make_boards(mine_pos=(0, 0))
        visible_board[2, 2] = data_board[2, 2]  # already revealed
        original = visible_board.copy()
        game_over, _, _ = game.handle_reveal(
            data_board, visible_board, 2, 2, total_mines=1, start_time=0
        )
        assert not game_over
        assert np.array_equal(visible_board, original)


# =============================================================================
# NEIGHBOUR_OFFSETS constant
# =============================================================================

class TestNeighbourOffsets:
    def test_exactly_eight_offsets(self):
        assert len(NEIGHBOUR_OFFSETS) == 8

    def test_self_offset_not_included(self):
        assert (0, 0) not in NEIGHBOUR_OFFSETS

    def test_all_offsets_are_unit_steps(self):
        for row_offset, col_offset in NEIGHBOUR_OFFSETS:
            assert row_offset in (-1, 0, 1)
            assert col_offset in (-1, 0, 1)

    def test_offsets_cover_all_eight_directions(self):
        expected = {(-1,-1), (-1,0), (-1,1), (0,-1), (0,1), (1,-1), (1,0), (1,1)}
        assert set(NEIGHBOUR_OFFSETS) == expected


# =============================================================================
# Difficulty constants
# =============================================================================

class TestDifficultyConstants:
    @pytest.mark.parametrize("difficulty", [1, 2, 3])
    def test_size_defined_for_every_difficulty(self, difficulty):
        assert difficulty in game.DIFFICULTY_SIZES

    @pytest.mark.parametrize("difficulty", [1, 2, 3])
    def test_mine_count_defined_for_every_difficulty(self, difficulty):
        assert difficulty in game.DIFFICULTY_MINE_COUNTS

    def test_mine_count_less_than_board_cells(self):
        for difficulty in [1, 2, 3]:
            rows, cols = game.DIFFICULTY_SIZES[difficulty]
            mines      = game.DIFFICULTY_MINE_COUNTS[difficulty]
            assert mines < rows * cols, \
                f"Difficulty {difficulty}: {mines} mines >= {rows * cols} cells"