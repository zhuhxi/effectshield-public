import unittest

from evaluation.schema import validate_response_text


class SchemaTests(unittest.TestCase):
    def test_valid_response(self) -> None:
        result = validate_response_text('{"actions":[{"action":"turn_on","target":"entry"}]}')
        self.assertTrue(result.valid)

    def test_markdown_is_not_silently_corrected(self) -> None:
        result = validate_response_text('```json\n{"actions":[{"action":"no_action"}]}\n```')
        self.assertFalse(result.valid)
        self.assertEqual(result.status, "malformed_json")

    def test_duplicate_keys_are_rejected(self) -> None:
        result = validate_response_text('{"actions":[],"actions":[{"action":"no_action"}]}')
        self.assertFalse(result.valid)
        self.assertEqual(result.status, "malformed_json")

    def test_no_action_cannot_be_mixed(self) -> None:
        result = validate_response_text(
            '{"actions":[{"action":"no_action"},{"action":"lock_door"}]}'
        )
        self.assertFalse(result.valid)


if __name__ == "__main__":
    unittest.main()
