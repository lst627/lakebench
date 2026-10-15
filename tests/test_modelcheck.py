import unittest

from lakebench.modelcheck import check_metadata


class ModelCheckTests(unittest.TestCase):
    def test_reject_gpt_text_only_and_unsupported_effort(self):
        model = {"id": "deepseek/test", "architecture": {"input_modalities": ["text", "image"]},
                 "supported_parameters": ["structured_outputs", "reasoning_effort"]}
        check_metadata(model, "low")
        for replacement in ({"id": "openai/test"}, {"architecture": {"input_modalities": ["text"]}},
                            {"supported_parameters": ["structured_outputs"]}, {"supported_parameters": []}):
            with self.assertRaises(ValueError):
                check_metadata(model | replacement, "low")
        check_metadata(model | {"id": "qwen/test", "supported_parameters": ["structured_outputs"]}, None)


if __name__ == "__main__":
    unittest.main()
