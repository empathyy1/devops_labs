"""Проверки правил ввода GameLog без подключения к PostgreSQL."""

import unittest

from pydantic import ValidationError

from lab0.backend.models import GameInput


class GameInputTests(unittest.TestCase):
    def test_title_is_trimmed(self):
        game = GameInput(title="  Elden Ring  ", status="playing")
        self.assertEqual(game.title, "  Elden Ring  ")

    def test_blank_title_is_rejected(self):
        with self.assertRaises(ValidationError):
            GameInput(title="    ", status="planned")

    def test_rating_boundaries(self):
        for value in (1, 10, None):
            with self.subTest(rating=value):
                game = GameInput(title="Portal", status="completed", rating=value)
                self.assertEqual(game.rating, value)

    def test_invalid_ratings_are_rejected(self):
        for value in (0, 11, True, "7"):
            with self.subTest(rating=value), self.assertRaises(ValidationError):
                GameInput(title="Portal", status="completed", rating=value)

    def test_unknown_status_is_rejected(self):
        with self.assertRaises(ValidationError):
            GameInput(title="Portal", status="unknown")


if __name__ == "__main__":
    unittest.main()
